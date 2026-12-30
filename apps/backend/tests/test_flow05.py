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


@unittest.skipUnless(os.getenv("FLOW05_DISPOSABLE_URL") == settings.DATABASE_URL,
                     "Requires explicit disposable database")
class HealthFlow(unittest.TestCase):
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

    def test_history(self):
        from sqlalchemy.orm import Session
        from uuid import UUID
        from datetime import datetime, timezone
        from app.modules.doctor_requests.model import DoctorRequest
        from app.modules.doctors.model import DoctorProfile
        from app.modules.users.model import User
        from app.modules.animals.model import Animal
        from app.core.security import create_access_token

        aid = self.call("POST", "/animals", 201, **self.cow(self.pen("A")))["id"]
        owner = self.headers
        day = "2025-03-01"
        health = "/farmer/health-records"
        cases = "/doctor/mastitis-cases"
        h = self.call("POST", health, 201, animal_id=aid, visit_date=day, vaccination_date=day)
        self.assertIsNone(h["treatment_start_date"])
        hp = health + "/" + h["id"]
        edited = self.call("PUT", hp, vaccination_completed=True)
        self.assertIsNone(edited["revisions"][0]["vaccination_completed"])
        self.call("PUT", hp, 422, vaccination_date=None)
        self.call("DELETE", hp, 403)
        self.call("POST", "/mastitis", 403, animal_id=aid, observed_date=day, diagnosis="blocked")
        self.call("POST", "/mastitis", 422, animal_id=aid, observed_date=day, result="missing test")
        obs = self.call("POST", "/mastitis", 201, animal_id=aid, observed_date=day,
                        symptoms="Swelling", affected_quarter="RF")
        self.assertIsNone(obs["test_date"])
        op = "/mastitis/" + obs["id"]
        obs = self.call("PUT", op, test_date=day, test_name="CMT", result="reported")
        self.assertEqual(obs["status"], "PENDING")
        self.assertIsNone(obs["diagnosis"])
        self.assertIsNone(obs["revisions"][0]["result"])
        with Session(engine) as db:
            doctor = User(role="DOCTOR", is_verified=True, password_hash="unused",
                          mobile_number=str(9000000000 + secrets.randbelow(10**9)))
            profile = DoctorProfile(user=doctor, first_name="Test")
            db.add(profile)
            db.flush()
            headers = {"Authorization": "Bearer " + create_access_token(doctor.id, "DOCTOR")}
            animal = db.get(Animal, UUID(aid))
            req = DoctorRequest(animal_id=animal.id, farmer_id=animal.pan.farm.farmer_id,
                                doctor_id=profile.id, requested_at=datetime.now(timezone.utc), status="ACCEPTED")
            db.add(req)
            db.commit()
            rid = req.id
        self.headers = headers
        self.call("PATCH", cases + "/" + obs["id"], 403, status="MONITORING")
        dh = self.call("POST", "/doctor/health-records", 201, animal_id=aid, visit_date=day, previous_id=h["id"])
        dhp = "/doctor/health-records/" + dh["id"]
        self.call("PUT", dhp, doctor_notes="Review")
        case = self.call("POST", cases, 201, previous_id=obs["id"], animal_id=aid, observed_date=day,
                         diagnosis="Explicit", severity="MILD", treatment_start_date=day, status="CONFIRMED")
        self.assertEqual(case["request_id"], str(rid))
        cp = cases + "/" + case["id"]
        self.call("PATCH", cp, 422, treatment_end_date="2024-04-01")
        self.call("PATCH", cp, 422, status="RECOVERED")
        self.call("PATCH", cp, status="MONITORING", treatment_end_date=day)
        self.call("PATCH", cp, status="RECOVERED", recovery_date=day)
        self.assertEqual(len(self.call("GET", cp + "/history")["items"]), 3)
        self.headers = owner
        fp = "/mastitis/" + case["id"]
        self.call("PUT", fp, 403, result="no")
        self.call("DELETE", fp, 403)
        self.assertEqual(self.call("GET", fp)["revisions"][-1]["status"], "MONITORING")
        self.call("POST", "/mastitis", 201, animal_id=aid, observed_date="2025-03-02",
                  recurrence=True, previous_id=case["id"], symptoms="Clots")
        self.call("POST", "/mastitis", 422, animal_id=aid, observed_date=day, recurrence=True)
        self.call("POST", "/milk", 201, animal_id=aid, farm_id=self.farm, record_date=day,
                  morning_quantity=12, evening_quantity=8, submission_id=str(uuid4()))
        self.headers = headers
        self.call("PATCH", f"/doctor/health-requests/{rid}/complete", treatment_notes="Visit closed")
        closed = next(r for r in self.call("GET", "/doctor/health-records")["items"] if r["treatment"] == "Visit closed")
        self.assertFalse(closed["can_edit"])
        self.assertEqual(closed["request_id"], str(rid))
        self.call("PATCH", cp, 403, doctor_notes="closed")
        self.call("PUT", dhp, 403, doctor_notes="closed")
        self.call("POST", cases, 403, animal_id=aid, observed_date=day)
        self.headers = owner
        self.call("PUT", "/animals/" + aid, status="SOLD")
        self.call("PUT", op, 409, symptoms="blocked")
        self.call("PUT", hp, 409, disease="blocked")
        self.assertEqual(len(self.call("GET", "/mastitis")["items"]), 3)
        self.assertEqual(len(self.call("GET", health)["items"]), 3)
        timeline = self.call("GET", "/animals/" + aid + "/history")["timeline"]
        self.assertEqual([float(r["litres"]) for r in timeline if r["kind"] == "Milk"], [20])
        self.assertEqual(next(r["request_id"] for r in timeline if r.get("id") == case["id"]), str(rid))
        self.headers = headers
        self.assertEqual(len(self.call("GET", cases)["items"]), 3)
        self.farmer()
        self.call("GET", fp, 404)

    def test_schedule(self):
        from concurrent.futures import ThreadPoolExecutor
        aid = self.call("POST", "/animals", 201, **self.cow(self.pen("A")))["id"]
        obs = self.call("POST", "/mastitis", 201, animal_id=aid, observed_date="2025-03-01", symptoms="Clots")
        path = "/notifications"
        data = dict(animal_id=aid, case_id=obs["id"], submission_id=str(uuid4()),
                    reminder_date="2025-03-02", category="RETEST", title="Review")
        with ThreadPoolExecutor(2) as pool:
            a, b = list(pool.map(lambda _: self.call("POST", path, 201, **data), range(2)))
        self.assertEqual(a["id"], b["id"])
        rp = path + "/" + a["id"]
        self.call("PATCH", rp, reminder_date="2025-03-03")
        self.call("PATCH", rp, 422, status="invalid")
        self.call("PATCH", rp, status="COMPLETED")
        self.call("POST", path, 409, **data)
        items = self.call("GET", path)["items"]
        self.assertEqual([(r["status"], r["reminder_date"]) for r in items], [("COMPLETED", "2025-03-03")])
        self.farmer()
        self.call("PATCH", rp, 404, status="PENDING")
