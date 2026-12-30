"""Run only on an isolated migrated QA database. Creates synthetic history."""
import os
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.database.connection import engine


@unittest.skipUnless(os.getenv("FLOW03_DISPOSABLE_URL") == settings.DATABASE_URL,
                     "Requires explicit disposable database")
class MilkFlow(unittest.TestCase):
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

    def test_production(self):
        from datetime import date
        pan = self.pen("Mixed")
        cow = self.call("POST", "/animals", 201, **self.cow(pan))
        male = self.call("POST", "/animals", 201, **dict(self.cow(pan), gender="MALE", category="MALE_CALF"))
        data = dict(farm_id=self.farm, animal_id=cow["id"], submission_id=str(uuid4()),
                    morning_quantity=12, evening_quantity=8, record_date=date.today().isoformat(),
                    milk_rate=50, fat=4, snf=8)
        self.call("POST", "/milk", 409, **dict(data, animal_id=male["id"]))
        self.call("POST", "/milk", 422, **dict(data, morning_quantity=-1))
        self.call("POST", "/milk", 400, **dict(data, morning_quantity=None, evening_quantity=None))
        zero = self.call("POST", "/milk", 201, **dict(data, submission_id=str(uuid4()), morning_quantity=0, evening_quantity=None))
        self.assertEqual(zero["morning_quantity"], 0)
        self.assertIsNone(zero["evening_quantity"])
        self.assertEqual(self.call("GET", "/dashboard/farmer")["milking_animals"], 0)
        first = self.call("POST", "/milk", 201, **data)
        self.assertEqual(self.call("POST", "/milk", 201, **data)["id"], first["id"])
        self.call("POST", "/milk", 409, **dict(data, milk_rate=51))
        self.call("PUT", "/milk/" + first["id"], 409, animal_id=male["id"])
        dashboard = self.call("GET", "/dashboard/farmer")
        self.assertEqual((dashboard["today_milk"], dashboard["milking_animals"]), (20, 1))
        self.assertEqual(first["milk_value"], 1000)
        self.assertEqual(sum(day["quantity"] for day in dashboard["weekly_milk"]), 20)
        self.assertEqual((first["fat"], first["snf"]), (4, 8))
        self.call("POST", "/finance/milk-income", 409)
        self.call("PUT", "/milk/" + zero["id"], morning_quantity=0.25, evening_quantity=0.75)
        self.assertEqual(self.call("GET", "/milk/" + zero["id"])["total_quantity"], 1)
        self.call("PUT", "/milk/" + zero["id"], morning_quantity=0, evening_quantity=None)
        self.call("POST", "/milk", 201, **dict(data, submission_id=str(uuid4())))
        self.assertEqual(self.call("GET", "/dashboard/farmer")["today_milk"], 40)

    def test_settlement(self):
        from app.modules.users.model import User
        from app.core.security import create_access_token
        from sqlalchemy.orm import Session
        from datetime import date, timedelta

        today = date.today()
        farmer = self.headers
        with Session(engine) as db:
            admin = User(role="ADMIN", is_verified=True, password_hash="unused",
                         mobile_number=str(9000000000 + secrets.randbelow(10**9)))
            db.add(admin)
            db.commit()
            monitor = {"Authorization": "Bearer " + create_access_token(admin.id, "ADMIN")}
        self.headers = monitor
        center = self.call("POST", "/admin/milk-centers", 201, name=str(uuid4()))["id"]
        other = self.call("POST", "/admin/milk-centers", 201, name=str(uuid4()))["id"]
        def totals():
            return self.call("GET", "/admin/reports?report_type=milk")["totals"]
        before = totals()
        admin_litres = self.call("GET", "/admin/dashboard")["total_milk_production"]
        self.headers = farmer
        pan = self.pen("Milk")
        animal = self.call("POST", "/animals", 201, **self.cow(pan))
        dry = self.call("POST", "/animals", 201, **dict(self.cow(pan), category="DRY_COW"))
        data = dict(farm_id=self.farm, submission_id=str(uuid4()), morning_quantity=12,
                    evening_quantity=8, milk_rate=50, record_date=str(today-timedelta(days=1)))
        self.call("POST", "/milk", 409, **data)
        self.call("POST", "/milk", 409, **data, animal_id=dry["id"])
        milk = self.call("POST", "/milk", 201, **data, animal_id=animal["id"])
        self.assertEqual(self.call("GET", f"/milk/previous-rate?farm_id={self.farm}&record_date={today}")["rate"], 50)
        self.assertIsNone(self.call("GET", f"/milk/previous-rate?farm_id={self.farm}&record_date={today+timedelta(days=1)}")["rate"])
        def revenue():
            return self.call("GET", "/finance/milk-income-summary")["total_milk_value"]
        self.assertEqual(revenue(), 0)
        sale = dict(record_id=milk["id"], center_id=center, supply_date=str(today),
                    submission_id=str(uuid4()), litres=12, rate=50)
        first = self.call("POST", "/milk/supplies", 201, **sale)
        self.assertEqual(self.call("POST", "/milk/supplies", 201, **sale), first)
        self.call("POST", "/milk/supplies", 409, **dict(sale, submission_id=str(uuid4())))
        self.call("POST", "/milk/supplies", 201, **dict(sale, submission_id=str(uuid4()), center_id=other, litres=8, rate=45))
        self.call("DELETE", "/milk/" + milk["id"], 409)
        self.call("PUT", "/milk/" + milk["id"], 409, milk_rate=55)
        payment = dict(submission_id=str(uuid4()), supply_id=first["id"], amount=200, payment_date=str(today))
        receipt = self.call("POST", "/milk/receipts", 201, **payment)
        self.assertEqual(self.call("POST", "/milk/receipts", 201, **payment), receipt)
        self.call("POST", "/milk/receipts", 409, **dict(payment, amount=401, submission_id=str(uuid4())))
        self.assertEqual(revenue(), 960)
        self.assertEqual(self.call("GET", "/dashboard/farmer")["monthly_revenue"], 960)
        rows = self.call("GET", "/milk/ledger")["items"]
        self.assertEqual(sum(row["outstanding"] for row in rows), 760)
        self.headers = monitor
        after = totals()
        self.assertAlmostEqual(self.call("GET", "/admin/dashboard")["total_milk_production"]-admin_litres, 20)
        finance = self.call("GET", "/admin/reports?report_type=finance")
        self.assertEqual(finance["totals"]["milk_income"], after["milk_income"])
        self.call("PATCH", "/admin/milk-centers/" + other, is_active=False)
        for field, value in dict(milk_income=960, milk_quantity=20, paid=200, outstanding=760).items():
            self.assertAlmostEqual(after[field]-before[field], value)
        self.call("DELETE", "/admin/milk-centers/" + center, 409)
        self.call("POST", "/milk/receipts", 403, **payment)
        self.headers = farmer
        extra = self.call("POST", "/milk", 201, **dict(data, submission_id=str(uuid4())), animal_id=animal["id"])
        self.call("POST", "/milk/supplies", 409, **dict(sale, center_id=other, record_id=extra["id"], submission_id=str(uuid4())))

        def race(path, body):
            gate = Barrier(2, timeout=10)
            def send(_):
                gate.wait()
                return self.client.post(settings.API_V1_PREFIX + path, headers=self.headers,
                                        json=dict(body, submission_id=str(uuid4()))).status_code
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(sorted(pool.map(send, range(2))), [201, 409])

        race("/milk/supplies", dict(sale, record_id=extra["id"]))
        race("/milk/receipts", dict(payment, amount=400))
        rows = self.call("GET", "/milk/ledger")["items"]
        self.assertEqual(next(row for row in rows if row["id"] == first["id"])["outstanding"], 0)
        self.assertEqual(revenue(), 1560)
        self.farmer()
        self.call("POST", "/milk/receipts", 404, **payment)
        self.call("POST", "/milk/supplies", 404, **sale)
        self.assertFalse(self.call("GET", "/milk/ledger")["items"])
