import json
import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "reports"
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:4173")

_SEC_RESULTS = {}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.failed):
        meta = getattr(item, "_sec_meta", {})
        module_name = meta.get("module") or (item.module.__name__.split(".")[-1] if item.module else "security")
        expected = meta.get("expected") or (
            (item.obj.__doc__ or "").strip().splitlines()[0]
            if getattr(item, "obj", None) and item.obj.__doc__
            else f"Security check passes for {item.name}"
        )
        if rep.passed:
            status = "PASS"
            actual = meta.get("actual", "Security control verified")
        elif rep.skipped:
            status = "SKIP"
            actual = "Skipped"
        else:
            status = "FAIL"
            actual = meta.get("actual") or (
                str(rep.longrepr).splitlines()[-1][:300] if rep.longrepr else "Security check failed"
            )
        _SEC_RESULTS[item.nodeid] = {
            "tool": "Pytest Security",
            "module": module_name,
            "vulnerability": meta.get("vulnerability", item.name),
            "severity": meta.get("severity", "Medium"),
            "location": meta.get("location", APP_URL),
            "fix": meta.get("fix", "Apply secure coding and HTTP hardening best practices."),
            "expected": expected,
            "actual": actual,
            "status": status,
            "duration": round(float(rep.duration), 4),
        }


def pytest_sessionfinish(session, exitstatus):
    if not _SEC_RESULTS:
        return
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = REPORTS_DIR / "security_pytest.json"
    out.write_text(json.dumps(list(_SEC_RESULTS.values()), indent=2), encoding="utf-8")
