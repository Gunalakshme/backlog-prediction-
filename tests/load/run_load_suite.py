import csv
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "reports"
DIST_INDEX = REPO_ROOT / "dist" / "index.html"
LOCUSTFILE = Path(__file__).resolve().parent / "locustfile.py"
HOST_URL = os.environ.get("APP_URL", "http://127.0.0.1:4173")

USER_TIERS = [
    # (users, spawn_rate, run_seconds, max_avg_ms, max_failure_pct)
    (10, 5, 12, 400.0, 1.0),
    (50, 25, 14, 600.0, 1.0),
    (100, 50, 15, 800.0, 1.0),
    (200, 50, 15, 1200.0, 2.0),
    (300, 75, 16, 1800.0, 2.0),
]


def discover_assets():
    assets = {"js": "/index.html", "css": "/index.html"}
    if DIST_INDEX.exists():
        html = DIST_INDEX.read_text(encoding="utf-8", errors="ignore")
        js_match = re.search(r'src="(/assets/[^"]+\.js)"', html)
        css_match = re.search(r'href="(/assets/[^"]+\.css)"', html)
        if js_match:
            assets["js"] = js_match.group(1)
        if css_match:
            assets["css"] = css_match.group(1)
    return assets


def wait_for_host():
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(HOST_URL, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Website not reachable at {HOST_URL}")


def run_tier(users, spawn_rate, duration_s, assets):
    csv_prefix = REPORTS_DIR / f"locust_{users}"
    env = os.environ.copy()
    env["LOAD_ASSETS_JSON"] = json.dumps(assets)
    cmd = [
        sys.executable,
        "-m",
        "locust",
        "-f",
        str(LOCUSTFILE),
        "--headless",
        "-u",
        str(users),
        "-r",
        str(spawn_rate),
        "-t",
        f"{duration_s}s",
        "--host",
        HOST_URL,
        "--csv",
        str(csv_prefix),
        "--only-summary",
    ]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    stats_csv = Path(f"{csv_prefix}_stats.csv")
    if not stats_csv.exists():
        raise RuntimeError(
            f"Locust failed for {users} users (rc={proc.returncode}): {proc.stderr}\n{proc.stdout}"
        )
    return stats_csv


def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    wait_for_host()
    assets = discover_assets()

    summaries = []
    cases = []
    case_seq = 1

    for users, spawn_rate, duration_s, max_avg_ms, max_fail_pct in USER_TIERS:
        stats_csv = run_tier(users, spawn_rate, duration_s, assets)
        with stats_csv.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row.get("Name", "")
                req_count = int(float(row.get("Request Count", 0) or 0))
                fail_count = int(float(row.get("Failure Count", 0) or 0))
                avg_ms = float(row.get("Average Response Time", 0) or 0)
                min_ms = float(row.get("Min Response Time", 0) or 0)
                max_ms = float(row.get("Max Response Time", 0) or 0)
                rps = float(row.get("Requests/s", 0) or 0)
                fail_pct = round((fail_count / req_count * 100.0), 2) if req_count > 0 else 100.0

                if name == "Aggregated":
                    tier_pass = req_count > 0 and avg_ms <= max_avg_ms and fail_pct <= max_fail_pct
                    summaries.append({
                        "users": users,
                        "requests": req_count,
                        "failures": fail_count,
                        "avg_ms": round(avg_ms, 2),
                        "min_ms": round(min_ms, 2),
                        "max_ms": round(max_ms, 2),
                        "rps": round(rps, 2),
                        "failure_pct": fail_pct,
                        "status": "PASS" if tier_pass else "FAIL",
                    })
                else:
                    passed = req_count > 0 and avg_ms <= max_avg_ms and fail_pct <= max_fail_pct
                    cases.append({
                        "id": f"LOAD-{case_seq:03d}",
                        "module": f"{users}_users",
                        "name": f"[{users} users] {name}",
                        "users": users,
                        "expected": f"avg <= {max_avg_ms:.0f}ms, failure <= {max_fail_pct:.1f}%, reqs > 0",
                        "actual": f"reqs={req_count}, avg={avg_ms:.1f}ms, min={min_ms:.1f}ms, max={max_ms:.1f}ms, rps={rps:.1f}, fail={fail_pct:.2f}%",
                        "status": "PASS" if passed else "FAIL",
                        "duration": round(avg_ms / 1000.0, 4),
                    })
                    case_seq += 1

    (REPORTS_DIR / "load_summary.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    (REPORTS_DIR / "load_cases.json").write_text(json.dumps(cases, indent=2), encoding="utf-8")

    # Write JUnit XML
    total = len(cases)
    failures = sum(1 for c in cases if c["status"] == "FAIL")
    suite = ET.Element("testsuite", name="LocustLoadTests", tests=str(total), failures=str(failures), errors="0", skipped="0")
    for c in cases:
        tc = ET.SubElement(suite, "testcase", classname=f"load.{c['module']}", name=c["name"], time=str(c["duration"]))
        if c["status"] == "FAIL":
            fail_el = ET.SubElement(tc, "failure", message=c["expected"])
            fail_el.text = c["actual"]
    tree = ET.ElementTree(suite)
    tree.write(REPORTS_DIR / "load_junit.xml", encoding="utf-8", xml_declaration=True)

    print(f"Locust load suite completed: {total} cases ({total - failures} passed, {failures} failed)")
    if total < 300:
        raise RuntimeError(f"Expected >= 300 load test cases, got {total}")


if __name__ == "__main__":
    main()
