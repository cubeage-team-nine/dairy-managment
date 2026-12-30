"""Run only on an isolated migrated QA database. Creates synthetic history."""
import os
import secrets
import unittest
from sqlalchemy.orm import Session
from app.modules.users.model import User
from app.modules.doctors.model import DoctorProfile
from app.core.security import create_access_token
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.database.connection import engine


@unittest.skipUnless(os.getenv("FLOW08_DISPOSABLE_URL") == settings.DATABASE_URL,
                     "Requires explicit disposable database")
class AccessFlow(unittest.TestCase):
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

    def account(self, role="DOCTOR"):
        with Session(engine) as db:
            user = User(role=role, is_verified=True, password_hash="unused",
                        mobile_number=str(9000000000 + secrets.randbelow(10**9)))
            db.add(user)
            profile = None
            if role == "DOCTOR":
                profile = DoctorProfile(user=user, first_name="QA", is_available=True)
                db.add(profile)
            db.commit()
            return {"Authorization": "Bearer " + create_access_token(user.id, role)}, str(profile.id) if profile else None


    def test_account_boundaries(self):
        owner = self.headers
        farm = self.farm
        pen = self.pen("Private")
        aid = self.call("POST", "/animals", 201, **self.cow(pen))["id"]
        animal = "/animals/" + aid
        doctor = "/doctor" + animal
        report = ("/farmer/reports?kind=Animal%20Summary&start=2026-01-01"
                  "&end=2026-12-31&animal_id=" + aid)
        self.farmer()
        self.call("GET", animal, 404)
        self.call("GET", animal + "/history", 404)
        self.call("POST", "/animals", 404, **self.cow(pen))
        self.call("PUT", "/farms/" + farm, 404, name="Wrong owner")
        for fmt in ("pdf", "xlsx"):
            self.call("GET", report + "&output=" + fmt, 404)
        self.call("GET", "/admin/dashboard", 403)
        self.call("GET", doctor, 403)
        self.headers, _ = self.account()
        self.call("GET", doctor, 404)
        self.call("GET", doctor + "/health-history", 404)
        self.call("GET", report, 403)
        self.call("GET", "/admin/dashboard", 403)
        self.headers, _ = self.account("ADMIN")
        self.call("GET", doctor, 403)
        self.call("GET", report, 403)
        self.call("GET", "/admin/dashboard")
        self.call("GET", "/admin/reports?report_type=animals")
        # Obsolete operational Admin endpoints removed; direct Farmer endpoint bypass blocked
        for path in ("/admin/animals", "/admin/farms", "/admin/feed/records"):
            self.call("GET", path, 404)
        self.call("POST", "/animals", 403, **self.cow(pen))
        self.call("PUT", animal, 403, status="SOLD")
        self.call("POST", animal + "/transfer", 403, target_pan_id=pen)
        self.call("DELETE", animal, 403)
        self.call("POST", "/feed/records", 403, animal_id=aid, feed_type_id=aid, quantity=1)
        self.call("PUT", "/feed/records/" + aid, 403, quantity=2)
        self.call("DELETE", "/feed/records/" + aid, 403)
        # Farmer Details exposes summary counts and read-only farms
        self.headers = owner
        mobile = self.call("GET", "/auth/me")["mobile_number"]
        self.headers, _ = self.account("ADMIN")
        farmer_row = self.call("GET", "/farmers?search=" + mobile)["items"][0]
        detail = self.call("GET", "/farmers/" + farmer_row["id"])
        self.assertEqual((detail["plan"], detail["farms_count"], detail["pans_count"], detail["animals_count"]),
                         ("FREE", 1, 1, 1))
        self.assertEqual(len(detail["farms"]), 1)
        self.headers = owner
        self.assertEqual(self.call("GET", animal)["pan_id"], pen)

    def test_limits_and_assignment(self):
        from concurrent.futures import ThreadPoolExecutor
        pan = self.pen("First", 14)
        self.pen("Second")
        self.farm = self.call("POST", "/farms", 201, name="Farm B")["id"]
        self.pen("Third")
        self.pen("Blocked", expected=409)
        for _ in range(9):
            self.call("POST", "/animals", 201, **self.cow(pan))

        def add(_):
            return self.client.post(settings.API_V1_PREFIX + "/animals", headers=self.headers,
                                    json=self.cow(pan)).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(add, range(2))), [201, 409])
        owner = self.headers
        mobile = self.call("GET", "/auth/me")["mobile_number"]
        self.call("GET", "/admin/plans", 403)
        self.headers, _ = self.account("ADMIN")
        row = next(p for p in self.call("GET", "/admin/plans") if p["mobile"] == mobile)
        self.assertEqual(row["plan"], "FREE")
        path = "/admin/plans/" + row["id"]
        self.call("PUT", path, plan="UNLIMITED")
        admin = self.headers
        self.headers = owner
        self.call("PUT", path, 403, plan="FREE")
        self.pen("Fourth")
        self.call("POST", "/animals", 201, **self.cow(pan))
        self.headers = admin
        self.call("PUT", path, plan="FREE")
        self.headers = owner
        snapshot = self.call("GET", "/farmer/access")
        self.assertEqual((len(snapshot["pans"]), len(snapshot["animals"])), (4, 11))
        self.call("POST", "/animals", 409, **self.cow(pan))

    def test_sync(self):
        from concurrent.futures import ThreadPoolExecutor
        pan = self.pen("Private")
        uid = self.call("GET", "/auth/me")["id"]
        entry = dict(user_id=uid, operation_id=str(uuid4()), kind="animal", data=self.cow(pan))
        path = "/farmer/sync"
        self.call("POST", path, **entry)
        self.call("POST", path, **entry)
        self.call("POST", path, 409, **dict(entry, data=self.cow(pan)))
        animals = self.call("GET", "/farmer/access")["animals"]
        self.assertEqual(len(animals), 1)
        aid = animals[0]["id"]
        for kind, data in [
            ("health", dict(animal_id=aid, visit_date="2026-03-01", symptoms="Observation")),
            ("milk", dict(animal_id=aid, farm_id=self.farm, record_date="2026-03-01", morning_quantity=0))
        ]:
            entry.update(kind=kind, data=data, operation_id=str(uuid4()))
            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(lambda _: self.call("POST", path, **entry), range(2)))
            self.assertEqual(results, [{"synced": True}] * 2)
        self.farmer()
        self.call("POST", path, 403, **entry)
        entry.update(user_id=self.call("GET", "/auth/me")["id"])
        self.call("POST", path, 404, **entry)
        for role in ("ADMIN", "DOCTOR"):
            self.headers, _ = self.account(role)
            self.call("POST", path, 403, **entry)
            self.call("GET", "/farmer/access", 403)
