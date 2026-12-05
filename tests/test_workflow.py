import base64
import hashlib
import json
import os
import time
import unittest
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "workflow-tests-use-a-local-key-only"

from fastapi.testclient import TestClient
import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from engine import code_review
from main import app


PRODUCTS_SPEC = {
    "openapi": "3.1.0",
    "info": {"title": "Products", "version": "1"},
    "paths": {
        "/products": {
            "get": {
                "parameters": [
                    {"name": "category", "in": "query", "schema": {"anyOf": [{"type": "string"}, {"type": "null"}]}},
                    {"name": "min_price", "in": "query", "schema": {"type": "number"}},
                    {"name": "max_price", "in": "query", "schema": {"type": "number"}},
                    {"name": "page", "in": "query", "schema": {"type": "integer"}},
                    {"$ref": "#/components/parameters/PageSize"},
                ],
                "responses": {"200": {"description": "OK"}, "422": {"description": "Invalid filters"}},
            },
        },
    },
    "components": {
        "parameters": {"PageSize": {"name": "page_size", "in": "query", "schema": {"type": "integer"}}},
    },
}


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        Base.metadata.create_all(self.engine)
        app.dependency_overrides[get_db] = self.database
        self.addCleanup(app.dependency_overrides.clear)
        self.addCleanup(self.engine.dispose)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        env = patch.dict(os.environ, {"QSTASH_TOKEN": ""})
        env.start()
        self.addCleanup(env.stop)
        self.owner = self.login("owner@example.com")

    def database(self):
        with Session(self.engine) as session:
            yield session

    def login(self, email):
        credentials = {"email": email, "password": "sample-password"}
        self.assertEqual(self.client.post("/v1/auth/register", json=credentials).status_code, 201)
        login = self.client.post("/v1/auth/login", data={
            "username": email, "password": credentials["password"],
        })
        self.assertEqual(login.status_code, 200)
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    def create_ticket(self, scenario="products-filter"):
        response = self.client.post("/v1/tickets", params={"scenario": scenario}, headers=self.owner)
        self.assertEqual(response.status_code, 201, response.text)
        return f"/v1/tickets/{response.json()['id']}"

    def submit(self, ticket, spec):
        response = self.client.post(f"{ticket}/submissions", headers=self.owner, json={
            "code_text": "def total():\n    return 42\n",
            "openapi_spec": spec,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def detail(self, attempt_id):
        response = self.client.get(f"/v1/tickets/submissions/{attempt_id}", headers=self.owner)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_account_isolation(self):
        other = self.login("other@example.com")
        ticket = self.create_ticket()
        submission = self.submit(ticket, {})
        review = f"/v1/tickets/submissions/{submission['id']}"
        for path in (ticket, f"{ticket}/clarifications", review, "/v1/users/me/history"):
            self.assertEqual(self.client.get(path).status_code, 401)
        for path in (ticket, f"{ticket}/clarifications", review):
            self.assertEqual(self.client.get(path, headers=other).status_code, 404)
        self.assertEqual(self.client.get("/v1/users/me/history", headers=other).json(), [])
        self.assertEqual(self.client.post(
            f"{ticket}/clarifications", headers=other, json={"message": "Is this my ticket?"},
        ).status_code, 404)
        self.assertEqual(self.client.post(
            f"{ticket}/submissions", headers=other, json={"code_text": "pass", "openapi_spec": {}},
        ).status_code, 404)

    def test_products_rubric_and_attempt_history(self):
        ticket = self.create_ticket()
        clarification = self.client.post(f"{ticket}/clarifications", headers=self.owner, json={
            "message": "Do we paginate? Are prices inclusive?",
        })
        self.assertEqual(clarification.status_code, 201)
        self.assertIn("page_size", clarification.json()["message"])
        self.assertIn("inclusive", clarification.json()["message"])
        self.assertEqual(len(self.client.get(f"{ticket}/clarifications", headers=self.owner).json()), 2)

        first = self.submit(ticket, {"paths": {"invalid": []}, "info": None})
        second = self.submit(ticket, PRODUCTS_SPEC)
        detail = self.detail(second["id"])
        self.assertEqual(detail["status"], "reviewed")
        self.assertEqual(detail["previous_attempt"]["id"], first["id"])
        self.assertEqual([attempt["requirements_score"] for attempt in detail["attempts"]], [0, 100])
        requirements = next(review for review in detail["reviews"] if review["review_type"] == "ticket_requirements")
        self.assertEqual(requirements["categorized_result"]["checks"][-1]["status"], "local")
        history = self.client.get("/v1/users/me/history", headers=self.owner).json()
        self.assertEqual(history[0]["status"], "submitted")
        self.assertEqual(history[0]["attempts"], detail["attempts"])

    def test_registration_has_its_own_rubric(self):
        ticket = self.create_ticket("registration-timeout")
        spec = {"paths": {"/register": {"post": {"responses": {"201": {}}}}}}
        submission = self.submit(ticket, spec)
        grade = next(review for review in submission["reviews"] if review["review_type"] == "ticket_requirements")
        self.assertEqual(grade["score"], 67)
        self.assertEqual(grade["categorized_result"]["rubric_version"], "registration-timeout:1")

    def test_queue_delivery_and_redelivery(self):
        settings = {
            "QSTASH_TOKEN": "test-token",
            "APP_BASE_URL": "https://shipit.example",
            "QSTASH_CURRENT_SIGNING_KEY": "test-publisher-current-key-at-least-32-bytes",
            "QSTASH_NEXT_SIGNING_KEY": "test-publisher-next-key-at-least-32-bytes",
        }
        ticket = self.create_ticket()
        worker = "/v1/internal/review-worker"
        with patch.dict(os.environ, settings), patch("engine.review_service.QStash") as qstash:
            queued = self.submit(ticket, PRODUCTS_SPEC)
            self.assertEqual(queued["status"], "queued")
            message = {"submission_id": queued["id"]}
            url = settings["APP_BASE_URL"] + worker
            qstash.return_value.message.publish_json.assert_called_once_with(url=url, body=message)
            body = json.dumps(message)
            now = int(time.time())
            token = jwt.encode({
                "iss": "Upstash", "sub": url, "exp": now + 60, "nbf": now - 1,
                "body": base64.urlsafe_b64encode(hashlib.sha256(body.encode()).digest()).decode(),
            }, settings["QSTASH_NEXT_SIGNING_KEY"], algorithm="HS256")
            headers = {"Upstash-Signature": token}
            self.assertEqual(self.client.post(worker, content=body).status_code, 401)
            with patch("engine.code_review.run_static_analysis", wraps=code_review.run_static_analysis) as analyze:
                for _ in range(2):
                    response = self.client.post(worker, content=body, headers=headers)
                    self.assertEqual(response.status_code, 200, response.text)
                analyze.assert_called_once()
        detail = self.detail(queued["id"])
        self.assertEqual(detail["status"], "reviewed")
        self.assertEqual(sum(review["review_type"] == "code_review" for review in detail["reviews"]), 1)

    def test_queue_failure_keeps_completed_contract_review(self):
        ticket = self.create_ticket()
        env = {"QSTASH_TOKEN": "test-token", "APP_BASE_URL": "https://shipit.example"}
        with patch.dict(os.environ, env), patch("engine.review_service.QStash", side_effect=OSError):
            failed = self.submit(ticket, PRODUCTS_SPEC)
        self.assertEqual(failed["status"], "review_failed")
        self.assertEqual({review["review_type"] for review in failed["reviews"]}, {"api_audit", "ticket_requirements"})
