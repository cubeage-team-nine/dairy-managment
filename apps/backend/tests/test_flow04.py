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


@unittest.skipUnless(os.getenv("FLOW04_DISPOSABLE_URL") == settings.DATABASE_URL,
                     "Requires explicit disposable database")
class ReproductionFeedFlow(unittest.TestCase):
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

    def admin(self):
        from sqlalchemy.orm import Session
        from app.modules.users.model import User
        from app.core.security import create_access_token
        with Session(engine) as db:
            admin = User(role="ADMIN", is_verified=True, password_hash="unused",
                         mobile_number=str(9000000000 + secrets.randbelow(10**9)))
            db.add(admin)
            db.commit()
            return {"Authorization": "Bearer " + create_access_token(admin.id, "ADMIN")}

    def test_feed(self):
        animal = self.call("POST", "/animals", 201, **self.cow(self.pen("North")))
        farmer = self.headers
        self.headers = self.admin()
        self.call("POST", "/admin/feed-types", 422, name="Invalid", unit="bag")
        feed = self.call("POST", "/admin/feed-types", 201, name=str(uuid4()), unit=" G ")
        data = dict(animal_id=animal["id"], feed_type_id=feed["id"], quantity=1000)
        self.call("POST", "/admin/feed/records", 404, **data)
        self.call("POST", "/feed/records", 403, **data)
        self.headers = farmer
        row = self.call("POST", "/feed/records", 201, **data)
        self.assertEqual(row["quantity_kg"], 1)
        self.headers = self.admin()
        self.call("PUT", "/admin/feed-types/" + feed["id"], unit="kg")
        self.call("PUT", "/admin/feed/records/" + row["id"], 404, quantity=500)
        self.call("PUT", "/feed/records/" + row["id"], 403, quantity=500)
        self.call("DELETE", "/feed/records/" + row["id"], 403)
        self.headers = farmer
        path = "/feed/records/" + row["id"]
        self.assertEqual(self.call("PUT", path, quantity=500)["quantity_kg"], 0.5)
        self.assertEqual(self.call("GET", path)["quantity_kg"], 0.5)
        self.assertEqual(self.call("PUT", path, quantity=750)["unit"], "g")
        for qty in [-1, 0.001]:
            self.call("POST", "/feed/records", 422, **dict(data, quantity=qty))
        self.assertEqual(self.call("POST", "/feed/records", 201, **dict(data, quantity=1))["quantity_kg"], 1)
        self.farmer()
        self.call("GET", path, 404)

    def test_reproduction(self):
        pan = self.pen("Events", 8)
        today = date.today()
        for species, group in [("COW", "MILKING_COW"), ("BUFFALO", "DRY_BUFFALO")]:
            animal = self.call("POST", "/animals", 201, **dict(self.cow(pan), animal_type=species,
                               category=group, date_of_birth="2020-01-01"))
            data = dict(animal_id=animal["id"], ai_date="2024-02-29", pregnancy_status="UNKNOWN")
            event = self.call("POST", "/breeding", 201, **data)
            self.assertIsNone(event["calving_date"])
            path = "/breeding/" + event["id"]
            self.call("PUT", path, 409, pregnancy_confirmation_date="2024-02-28")
            self.call("PUT", path, 409, calving_date=str(today + timedelta(days=1)))
            self.call("PUT", path, 409, ai_date="2019-01-01")
            self.call("PUT", path, pregnancy_confirmation_date="2024-04-01")
            self.assertEqual(self.call("GET", path)["pregnancy_status"], "UNKNOWN")
            self.call("PUT", path, pregnancy_status="PREGNANT", calving_date="2025-01-01")
            self.assertEqual(self.call("GET", path)["calving_date"], "2025-01-01")
            for gender in ("MALE", "FEMALE"):
                calf = self.call("POST", "/animals", 201, **dict(self.cow(pan), animal_type=species,
                                 category=gender+"_CALF", gender=gender))
                self.call("POST", "/breeding", 409, animal_id=calf["id"], lactation_number=1)
        self.farmer()
        self.call("GET", path, 404)

    def test_estimate_without_feed(self):
        cow = self.call("POST", "/animals", 201, **dict(self.cow(self.pen("West")), breed="Jersey"))
        data = dict(animal_id=cow["id"], record_date=str(date.today()), liveWeight=500,
                    milkYield=20, milkFat=4, lactationStage="mid", roughagePercent=60)
        for stage, value in [("early", 16.2), ("mid", 17.6), ("late", 17.2), ("dry", 9.5)]:
            result = self.call("POST", "/dmi", 201, **dict(data, lactationStage=stage))
            self.assertEqual(result["required"], value)
            self.assertIsNone(result["actual"])
            self.assertEqual(result["version"], "existing-fcm-v1")

    def test_comparison(self):
        animal = self.call("POST", "/animals", 201, **dict(self.cow(self.pen("South")),
                           animal_type="BUFFALO", category="MILKING_BUFFALO", breed="Unlisted"))
        data = dict(animal_id=animal["id"], record_date=str(date.today()), liveWeight=500, milkYield=20,
                    milkFat=4, lactationStage="mid", roughagePercent=60, complete=True)
        self.call("POST", "/dmi", 422, **dict(data, milkFat=None))
        self.assertIsNone(self.call("POST", "/dmi", 201, **data)["actual"])
        farmer = self.headers
        self.headers = self.admin()
        self.call("POST", "/dmi", 403, **data)
        for value in [-1, 101, 25.123]:
            self.call("POST", "/admin/feed-types", 422, name="Invalid", unit="kg", dry_matter_percent=value)
        def new_type(unit, percent):
            return self.call("POST", "/admin/feed-types", 201, name=str(uuid4()),
                             unit=unit, dry_matter_percent=percent)["id"]
        grams, kg, missing = new_type("g", 40), new_type("kg", 80), new_type("kg", None)
        self.headers = farmer
        self.call("POST", "/feed/records", 201, animal_id=animal["id"], quantity=1000, feed_type_id=grams)
        self.headers = self.admin()
        self.call("PUT", "/admin/feed-types/"+grams, dry_matter_percent=90)
        self.headers = farmer
        row = self.call("POST", "/feed/records", 201, animal_id=animal["id"], quantity=20, feed_type_id=kg)
        self.assertEqual(row["dry_matter_kg"], 16)
        self.assertIsNone(self.call("POST", "/dmi", 201, **dict(data, complete=False))["difference"])
        result = self.call("POST", "/dmi", 201, **data)
        self.assertEqual((result["required"], result["actual"], result["difference"]), (17.6, 16.4, -1.2))
        self.call("POST", "/feed/records", 201, animal_id=animal["id"], quantity=1, feed_type_id=missing)
        self.assertIsNone(self.call("POST", "/dmi", 201, **data)["actual"])
        history = self.call("GET", "/dmi")["items"]
        self.assertEqual(history[1]["actual"], 16.4)
        self.assertEqual(history[1]["inputs"]["milkFat"], 4)
        self.farmer()
        self.assertFalse(self.call("GET", "/dmi")["items"])
        self.call("POST", "/dmi", 404, **data)
