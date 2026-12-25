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
from main import app


PRODUCTS_SPEC = {
    "openapi": "3.1.0",
    "info": {"title": "Products", "version": "1.0.0"},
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


def fake_sandbox_pass(code_text, tests_text, run_static=False):
    return {
        "import_ok": True,
        "import_error": None,
        "openapi_spec": PRODUCTS_SPEC,
        "tests": [
            {"name": "test_category_filter", "passed": True, "duration_ms": 12.0, "error": None},
            {"name": "test_inclusive_price_bounds", "passed": True, "duration_ms": 10.5, "error": None},
        ],
        "tests_passed": 2,
        "tests_total": 2,
        "static_analysis": {"score": 100, "details": []} if run_static else None,
    }


def fake_sandbox_partial(code_text, tests_text, run_static=False):
    return {
        "import_ok": True,
        "import_error": None,
        "openapi_spec": {"paths": {"invalid": []}, "info": None},
        "tests": [
            {"name": "test_category_filter", "passed": True, "duration_ms": 11.0, "error": None},
            {"name": "test_inclusive_price_bounds", "passed": False, "duration_ms": 9.0, "error": "AssertionError"},
        ],
        "tests_passed": 1,
        "tests_total": 2,
        "static_analysis": {"score": 90, "details": [{"category": "Code Quality (Ruff)", "issue": "Unused import", "line": 1}]} if run_static else None,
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
        env = patch.dict(os.environ, {"QSTASH_TOKEN": "", "GEMINI_API_KEY": ""})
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
        return response.json()

    def submit(self, ticket_id, code_text="from fastapi import FastAPI\napp = FastAPI()\n", spec=None):
        body = {"code_text": code_text}
        if spec is not None:
            body["openapi_spec"] = spec
        response = self.client.post(f"/v1/tickets/{ticket_id}/submissions", headers=self.owner, json=body)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def detail(self, attempt_id):
        response = self.client.get(f"/v1/tickets/submissions/{attempt_id}", headers=self.owner)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_scenarios_list_has_five_tracks(self):
        res = self.client.get("/v1/scenarios")
        self.assertEqual(res.status_code, 200)
        scenarios = res.json()
        self.assertEqual(len(scenarios), 5)
        tracks = {s["track"] for s in scenarios}
        self.assertEqual(tracks, {"api_design", "bugfix_async", "database", "security", "refactor"})

    def test_account_isolation(self):
        other = self.login("other@example.com")
        ticket_data = self.create_ticket()
        ticket_path = f"/v1/tickets/{ticket_data['id']}"
        with patch("engine.sandbox_runner.run_in_modal_sandbox", side_effect=fake_sandbox_pass):
            submission = self.submit(ticket_data["id"])
        review = f"/v1/tickets/submissions/{submission['id']}"
        for path in (ticket_path, f"{ticket_path}/clarifications", review, "/v1/users/me/history"):
            self.assertEqual(self.client.get(path).status_code, 401)
        for path in (ticket_path, f"{ticket_path}/clarifications", review):
            self.assertEqual(self.client.get(path, headers=other).status_code, 404)
        self.assertEqual(self.client.get("/v1/users/me/history", headers=other).json(), [])
        self.assertEqual(self.client.post(
            f"{ticket_path}/clarifications", headers=other, json={"message": "Is this my ticket?"},
        ).status_code, 404)
        self.assertEqual(self.client.post(
            f"{ticket_path}/submissions", headers=other, json={"code_text": "pass"},
        ).status_code, 404)

    def test_clarify_dry_run_and_full_submission_without_openapi_json(self):
        ticket = self.create_ticket("products-filter")
        self.assertTrue(ticket["starter_code"])
        self.assertGreater(ticket["total_constraints"], 0)
        self.assertGreater(len(ticket["clarification_hints"]), 0)

        clar = self.client.post(
            f"/v1/tickets/{ticket['id']}/clarifications",
            headers=self.owner,
            json={"message": "Do we paginate with page_size? Are min_price bounds inclusive?"},
        )
        self.assertEqual(clar.status_code, 201)
        self.assertGreater(clar.json()["discovered_count"], 0)

        with patch("engine.sandbox_runner.run_in_modal_sandbox", side_effect=fake_sandbox_pass):
            dry = self.client.post(
                f"/v1/tickets/{ticket['id']}/dry-run",
                headers=self.owner,
                json={"code_text": ticket["starter_code"]},
            )
            self.assertEqual(dry.status_code, 200)
            self.assertEqual(dry.json()["tests_passed"], 2)

        with patch("engine.sandbox_runner.run_in_modal_sandbox", side_effect=fake_sandbox_partial):
            first = self.submit(ticket["id"])
        with patch("engine.sandbox_runner.run_in_modal_sandbox", side_effect=fake_sandbox_pass):
            second = self.submit(ticket["id"])

        detail = self.detail(second["id"])
        self.assertEqual(detail["status"], "reviewed")
        self.assertEqual(detail["previous_attempt"]["id"], first["id"])
        self.assertEqual([a["behavioral_score"] for a in detail["attempts"]], [50, 100])
        review_types = {r["review_type"] for r in detail["reviews"]}
        self.assertTrue({"behavioral_tests", "api_audit", "code_review", "ambiguity_discovery", "ticket_requirements"} <= review_types)

    def test_retry_after_sandbox_failure(self):
        ticket = self.create_ticket("registration-timeout")
        from engine.sandbox_runner import SandboxError

        with patch("engine.sandbox_runner.run_in_modal_sandbox", side_effect=SandboxError("Modal timeout")):
            failed = self.submit(ticket["id"])
        self.assertEqual(failed["status"], "review_failed")

        with patch("engine.sandbox_runner.run_in_modal_sandbox", side_effect=fake_sandbox_pass):
            retried = self.client.post(
                f"/v1/tickets/submissions/{failed['id']}/retry",
                headers=self.owner,
            )
        self.assertEqual(retried.status_code, 200)
        self.assertEqual(retried.json()["status"], "reviewed")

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
            queued = self.submit(ticket["id"])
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
            with patch("engine.sandbox_runner.run_in_modal_sandbox", side_effect=fake_sandbox_pass) as run_sb:
                for _ in range(2):
                    response = self.client.post(worker, content=body, headers=headers)
                    self.assertEqual(response.status_code, 200, response.text)
                run_sb.assert_called_once()
        detail = self.detail(queued["id"])
        self.assertEqual(detail["status"], "reviewed")
        self.assertEqual(sum(review["review_type"] == "code_review" for review in detail["reviews"]), 1)

    def test_dynamic_scenario_generation_and_verification(self):
        fake_scenario = {
            "slug": "gen-security-rate-limit-abc123",
            "source": "generated",
            "track": "security",
            "difficulty": "junior",
            "title": "Add rate limiting to OTP endpoint",
            "public_description": "Users are spamming POST /otp. Limit requests per phone number.",
            "starter_code": "from fastapi import FastAPI\napp = FastAPI(title='OTP', version='1.0.0')\n",
            "public_tests": "def test_ok():\n    assert True\n",
            "hidden_tests": "def test_limit():\n    assert True\n",
            "hidden_constraints": [
                {"id": "limit_3", "label": "Max 3 per minute", "detail": "Return 429 on 4th request.", "category": "Security"}
            ],
            "non_goals": ["SMS provider integration is out of scope."],
            "clarification_hints": ["Ask how many requests are allowed per window."],
            "rubric_config": {"rubric": "generic-contract:1"},
            "verified": True,
        }
        fake_stats = {
            "reference_tests_passed": 4,
            "reference_tests_total": 4,
            "starter_tests_failed": 3,
            "attempts_used": 1,
        }
        with patch(
            "engine.scenario_generator.generate_and_verify_scenario",
            return_value=(fake_scenario, fake_stats),
        ):
            res = self.client.post(
                "/v1/scenarios/generate",
                headers=self.owner,
                json={"domain": "fintech", "track": "security", "difficulty": "junior"},
            )
        self.assertEqual(res.status_code, 201, res.text)
        body = res.json()
        self.assertEqual(body["ticket"]["title"], "Add rate limiting to OTP endpoint")
        self.assertEqual(body["ticket"]["track"], "security")
        self.assertEqual(body["verification"]["reference_tests_passed"], 4)
        self.assertEqual(body["verification"]["starter_tests_failed"], 3)

        # Invalid track should be rejected with 422
        bad = self.client.post(
            "/v1/scenarios/generate",
            headers=self.owner,
            json={"domain": "fintech", "track": "mobile_ios", "difficulty": "junior"},
        )
        self.assertEqual(bad.status_code, 422)
