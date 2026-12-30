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


@unittest.skipUnless(os.getenv("FLOW02_DISPOSABLE_URL") == settings.DATABASE_URL,
                     "Requires explicit disposable database")
class Lifecycle(unittest.TestCase):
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

    def test_transfer(self):
        foreign = self.pen("Other")
        outsider = self.headers
        self.farmer()
        source = self.pen("East")
        self.pen(" EAST ", expected=409)
        spare = self.pen("Spare")
        self.call("PUT", "/pans/" + spare, 409, name="East")
        self.farm = self.call("POST", "/farms", 201, name="Farm B")["id"]
        dest = self.pen("East", 1)
        data = self.cow(source)
        self.call("POST", "/animals", 409, **dict(data, category="PADI"))
        self.call("POST", "/animals", 409, **dict(data, gender="MALE"))
        self.call("POST", "/animals", 422, **data, date_of_birth="2099-01-01")
        cow = self.call("POST", "/animals", 201, **data)
        self.call("POST", "/animals", 409, **data)
        buffalo = self.call("POST", "/animals", 201, **dict(self.cow(source), animal_type="BUFFALO", category="PADI"))
        path = "/animals/" + cow["id"]
        original = self.call("GET", "/pans/" + source)["farm_id"]
        milk = dict(submission_id=str(uuid4()), animal_id=cow["id"], farm_id=original,
                    record_date="2026-01-01", morning_quantity=5, milk_rate=24)
        first = self.call("POST", "/milk", 201, **milk)
        record = dict(animal_id=cow["id"], disease="QA", visit_date="2026-01-01")
        self.call("POST", "/farmer/health-records", 201, **record)
        self.call("DELETE", "/pans/" + source, 409)
        from datetime import date, datetime, timezone
        from sqlalchemy.orm import Session
        from app.modules.feed.model import FeedRecord, FeedType
        from app.modules.animals.model import Animal
        from app.modules.finance.model import FarmExpense
        from app.modules.milk.model import MilkRecord
        from app.modules.breeding.model import BreedingRecord
        from app.modules.mastitis.model import MastitisRecord
        from app.modules.doctor_requests.model import DoctorRequest
        from app.modules.doctors.model import DoctorProfile
        from app.core.security import create_access_token
        from app.modules.users.model import User
        from uuid import UUID

        with Session(engine) as db:
            animal = db.get(Animal, UUID(cow["id"]))
            owner = animal.pan.farm.farmer_id
            day = date.today()
            doctor = User(role="DOCTOR", is_verified=True, password_hash="unused",
                          mobile_number=str(9000000000 + secrets.randbelow(10**9)))
            profile = DoctorProfile(user=doctor, first_name="Test")
            db.add(profile)
            db.flush()
            doctor_headers = {"Authorization": "Bearer " + create_access_token(doctor.id, "DOCTOR")}
            rows = [
                FeedRecord(animal_id=animal.id, feed_type=FeedType(name=str(uuid4()), unit="kg"),
                           record_date=day, quantity=5, unit="kg"),
                MilkRecord(animal_id=animal.id, farm_id=animal.pan.farm_id, record_date=day, milk_value=120),
                BreedingRecord(animal_id=animal.id, lactation_number=1),
                MastitisRecord(animal_id=animal.id, test_date=day),
                FarmExpense(animal_id=animal.id, farmer_id=owner, expense_date=day,
                            title="Feed", category="Feed", amount=35),
                DoctorRequest(animal_id=animal.id, farmer_id=owner, doctor_id=profile.id,
                              requested_at=datetime.now(timezone.utc), status="ACCEPTED"),
            ]
            db.add_all(rows)
            db.commit()
            links = [(type(row), row.id, row.animal_id) for row in rows]
        for target, code in [(source, 409), (foreign, 404), (dest, 200), (dest, 409)]:
            self.call("POST", path + "/transfer", code, from_pan_id=source, to_pan_id=target, reason="Move")
        self.call("POST", "/animals/" + buffalo["id"] + "/transfer", 409, from_pan_id=source, to_pan_id=dest)
        for pan in (source, dest):
            self.assertEqual(self.call("GET", "/pans/" + pan)["active_count"], 1)
        self.call("PUT", path, status="SOLD")
        self.call("PUT", "/animals/" + buffalo["id"], status="DECEASED")
        self.call("DELETE", path, 409)
        self.assertEqual(self.call("POST", "/milk", 201, **milk)["id"], first["id"])
        self.call("POST", "/milk", 409, **dict(milk, submission_id=str(uuid4()), farm_id=self.farm))
        self.call("POST", "/farmer/health-records", 409, **record)
        for pan in (source, dest):
            self.call("DELETE", "/pans/" + pan, 204)
            self.assertTrue(self.call("GET", "/pans/" + pan)["archived"])
            self.call("POST", "/animals", 409, **self.cow(pan))
        self.assertEqual(self.call("GET", path)["pan_id"], dest)
        self.call("POST", path + "/transfer", 409, from_pan_id=dest, to_pan_id=spare)
        self.call("PUT", path, 409, status="ACTIVE")
        self.call("POST", "/animals/" + buffalo["id"] + "/transfer", 409,
                  from_pan_id=source, to_pan_id=spare)
        self.call("POST", "/animals", 422, **dict(self.cow(spare), weight=-2))
        history = self.call("GET", path + "/history")
        self.assertEqual(history["counts"]["health"], 1)
        self.assertEqual(len(history["events"]), 2)
        self.assertEqual(history["events"][1]["source"], source)
        self.assertEqual(history["counts"], dict(health=1, milk=2, feed=1, expenses=1, breeding=1, mastitis=1))
        self.assertEqual(self.call("GET", "/feed/records")["items"][0]["farm_name"], "Farm A")
        with Session(engine) as db:
            for model, identity, expected in links:
                self.assertEqual(db.get(model, identity).animal_id, expected)
            self.assertEqual(db.get(MilkRecord, links[1][1]).milk_value, 120)
            self.assertEqual(db.get(FarmExpense, links[4][1]).amount, 35)
        self.headers = doctor_headers
        assigned = self.call("GET", "/doctor" + path)
        self.assertEqual((assigned["farm_name"], assigned["status"]), ("Farm B", "SOLD"))
        self.headers = outsider
        self.call("GET", path + "/history", 404)

    def test_last_slot(self):
        source = self.pen("Source")
        dest = self.pen("Last", 1)
        animal = self.call("POST", "/animals", 201, **self.cow(source))
        gate = Barrier(2, timeout=10)

        def submit(move):
            path = "/animals"
            body = self.cow(dest)
            if move:
                path += "/" + animal["id"] + "/transfer"
                body = dict(from_pan_id=source, to_pan_id=dest)
            gate.wait()
            return self.client.post(settings.API_V1_PREFIX + path, json=body, headers=self.headers).status_code

        with ThreadPoolExecutor(2) as pool:
            codes = sorted(pool.map(submit, [False, True]))
        self.assertIn(codes, [[200, 409], [201, 409]])
        self.assertEqual(self.call("GET", "/pans/" + dest)["active_count"], 1)

