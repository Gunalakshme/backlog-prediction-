import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main():
    if len(sys.argv) < 3:
        print("Usage: parse_flutter_json.py <flutter_machine.jsonl> <out_dir>")
        sys.exit(1)

    in_path = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)

    suites = {}
    tests = {}
    errors = {}
    results = []

    for line in in_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue

        ev_type = ev.get("type")
        if ev_type == "suite":
            s = ev.get("suite", {})
            suites[s.get("id")] = Path(s.get("path", "flutter_test")).stem
        elif ev_type == "testStart":
            t = ev.get("test", {})
            tid = t.get("id")
            name = t.get("name", "")
            # Ignore internal loading pseudo-tests
            if name.startswith("loading "):
                continue
            tests[tid] = {
                "id": tid,
                "name": name,
                "suite_id": t.get("suiteID"),
                "start_time": ev.get("time", 0),
            }
        elif ev_type == "error":
            tid = ev.get("testID")
            errors.setdefault(tid, []).append(ev.get("error", ""))
        elif ev_type == "testDone":
            tid = ev.get("testID")
            if tid not in tests or ev.get("hidden", False):
                continue
            t = tests[tid]
            raw_result = ev.get("result", "error")
            skipped = bool(ev.get("skipped", False))
            if skipped:
                status = "SKIP"
                actual = "Skipped"
            elif raw_result == "success":
                status = "PASS"
                actual = "Dart/Widget assertion passed"
            else:
                status = "FAIL"
                err_msgs = errors.get(tid, [])
                actual = (err_msgs[0] if err_msgs else f"Result: {raw_result}").splitlines()[0][:300]

            dur_ms = max(0, (ev.get("time", 0) or 0) - (t.get("start_time", 0) or 0))
            suite_name = suites.get(t.get("suite_id"), "flutter_test")
            results.append({
                "module": suite_name,
                "name": t["name"],
                "expected": f"Flutter test '{t['name']}' passes",
                "actual": actual,
                "status": status,
                "duration": round(dur_ms / 1000.0, 4),
            })

    for idx, r in enumerate(results, start=1):
        r["id"] = f"FLT-{idx:03d}"

    (out_dir / "flutter_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    total = len(results)
    failed = sum(1 for r in results if r["status"] == "FAIL")
    skipped = sum(1 for r in results if r["status"] == "SKIP")
    suite_el = ET.Element(
        "testsuite",
        name="FlutterUnitAndWidgetTests",
        tests=str(total),
        failures=str(failed),
        errors="0",
        skipped=str(skipped),
    )
    for r in results:
        tc = ET.SubElement(
            suite_el,
            "testcase",
            classname=f"flutter.{r['module']}",
            name=r["name"],
            time=str(r["duration"]),
        )
        if r["status"] == "FAIL":
            f_el = ET.SubElement(tc, "failure", message=r["expected"])
            f_el.text = r["actual"]
        elif r["status"] == "SKIP":
            ET.SubElement(tc, "skipped")
    ET.ElementTree(suite_el).write(out_dir / "flutter_junit.xml", encoding="utf-8", xml_declaration=True)
    print(f"Parsed {total} Flutter tests ({total - failed - skipped} passed, {failed} failed, {skipped} skipped)")


if __name__ == "__main__":
    main()
