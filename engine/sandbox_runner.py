"""Cloud-only Modal Sandbox runner for isolated pytest, OpenAPI extraction, and static analysis."""

import base64
import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


class SandboxError(RuntimeError):
    """Raised when the cloud sandbox cannot execute a submission."""


# Self-contained script executed INSIDE the isolated Modal sandbox container.
_SANDBOX_RUNNER_SCRIPT = r'''
import base64
import importlib
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path

WORK_DIR = Path("/tmp/shipit_work")
WORK_DIR.mkdir(parents=True, exist_ok=True)
os.chdir(WORK_DIR)
sys.path.insert(0, str(WORK_DIR))

payload = json.loads(base64.b64decode(os.environ["SHIPIT_PAYLOAD_B64"]).decode("utf-8"))
(WORK_DIR / "app.py").write_text(payload["code_text"], encoding="utf-8")
(WORK_DIR / "test_suite.py").write_text(payload["tests_text"], encoding="utf-8")
run_static = bool(payload.get("run_static", False))

result = {
    "import_ok": False,
    "import_error": None,
    "openapi_spec": None,
    "tests": [],
    "tests_passed": 0,
    "tests_total": 0,
    "static_analysis": None,
}

# 1. Import user app and auto-extract OpenAPI spec
try:
    mod = importlib.import_module("app")
    fastapi_app = getattr(mod, "app", None)
    if fastapi_app is None or not hasattr(fastapi_app, "openapi"):
        raise RuntimeError("Could not find a FastAPI `app` instance in app.py.")
    result["openapi_spec"] = fastapi_app.openapi()
    result["import_ok"] = True
except Exception as exc:
    result["import_error"] = f"{type(exc).__name__}: {exc}"

# 2. Run pytest with a lightweight inline plugin to collect structured per-test outcomes
if result["import_ok"]:
    conftest_code = """
import json
from pathlib import Path

_RESULTS = []

def pytest_runtest_logreport(report):
    if report.when == "call" or (report.when == "setup" and report.failed):
        err = None
        if report.failed:
            err = str(report.longrepr)
            if len(err) > 800:
                err = err[-800:]
        _RESULTS.append({
            "name": report.nodeid.split("::")[-1],
            "passed": report.passed,
            "duration_ms": round(report.duration * 1000, 1),
            "error": err,
        })

def pytest_sessionfinish(session, exitstatus):
    Path("/tmp/shipit_work/pytest_results.json").write_text(json.dumps(_RESULTS), encoding="utf-8")
"""
    (WORK_DIR / "conftest.py").write_text(conftest_code, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", "test_suite.py"],
        cwd=str(WORK_DIR),
        capture_output=True,
        text=True,
        timeout=12,
        check=False,
    )
    results_file = WORK_DIR / "pytest_results.json"
    if results_file.exists():
        tests = json.loads(results_file.read_text(encoding="utf-8"))
        result["tests"] = tests
        result["tests_total"] = len(tests)
        result["tests_passed"] = sum(1 for t in tests if t["passed"])
    elif proc.returncode != 0:
        result["import_error"] = (proc.stderr or proc.stdout or "Test runner failed")[-800:]

# 3. Static analysis (ruff, bandit, radon) inside the same sandbox container
if run_static:
    feedback = []
    score = 100
    try:
        ruff = subprocess.run(
            [sys.executable, "-m", "ruff", "check", "--isolated", "--output-format=json", "app.py"],
            cwd=str(WORK_DIR), capture_output=True, text=True, timeout=8, check=False,
        )
        if ruff.returncode in (0, 1) and ruff.stdout.strip():
            for issue in json.loads(ruff.stdout):
                score -= 5
                feedback.append({
                    "category": "Code Quality (Ruff)",
                    "issue": issue.get("message", ""),
                    "line": issue.get("location", {}).get("row"),
                })
    except Exception:
        pass

    try:
        bandit = subprocess.run(
            [sys.executable, "-m", "bandit", "-f", "json", "app.py"],
            cwd=str(WORK_DIR), capture_output=True, text=True, timeout=8, check=False,
        )
        if bandit.returncode in (0, 1) and bandit.stdout.strip():
            bdata = json.loads(bandit.stdout)
            for issue in bdata.get("results", []):
                score -= 10
                feedback.append({
                    "category": "Security (Bandit)",
                    "issue": issue.get("issue_text", ""),
                    "line": issue.get("line_number"),
                })
    except Exception:
        pass

    try:
        radon = subprocess.run(
            [sys.executable, "-m", "radon", "mi", "-j", "app.py"],
            cwd=str(WORK_DIR), capture_output=True, text=True, timeout=8, check=False,
        )
        if radon.returncode == 0 and radon.stdout.strip():
            rdata = json.loads(radon.stdout).get("app.py", {})
            if "error" in rdata:
                score -= 10
                feedback.append({
                    "category": "Syntax / Analysis",
                    "issue": "Could not compute maintainability index; check Python syntax.",
                    "line": None,
                })
            elif rdata.get("mi", 100) < 50:
                score -= 10
                feedback.append({
                    "category": "Maintainability (Radon)",
                    "issue": "Maintainability index is below 50. Consider breaking complex logic into helper functions.",
                    "line": None,
                })
    except Exception:
        pass

    result["static_analysis"] = {"score": max(0, score), "details": feedback}

print("__SHIPIT_RESULT_START__")
print(json.dumps(result))
print("__SHIPIT_RESULT_END__")
'''


def _get_modal_image():
    import modal

    return (
        modal.Image.debian_slim(python_version="3.11")
        .pip_install(
            "fastapi>=0.115.0",
            "httpx>=0.27.0",
            "pytest>=8.0.0",
            "pydantic[email]>=2.0.0",
            "ruff>=0.6.0",
            "bandit>=1.7.9",
            "radon>=6.0.1",
        )
    )


def run_in_modal_sandbox(
    code_text: str,
    tests_text: str,
    run_static: bool = False,
) -> dict[str, Any]:
    """Execute user FastAPI code + pytest suite in an isolated Modal Cloud Sandbox.

    Cloud-only by design: requires MODAL_TOKEN_ID and MODAL_TOKEN_SECRET.
    """
    token_id = os.getenv("MODAL_TOKEN_ID", "").strip()
    token_secret = os.getenv("MODAL_TOKEN_SECRET", "").strip()
    if not token_id or not token_secret:
        raise SandboxError("Modal cloud sandbox is not configured (missing MODAL_TOKEN_ID / MODAL_TOKEN_SECRET).")

    import modal

    payload_b64 = base64.b64encode(
        json.dumps({"code_text": code_text, "tests_text": tests_text, "run_static": run_static}).encode("utf-8")
    ).decode("ascii")

    app_name = os.getenv("MODAL_APP_NAME", "shipit-sandbox-runner").strip() or "shipit-sandbox-runner"
    sb = None
    try:
        modal_app = modal.App.lookup(app_name, create_if_missing=True)
        image = _get_modal_image()
        sb = modal.Sandbox.create(
            "python",
            "-c",
            _SANDBOX_RUNNER_SCRIPT,
            app=modal_app,
            image=image,
            timeout=25,
            cpu=0.5,
            memory=256,
            block_network=True,
            env={"SHIPIT_PAYLOAD_B64": payload_b64},
        )
        sb.wait()
        stdout = sb.stdout.read()
        stderr = sb.stderr.read()

        start_marker = "__SHIPIT_RESULT_START__"
        end_marker = "__SHIPIT_RESULT_END__"
        if start_marker not in stdout or end_marker not in stdout:
            logger.error("Modal sandbox missing result markers. stderr=%s", stderr[-600:])
            raise SandboxError("Sandbox execution failed to return structured output.")

        raw_json = stdout.split(start_marker, 1)[1].split(end_marker, 1)[0].strip()
        return json.loads(raw_json)
    except SandboxError:
        raise
    except Exception as exc:
        logger.exception("Modal cloud sandbox execution failed")
        raise SandboxError(f"Cloud sandbox error: {exc}") from exc
    finally:
        if sb is not None:
            try:
                sb.terminate()
            except Exception:
                pass
