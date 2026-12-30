"""Run only on an isolated migrated QA database. Creates synthetic history."""
import os
import secrets
import unittest
from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.database.connection import engine


@unittest.skipUnless(os.getenv("FLOW07_DISPOSABLE_URL") == settings.DATABASE_URL,
                     "Requires explicit disposable database")
class MarketFlow(unittest.TestCase):
    def setUp(self):
        self.assertNotEqual(engine.url.database, "Dairy_Managment")
        self.addCleanup(engine.dispose)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.farmer()

    def call(self, method, path, expected=200, **data):
        r = self.client.request(method, settings.API_V1_PREFIX + path, headers=self.headers, json=data or None)
        self.assertEqual(r.status_code, expected, (path, r.text[:300] if r.status_code >= 400 else ""))
        return r.json() if r.content else None

    def farmer(self):
        self.headers = {}
        password = secrets.token_hex(10)
        login = dict(email=f"{uuid4()}@example.org", role="FARMER", password=password)
        self.call("POST", "/auth/signup", 201, **login, full_name="QA Farmer",
                  confirm_password=password, mobile_number=str(8000000000 + secrets.randbelow(10**9)))
        token = self.call("POST", "/auth/panel-login", **login)["access_token"]
        self.headers = {"Authorization": "Bearer " + token}
        self.farm = self.call("POST", "/farms", 201, name="Farm A")["id"]

    def pen(self, name, size=4, expected=201):
        return self.call("POST", "/pans", expected, farm_id=self.farm, name=name, pen_number=str(uuid4()),
                         pen_type="Mixed", max_animal_capacity=size).get("id")

    def cow(self, pan):
        return dict(tag_number=str(uuid4()), animal_type="COW", gender="FEMALE",
                    category="MILKING_COW", pan_id=pan)

    def test_market_and_results(self):
        from concurrent.futures import ThreadPoolExecutor
        from sqlalchemy.orm import Session
        from app.modules.users.model import User
        from app.core.security import create_access_token
        from openpyxl import load_workbook
        from io import BytesIO
        from pypdf import PdfReader

        with Session(engine) as db:
            admin = User(role="ADMIN", is_verified=True, password_hash="unused",
                         mobile_number=str(9000000000 + secrets.randbelow(10**9)))
            db.add(admin)
            db.commit()
            adm = {"Authorization": "Bearer " + create_access_token(admin.id, "ADMIN")}
        pan = self.pen("North")
        aid = self.call("POST", "/animals", 201, **self.cow(pan))["id"]
        post = "/marketplace/listings"
        seller, seller_farm = self.headers, self.farm
        item = self.call("POST",post,201,animal_id=aid,asking_price=1200)
        url = post + "/" + item["id"]
        sale = dict(sale_date="2026-01-03",sale_amount=1000)
        self.call("POST",url+"/sale",409,**sale)
        self.call("PATCH",url+"/review?decision=APPROVED",403)
        self.assertEqual(self.call("GET","/animals/"+aid)["status"],"ACTIVE")
        pnl = "/farmer/reports?kind=Profit%20and%20Loss&start=2026-01-01&end=2026-01-31"
        self.assertEqual(self.call("GET",pnl)["totals"]["records"],0)
        self.farmer()
        buyer = self.headers
        def visible():
            return [r for r in self.call("GET","/marketplace")["listings"] if r["id"]==item["id"]]
        self.assertFalse(visible())
        self.headers = adm
        self.call("PATCH",url+"/review?decision=APPROVED")
        product = self.call("POST","/marketplace/products",201,name="Item", category="Equipment")
        self.call("GET",pnl,403)
        center = self.call("POST", "/admin/milk-centers", 201, name=str(uuid4()))["id"]
        self.headers = buyer
        self.assertNotIn("animal_id",visible()[0])
        self.call("POST",url+"/sale",404,**sale)
        self.call("POST",url+"/enquiries",201,message="Available?")
        self.call("POST","/marketplace/products/"+product["id"]+"/enquiries",201,message="Price?")
        self.headers, self.farm = seller, seller_farm
        self.assertEqual(len(self.call("GET","/marketplace")["enquiries"]),1)
        exp = "/finance/expenses"
        payload = dict(submission_id=str(uuid4()),title="Feed",category="Animal Feed",expense_date="2026-01-02",amount=400,animal_id=aid)
        cost = self.call("POST",exp,201,**payload)
        self.assertEqual(cost["id"],self.call("POST",exp,201,**payload)["id"])
        self.assertEqual(float(self.call("GET",pnl)["totals"]["net"]),-400)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.call("POST",url+"/sale",**sale),range(2)))
        self.assertEqual(results[0],results[1])
        self.call("POST",url+"/sale",409,**dict(sale,sale_amount=900))
        self.assertEqual(self.call("GET","/animals/"+aid)["status"],"SOLD")
        scoped = pnl+"&pan_id="+pan+"&species=COW&animal_id="+aid
        report = self.call("GET",scoped)
        self.assertEqual(float(report["totals"]["net"]),600)
        self.assertEqual(self.call("GET",pnl+"&species=BUFFALO")["rows"],[])
        def file(kind):
            res=self.client.get(settings.API_V1_PREFIX+scoped+"&output="+kind,headers=self.headers)
            self.assertEqual(res.status_code,200)
            return BytesIO(res.content)
        sheet = load_workbook(file("xlsx")).active
        self.assertEqual(sheet.max_row,7)
        self.assertEqual(sheet.cell(6,10).value+sheet.cell(7,10).value,600)
        self.assertIn("Net 600",PdfReader(file("pdf")).pages[0].extract_text())
        target=exp+"/"+cost["id"]
        self.call("DELETE",target,409)
        self.call("POST",target+"/reverse",409,reversal_date="2025-01-01",reversal_reason="Date")
        reversal=dict(reversal_date="2026-02-02",reversal_reason="Duplicate")
        for _ in range(2):
            self.call("POST",target+"/reverse",**reversal)
        self.assertEqual(float(self.call("GET",pnl)["totals"]["net"]),600)
        self.assertEqual(float(self.call("GET",pnl.replace("01-31","02-28"))["totals"]["net"]),1000)
        cow = self.call("POST","/animals",201,**self.cow(pan))["id"]
        milk = self.call("POST","/milk",201,animal_id=cow,farm_id=self.farm,morning_quantity=10,
                         milk_rate=50,record_date="2026-03-01",submission_id=str(uuid4()))
        supply = self.call("POST","/milk/supplies",201,record_id=milk["id"],center_id=center,
                           supply_date="2026-03-01",litres=10,rate=50,submission_id=str(uuid4()))
        self.call("POST","/milk/receipts",201,supply_id=supply["id"],payment_date="2026-03-02",
                  amount=200,submission_id=str(uuid4()))
        self.call("POST",exp,201,**dict(payload,submission_id=str(uuid4()),farm_id=self.farm,
                  animal_id=None,amount=600,expense_date="2026-03-03",category="Labor"))
        march=pnl.replace("01-01","03-01").replace("01-31","03-31")
        self.assertEqual(float(self.call("GET",march)["totals"]["net"]),-100)
        self.assertEqual(float(self.call("GET",march+"&species=COW")["totals"]["net"]),500)
        self.assertEqual(float(self.call("GET",march+"&group=Month")["rows"][0]["net"]),-100)
        self.assertEqual(float(self.call("GET",march.replace("Profit%20and%20Loss","Financial%20Log"))["totals"]["outstanding"]),300)
        self.assertEqual(self.call("GET",march+"&search=Labor")["totals"]["records"],1)
        for kind in ("Animal Summary", "Milk Yield", "Health Summary", "Feed Audit", "Mastitis Records", "Breeding Records", "Financial Log"):
            selected = march.replace("Profit%20and%20Loss",kind.replace(" ","%20"))
            for fmt in ("xlsx", "pdf"):
                result=self.client.get(settings.API_V1_PREFIX+selected+"&output="+fmt, headers=self.headers)
                self.assertEqual(result.status_code,200)
                if fmt == "xlsx":
                    self.assertEqual(load_workbook(BytesIO(result.content)).active["A1"].value,"GauVikas / "+kind)
                else:
                    self.assertIn(kind, PdfReader(BytesIO(result.content)).pages[0].extract_text())
        self.headers=adm
        self.assertEqual(len([m for m in self.call("GET","/marketplace")["enquiries"] if m["target"]==product["id"]]),1)
        self.call("PUT","/marketplace/products/"+product["id"],name="Item",category="Equipment",active=False)
        self.headers=buyer
        self.call("POST","/marketplace/products/"+product["id"]+"/enquiries",404,message="Price?")
        self.call("GET",scoped+"&output=xlsx",404)
        self.call("POST",target+"/reverse",404,**reversal)
        self.assertFalse(visible())
