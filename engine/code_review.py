import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


class AnalysisError(RuntimeError):
    pass


def run_tool(module, arguments, cwd, allowed_codes):
    try:
        result = subprocess.run(
            [sys.executable, "-m", module, *arguments],
            cwd=cwd, capture_output=True, encoding="utf-8", timeout=8, check=False,
        )
        if result.returncode in allowed_codes:
            return json.loads(result.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        raise AnalysisError(f"{module} could not complete") from exc
    raise AnalysisError(f"{module} exited with code {result.returncode}")


def run_static_analysis(code_text: str) -> dict:
    """Inspect submitted Python as text and report every tool finding."""
    feedback = []
    score = 100
    with TemporaryDirectory() as directory:
        filename = "submission.py"
        Path(directory, filename).write_text(code_text, encoding="utf-8")
        ruff = run_tool("ruff", ["check", "--isolated", "--output-format=json", filename], directory, {0, 1})
        bandit = run_tool("bandit", ["-f", "json", filename], directory, {0, 1})
        radon = run_tool("radon", ["mi", "-j", filename], directory, {0})
        for issue in ruff:
            score -= 5
            feedback.append({"category": "Code Quality (Ruff)", "issue": issue["message"],
                             "line": issue.get("location", {}).get("row")})
        for issue in bandit["results"]:
            score -= 10
            feedback.append({"category": "Security (Bandit)", "issue": issue["issue_text"],
                             "line": issue.get("line_number")})
        if bandit["errors"] or "error" in radon[filename]:
            score -= 10
            feedback.append({"category": "Analysis coverage", "issue": "Check Python syntax. Some tools could not analyze the submitted file."})
        elif radon[filename]["mi"] < 50:
            score -= 10
            feedback.append({"category": "Maintainability (Radon)", "issue": "The maintainability index is below 50. Consider breaking up complex code."})
    return {"score": max(0, score), "details": feedback}
