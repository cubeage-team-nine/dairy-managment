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


@unittest.skipUnless(os.getenv("FLOW06_DISPOSABLE_URL") == settings.DATABASE_URL,
                     "Requires explicit disposable database")
class DispatchFlow(unittest.TestCase):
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

    def test_dispatch(self):
        from concurrent.futures import ThreadPoolExecutor
        from app.modules.doctor_requests.model import DoctorOffer
        from uuid import UUID
        farmer = self.headers
        aid = self.call("POST", "/animals", 201, **self.cow(self.pen("Dispatch")))["id"]
        path = "/farmer/health-requests"
        inbox = "/doctor/health-requests"
        data = dict(animal_id=aid, selection_mode="AUTO", request_description="Observation",
                    submission_id=str(uuid4()))
        self.call("POST", path, 409, **data)
        self.call("PUT", "/farms/" + self.farm, latitude=0, longitude=0)
        empty = self.call("POST", path, 201, **data)
        self.assertEqual(empty["status"], "UNAVAILABLE")
        first, d1 = self.account()
        second, d2 = self.account()
        admin, _ = self.account("ADMIN")
        self.headers = first
        self.call("PATCH", "/doctors/me", 409, latitude=1)
        self.call("PATCH", "/doctors/me", latitude=0, longitude=0.1)
        self.headers = second
        self.call("PATCH", "/doctors/me", latitude=0, longitude=0.2)
        self.headers = farmer
        data["submission_id"] = str(uuid4())
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(lambda _: self.call("POST", path, 201, **data), range(2))
        self.assertEqual(a["id"], b["id"])
        self.assertIsNone(a["doctor_id"])
        self.call("POST", path, 409, **dict(data, priority="HIGH"))
        rid = a["id"]
        url = inbox + "/" + rid
        self.call("GET", "/admin/health-requests", 403)
        self.headers = second
        self.call("GET", url, 404)
        self.call("PATCH", url + "/accept", 404)
        self.headers = first
        pending = self.call("GET", url)
        self.assertAlmostEqual(pending["distance_km"], 11.1, places=1)
        self.assertFalse({"farmer_name","farmer_contact","animal_tag","animal_id","farm_name"} & pending.keys())
        dash = self.call("GET", "/doctor/dashboard")
        self.assertEqual(dash["pending_requests"], 1)
        self.assertFalse(dash["recent_health_requests"][0].get("animal_tag"))
        self.assertFalse(self.call("GET", "/notifications")["items"][0]["is_read"])
        opened = self.call("PATCH", url + "/open")
        self.assertEqual(opened, self.call("PATCH", url + "/open"))
        self.assertTrue(self.call("GET", "/notifications")["items"][0]["is_read"])
        self.call("PATCH", url + "/reject")
        self.call("PATCH", url + "/accept", 409)
        self.assertNotIn("request_description", self.call("GET", url))
        self.headers = farmer
        self.assertEqual(self.call("GET", path + "/" + rid)["status"], "PENDING")
        self.headers = second
        def accept(_):
            return self.client.patch(settings.API_V1_PREFIX + url + "/accept", headers=second).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(accept, range(2))), [200, 409])
        self.assertTrue(self.call("GET", url)["farmer_contact"])
        self.headers = farmer
        self.assertEqual(self.call("POST", path, 201, **data)["doctor_id"], d2)
        self.headers = admin
        row = next(r for r in self.call("GET", "/admin/health-requests")["items"] if r["id"] == rid)
        self.assertEqual(set(row), {"id","status","requested_at","updated_at","attempt_count"})
        self.assertEqual((row["attempt_count"], row["status"]), (2,"ACCEPTED"))
        with Session(engine) as db:
            self.assertEqual({str(o.doctor_id):o.outcome for o in db.query(DoctorOffer).filter_by(
                request_id=UUID(rid))}, {d1:"REJECTED", d2:"ACCEPTED"})
        self.headers = farmer
        self.call("PUT", "/farms/" + self.farm, latitude=0, longitude=0.21)
        other = self.call("POST", path, 201, **dict(data, submission_id=str(uuid4())))
        url = inbox + "/" + other["id"]
        self.headers = second
        self.assertEqual(self.call("GET", url)["status"], "PENDING")
        self.call("PATCH", "/doctors/me/availability", is_available=False)
        self.call("PATCH", url + "/accept", 409)
        self.headers = first
        self.call("PATCH", url + "/reject")
        self.headers = farmer
        self.assertEqual(self.call("GET", path + "/" + other["id"])["status"], "UNAVAILABLE")
        self.headers = first
        self.call("PATCH", "/doctors/me", latitude=None, longitude=None)
        self.headers = farmer
        manual = self.call("POST", path, 201, **dict(data, submission_id=str(uuid4()),
                          selection_mode="MANUAL", doctor_id=d1))
        self.headers = first
        self.call("PATCH", inbox + "/" + manual["id"] + "/reject")
        self.headers = farmer
        self.assertEqual(self.call("GET", path + "/" + manual["id"])["status"], "REJECTED")
        self.farmer()
        self.call("GET", path + "/" + rid, 404)
