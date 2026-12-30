"""Run against a migrated disposable PostgreSQL database with FLOW01_TEST_DATABASE_URL."""
import os
import secrets
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.common.dependencies import get_db
from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.main import app
from app.modules.users.model import User


@unittest.skipUnless(os.getenv("FLOW01_TEST_DATABASE_URL"), "Requires disposable PostgreSQL")
class IdentityFlow(unittest.TestCase):
    def setUp(self):
        engine = create_engine(os.environ["FLOW01_TEST_DATABASE_URL"])
        self.addCleanup(engine.dispose)
        connection = engine.connect()
        self.addCleanup(connection.close)
        self.addCleanup(connection.begin().rollback)
        db = Session(connection, join_transaction_mode="create_savepoint")
        self.addCleanup(db.close)
        app.dependency_overrides[get_db] = lambda: db
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.password = secrets.token_hex(12)
        admin = User(role="ADMIN", is_verified=True, email=f"{uuid4()}@example.org",
                     mobile_number=self.phone(), password_hash=hash_password(self.password))
        db.add(admin)
        db.commit()
        self.admin = create_access_token(admin.id, "ADMIN")

    @staticmethod
    def phone():
        return str(secrets.randbelow(10**9) + 8000000000)

    def request(self, method, path, expected=200, token=None, **body):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = self.client.request(method, settings.API_V1_PREFIX + path,
                                       json=body or None, headers=headers)
        self.assertEqual(response.status_code, expected, path)
        return response.json()

    def account(self, role):
        return dict(full_name="New Account", role=role, email=f"{uuid4()}@example.org",
                    mobile_number=self.phone(), password=self.password, confirm_password=self.password)

    def login(self, role, status=200, **identifier):
        return self.request("POST", "/auth/panel-login", status, role=role,
                            password=self.password, **identifier)

    def test_identity(self):
        farmer = self.account("FARMER")
        self.request("POST", "/auth/signup", 422, **dict(farmer, mobile_number="abcdefghij"))
        self.request("POST", "/auth/signup", 201, **farmer)
        first = self.login("FARMER", email=farmer["email"])
        self.assertFalse(first["user"]["has_farm"])
        token = first["access_token"]
        self.request("PATCH", "/auth/me", 422, token, mobile_number="abcdefghij")
        self.request("PATCH", "/auth/me", 200, token, first_name="Asha", middle_name="Ravi",
                     last_name="Patil", village="पुणे", pincode="411045")
        for name in ("Farm A", "Farm B"):
            self.request("POST", "/farms", 201, token, name=name)
        farms = self.request("GET", "/farms", 200, token)
        self.assertEqual(farms["farmer_name"], "Asha Ravi Patil")
        self.assertEqual(len(farms["items"]), 2)
        result = self.request("GET", "/farmers?search=" + farmer["mobile_number"], 200, self.admin)
        path = "/farmers/" + result["items"][0]["id"]
        profile = self.request("GET", path, 200, self.admin)
        self.assertEqual((profile["full_name"], profile["village"], profile["pincode"]),
                         ("Asha Ravi Patil", "पुणे", "411045"))
        second = self.login("FARMER", email=farmer["email"])
        self.assertTrue(second["user"]["has_farm"])
        self.request("POST", "/auth/logout", 200, token)
        self.request("GET", "/auth/me", 401, token)
        token = second["access_token"]
        self.request("GET", "/auth/me", 200, token)
        expired = create_access_token(second["user"]["id"], "FARMER", expires_minutes=-1)
        self.request("GET", "/auth/me", 401, expired)
        other = self.account("FARMER")
        self.request("POST", "/auth/signup", 201, **other)
        outsider = self.login("FARMER", email=other["email"])["access_token"]
        self.request("PUT", "/farms/" + farms["items"][0]["id"], 404, outsider, name="Other")

        doctor = self.account("DOCTOR")
        self.request("POST", "/admin/doctors", 403, token, **doctor)
        self.request("POST", "/admin/doctors", 201, self.admin, **doctor)
        self.request("POST", "/admin/doctors", 409, self.admin, **doctor)
        mobile = doctor["mobile_number"]
        self.login("DOCTOR", 403, mobile_number=mobile)
        self.login("FARMER", 422, mobile_number=mobile)
        self.login("FARMER", 401, email=doctor["email"])
        records = self.request("GET", "/admin/doctors", 200, self.admin)["items"]
        identity = next(d["doctor_id"] for d in records if d["mobile_number"] == mobile)
        approval = f"/admin/doctors/{identity}/approve"
        self.request("PATCH", approval, 200, self.admin)
        self.request("PATCH", approval, 409, self.admin)
        self.login("DOCTOR", email=doctor["email"])
        session = self.login("DOCTOR", mobile_number=mobile)["access_token"]
        self.request("PATCH", "/doctors/me", 200, session, full_name="Meera Rani Rao")
        directory = self.request("GET", "/farmer/doctors", 200, token)
        self.assertEqual(next(d["full_name"] for d in directory if d["id"] == identity), "Meera Rani Rao")
        records = self.request("GET", "/admin/doctors", 200, self.admin)["items"]
        self.assertEqual(next(d["middle_name"] for d in records if d["doctor_id"] == identity), "Rani")
        self.request("PATCH", path + "/status", 200, self.admin, status="SUSPENDED")
        self.request("GET", "/auth/me", 403, token)
        self.login("FARMER", 403, email=farmer["email"])
