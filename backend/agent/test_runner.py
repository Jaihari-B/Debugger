import subprocess
import sys
import os
import json
import re
from pathlib import Path


def detect_test_framework(repo_path: str) -> str:
    """Detect which test framework the repo uses."""
    root = Path(repo_path)

    # Check for pytest config
    if (root / "pytest.ini").exists() or (root / "pyproject.toml").exists():
        content = (root / "pyproject.toml").read_text(errors="replace") if (root / "pyproject.toml").exists() else ""
        if "pytest" in content or (root / "pytest.ini").exists():
            return "pytest"

    # Check for setup.cfg with pytest
    if (root / "setup.cfg").exists():
        cfg = (root / "setup.cfg").read_text(errors="replace")
        if "[tool:pytest]" in cfg:
            return "pytest"

    # Check if any test file uses unittest
    for f in root.rglob("test_*.py"):
        content = f.read_text(errors="replace")
        if "unittest" in content:
            return "unittest"

    # Default to pytest (most common)
    return "pytest"


def run_tests(repo_path: str, python_executable: str | None = None) -> dict:
    """
    Run the test suite inside the repo.
    Returns a structured dict with:
      - framework: str
      - passed: int
      - failed: int
      - errors: int
      - failures: list[dict]  (name, message, traceback)
      - raw_output: str
      - exit_code: int
    """
    if python_executable is None:
        python_executable = sys.executable

    framework = detect_test_framework(repo_path)
    print(f"[test_runner] Detected framework: {framework}")

    env = os.environ.copy()
    env["PYTHONPATH"] = repo_path

    if framework == "pytest":
        cmd = [
            python_executable, "-m", "pytest",
            "--tb=short", "-q", "--no-header",
            "--json-report", "--json-report-file=-",
        ]
        result = _run_subprocess(cmd, repo_path, env, timeout=120)
        return _parse_pytest_output(result, framework)

    elif framework == "unittest":
        cmd = [
            python_executable, "-m", "pytest",
            "--tb=short", "-q", "--no-header",
        ]
        result = _run_subprocess(cmd, repo_path, env, timeout=120)
        return _parse_pytest_output(result, framework)

    else:
        return {
            "framework": framework,
            "passed": 0, "failed": 0, "errors": 0,
            "failures": [],
            "raw_output": "Unknown framework",
            "exit_code": -1,
        }


def _run_subprocess(cmd: list, cwd: str, env: dict, timeout: int) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            cmd, cwd=cwd, env=env,
            capture_output=True, text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        class FakeResult:
            stdout = ""
            stderr = "TIMEOUT: Tests exceeded time limit"
            returncode = -1
        return FakeResult()


def _parse_pytest_output(result, framework: str) -> dict:
    raw = (result.stdout or "") + (result.stderr or "")

    # Try JSON report first
    failures = []
    passed = failed = errors = 0

    # Try to find JSON report in stdout
    try:
        json_start = raw.index('{"created":')
        json_data = json.loads(raw[json_start:])
        summary = json_data.get("summary", {})
        passed = summary.get("passed", 0)
        failed = summary.get("failed", 0)
        errors = summary.get("error", 0)
        for test in json_data.get("tests", []):
            if test.get("outcome") in ("failed", "error"):
                failures.append({
                    "name": test.get("nodeid", "unknown"),
                    "message": test.get("call", {}).get("longrepr", ""),
                    "traceback": test.get("call", {}).get("traceback", []),
                })
    except (ValueError, json.JSONDecodeError, KeyError):
        # Fallback: parse plain text
        failures = _parse_plain_pytest(raw)
        # Parse summary line like "3 failed, 5 passed"
        summary_match = re.search(
            r"(\d+) failed|(\d+) passed|(\d+) error",
            raw
        )
        failed_m = re.search(r"(\d+) failed", raw)
        passed_m = re.search(r"(\d+) passed", raw)
        error_m = re.search(r"(\d+) error", raw)
        failed = int(failed_m.group(1)) if failed_m else len(failures)
        passed = int(passed_m.group(1)) if passed_m else 0
        errors = int(error_m.group(1)) if error_m else 0

    return {
        "framework": framework,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "failures": failures,
        "raw_output": raw[:8000],  # cap at 8KB
        "exit_code": result.returncode,
    }


def _parse_plain_pytest(raw: str) -> list[dict]:
    """Extract FAILED test names from plain pytest output."""
    failures = []
    current_failure = None
    lines = raw.splitlines()

    for i, line in enumerate(lines):
        # Match "FAILED path/to/test.py::test_name"
        if line.startswith("FAILED "):
            name = line[7:].strip()
            current_failure = {"name": name, "message": "", "traceback": ""}
            failures.append(current_failure)
        elif line.startswith("ERROR "):
            name = line[6:].strip()
            current_failure = {"name": name, "message": "ERROR", "traceback": ""}
            failures.append(current_failure)

    # Also grab short traceback blocks
    in_fail_block = False
    block_lines = []
    current_test = None

    for line in lines:
        if line.startswith("_ FAILURES _") or "= FAILURES =" in line:
            in_fail_block = True
        elif line.startswith("_ ") and in_fail_block:
            current_test = line.strip("_ \n")
            block_lines = []
        elif in_fail_block and line.startswith("="):
            in_fail_block = False
        elif in_fail_block:
            block_lines.append(line)

        if current_test and block_lines:
            for f in failures:
                if current_test in f["name"]:
                    f["traceback"] = "\n".join(block_lines[-20:])
                    block_lines = []
                    current_test = None
                    break

    return failures
