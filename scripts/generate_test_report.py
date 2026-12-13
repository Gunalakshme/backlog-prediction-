import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

REPO_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = Path(os.environ.get("ARTIFACTS_INPUT_DIR", REPO_ROOT / "reports"))
OUTPUT_XLSX = Path(os.environ.get("OUTPUT_XLSX", REPO_ROOT / "reports" / "Test_Report.xlsx"))

HEADER_FILL = PatternFill(start_color="13483B", end_color="13483B", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
SUBHEADER_FILL = PatternFill(start_color="E2DBCB", end_color="E2DBCB", fill_type="solid")
SUBHEADER_FONT = Font(name="Calibri", size=11, bold=True, color="1B1813")
PASS_FILL = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
PASS_FONT = Font(name="Calibri", size=10, bold=True, color="1E4620")
FAIL_FILL = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
FAIL_FONT = Font(name="Calibri", size=10, bold=True, color="9C0006")
SKIP_FILL = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
SKIP_FONT = Font(name="Calibri", size=10, bold=True, color="7F6000")
TOTAL_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
TOTAL_FONT = Font(name="Calibri", size=11, bold=True, color="1B1813")
THIN_BORDER = Border(
    left=Side(style="thin", color="D0D7DE"),
    right=Side(style="thin", color="D0D7DE"),
    top=Side(style="thin", color="D0D7DE"),
    bottom=Side(style="thin", color="D0D7DE"),
)


def _find_files(pattern: str):
    return sorted(ARTIFACTS_DIR.rglob(pattern))


def _load_json_list(pattern: str):
    items = []
    for p in _find_files(pattern):
        try:
            data = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(data, list):
                items.extend(data)
        except Exception:
            pass
    return items


def _fallback_junit(pattern: str, prefix: str):
    items = []
    idx = 1
    for p in _find_files(pattern):
        try:
            root = ET.parse(p).getroot()
        except Exception:
            continue
        for tc in root.iter("testcase"):
            name = tc.attrib.get("name", f"test_{idx}")
            cls = tc.attrib.get("classname", prefix.lower())
            dur = float(tc.attrib.get("time", 0) or 0)
            fail = tc.find("failure")
            err = tc.find("error")
            skip = tc.find("skipped")
            if fail is not None or err is not None:
                status = "FAIL"
                node = fail if fail is not None else err
                actual = (node.attrib.get("message") or node.text or "Failed")[:250]
            elif skip is not None:
                status = "SKIP"
                actual = "Skipped"
            else:
                status = "PASS"
                actual = "Passed"
            items.append({
                "id": f"{prefix}-{idx:03d}",
                "module": cls.split(".")[-1],
                "name": name,
                "expected": f"Pass {name}",
                "actual": actual,
                "status": status,
                "duration": round(dur, 4),
            })
            idx += 1
    return items


def load_selenium():
    rows = _load_json_list("selenium_results*.json")
    if not rows:
        return _fallback_junit("*selenium*junit*.xml", "SEL")
    rows.sort(key=lambda r: (r.get("module", ""), r.get("name", "")))
    for i, r in enumerate(rows, start=1):
        r["id"] = f"SEL-{i:03d}"
    return rows


def load_appium():
    rows = _load_json_list("appium_results_shard_*.json")
    if not rows:
        return _fallback_junit("*appium*junit*.xml", "APP")
    rows.sort(key=lambda r: (r.get("module", ""), r.get("name", "")))
    for i, r in enumerate(rows, start=1):
        r["id"] = f"APP-{i:03d}"
    return rows


def load_flutter():
    rows = _load_json_list("flutter_results.json")
    if not rows:
        return _fallback_junit("*flutter*junit*.xml", "FLT")
    for i, r in enumerate(rows, start=1):
        r["id"] = r.get("id") or f"FLT-{i:03d}"
    return rows


def load_locust():
    summaries = _load_json_list("load_summary.json")
    cases = _load_json_list("load_cases.json")
    if not cases:
        cases = _fallback_junit("*load*junit*.xml", "LOAD")
    summaries.sort(key=lambda s: s.get("users", 0))
    return summaries, cases


def load_security():
    rows = _load_json_list("security_results.json")
    if not rows:
        return _fallback_junit("*security*junit*.xml", "SEC")
    for i, r in enumerate(rows, start=1):
        r["id"] = r.get("id") or f"SEC-{i:03d}"
    return rows


def _style_header(ws, row_idx, headers):
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=text)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 24


def _apply_status_style(cell, status: str):
    st = str(status).upper()
    if st == "PASS":
        cell.fill = PASS_FILL
        cell.font = PASS_FONT
    elif st == "FAIL":
        cell.fill = FAIL_FILL
        cell.font = FAIL_FONT
    else:
        cell.fill = SKIP_FILL
        cell.font = SKIP_FONT
    cell.alignment = Alignment(horizontal="center", vertical="center")


def _auto_fit_columns(ws, max_width=55):
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 10
        for cell in col:
            val = "" if cell.value is None else str(cell.value)
            first_line = val.splitlines()[0] if val else ""
            if len(first_line) > max_len:
                max_len = len(first_line)
        ws.column_dimensions[col_letter].width = min(max_len + 4, max_width)


def _write_standard_sheet(wb, title, rows):
    ws = wb.create_sheet(title=title)
    headers = ["Test ID", "Module", "Test Case", "Expected", "Actual", "Status", "Duration (s)"]
    _style_header(ws, 1, headers)
    ws.freeze_panes = "A2"

    for row_idx, r in enumerate(rows, start=2):
        vals = [
            r.get("id", f"TC-{row_idx-1}"),
            r.get("module", title),
            r.get("name", ""),
            r.get("expected", ""),
            r.get("actual", ""),
            r.get("status", "FAIL"),
            round(float(r.get("duration", 0.0) or 0.0), 4),
        ]
        for col_idx, val in enumerate(vals, start=1):
            c = ws.cell(row=row_idx, column=col_idx, value=val)
            c.border = THIN_BORDER
            c.alignment = Alignment(vertical="center", wrap_text=True)
            if col_idx == 6:
                _apply_status_style(c, str(val))
            elif col_idx == 7:
                c.alignment = Alignment(horizontal="right", vertical="center")
                c.number_format = "0.000"
    _auto_fit_columns(ws)


def _write_load_sheet(wb, summaries, cases):
    ws = wb.create_sheet(title="Load Test")
    sum_headers = [
        "Users", "Requests", "Failures", "Avg Response (ms)",
        "Min Response (ms)", "Max Response (ms)", "RPS", "Failure %", "Status",
    ]
    _style_header(ws, 1, sum_headers)
    for idx, s in enumerate(summaries, start=2):
        vals = [
            s.get("users", 0),
            s.get("requests", 0),
            s.get("failures", 0),
            s.get("avg_ms", 0.0),
            s.get("min_ms", 0.0),
            s.get("max_ms", 0.0),
            s.get("rps", 0.0),
            s.get("failure_pct", 0.0),
            s.get("status", "PASS"),
        ]
        for col_idx, val in enumerate(vals, start=1):
            c = ws.cell(row=idx, column=col_idx, value=val)
            c.border = THIN_BORDER
            if col_idx == 9:
                _apply_status_style(c, str(val))
            else:
                c.alignment = Alignment(horizontal="center", vertical="center")

    start_row = max(len(summaries) + 3, 4)
    case_headers = ["Test ID", "Module", "Test Case", "Expected", "Actual", "Status", "Duration (s)"]
    _style_header(ws, start_row, case_headers)
    for offset, r in enumerate(cases, start=1):
        row_idx = start_row + offset
        vals = [
            r.get("id", f"LOAD-{offset:03d}"),
            r.get("module", "load"),
            r.get("name", ""),
            r.get("expected", ""),
            r.get("actual", ""),
            r.get("status", "FAIL"),
            round(float(r.get("duration", 0.0) or 0.0), 4),
        ]
        for col_idx, val in enumerate(vals, start=1):
            c = ws.cell(row=row_idx, column=col_idx, value=val)
            c.border = THIN_BORDER
            c.alignment = Alignment(vertical="center", wrap_text=True)
            if col_idx == 6:
                _apply_status_style(c, str(val))
            elif col_idx == 7:
                c.alignment = Alignment(horizontal="right", vertical="center")
                c.number_format = "0.000"
    _auto_fit_columns(ws)


def _write_security_sheet(wb, rows):
    ws = wb.create_sheet(title="Security")
    headers = [
        "Test ID", "Tool", "Module", "Test Case / Vulnerability", "Severity",
        "File / URL", "Expected", "Actual", "Fix Suggestion", "Status", "Duration (s)",
    ]
    _style_header(ws, 1, headers)
    ws.freeze_panes = "A2"

    for row_idx, r in enumerate(rows, start=2):
        vals = [
            r.get("id", f"SEC-{row_idx-1:03d}"),
            r.get("tool", "Security"),
            r.get("module", "Security"),
            r.get("vulnerability", r.get("name", "")),
            r.get("severity", "Info"),
            r.get("location", ""),
            r.get("expected", ""),
            r.get("actual", ""),
            r.get("fix", ""),
            r.get("status", "FAIL"),
            round(float(r.get("duration", 0.0) or 0.0), 4),
        ]
        for col_idx, val in enumerate(vals, start=1):
            c = ws.cell(row=row_idx, column=col_idx, value=val)
            c.border = THIN_BORDER
            c.alignment = Alignment(vertical="center", wrap_text=True)
            if col_idx == 10:
                _apply_status_style(c, str(val))
            elif col_idx == 11:
                c.alignment = Alignment(horizontal="right", vertical="center")
                c.number_format = "0.000"
    _auto_fit_columns(ws)


def _stats(rows):
    total = len(rows)
    passed = sum(1 for r in rows if str(r.get("status", "")).upper() == "PASS")
    failed = sum(1 for r in rows if str(r.get("status", "")).upper() == "FAIL")
    skipped = sum(1 for r in rows if str(r.get("status", "")).upper() == "SKIP")
    pct = round((passed / total * 100.0), 2) if total else 0.0
    return total, passed, failed, skipped, pct


def main():
    selenium_rows = load_selenium()
    appium_rows = load_appium()
    flutter_rows = load_flutter()
    load_summaries, load_cases = load_locust()
    security_rows = load_security()

    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Summary"

    ws_sum["A1"] = "Arrear Prediction & Exam Planner — CI Test Report"
    ws_sum["A1"].font = Font(name="Calibri", size=15, bold=True, color="13483B")
    ws_sum.merge_cells("A1:F1")

    headers = ["Category", "Total", "Passed", "Failed", "Skipped", "Pass %"]
    _style_header(ws_sum, 3, headers)

    categories = [
        ("Selenium", selenium_rows),
        ("Appium", appium_rows),
        ("Flutter", flutter_rows),
        ("Load Test", load_cases),
        ("Security", security_rows),
    ]

    grand_total = grand_passed = grand_failed = grand_skipped = 0
    summary_json = {}

    for offset, (cat, rows) in enumerate(categories, start=4):
        total, passed, failed, skipped, pct = _stats(rows)
        grand_total += total
        grand_passed += passed
        grand_failed += failed
        grand_skipped += skipped
        summary_json[cat] = {
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "pass_pct": pct,
        }
        vals = [cat, total, passed, failed, skipped, pct]
        for col_idx, val in enumerate(vals, start=1):
            c = ws_sum.cell(row=offset, column=col_idx, value=val)
            c.border = THIN_BORDER
            c.alignment = Alignment(horizontal="left" if col_idx == 1 else "center", vertical="center")
            if col_idx == 3:
                c.font = PASS_FONT
            elif col_idx == 4 and failed > 0:
                c.font = FAIL_FONT
            elif col_idx == 6:
                c.number_format = "0.00"

    grand_pct = round((grand_passed / grand_total * 100.0), 2) if grand_total else 0.0
    total_row = 4 + len(categories)
    for col_idx, val in enumerate(["TOTAL", grand_total, grand_passed, grand_failed, grand_skipped, grand_pct], start=1):
        c = ws_sum.cell(row=total_row, column=col_idx, value=val)
        c.fill = TOTAL_FILL
        c.font = TOTAL_FONT
        c.border = THIN_BORDER
        c.alignment = Alignment(horizontal="left" if col_idx == 1 else "center", vertical="center")
        if col_idx == 6:
            c.number_format = "0.00"

    # Chart on Summary sheet
    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Test Results by Category (Passed vs Failed)"
    chart.y_axis.title = "Test Count"
    chart.x_axis.title = "Category"
    data = Reference(ws_sum, min_col=3, max_col=4, min_row=3, max_row=3 + len(categories))
    cats = Reference(ws_sum, min_col=1, min_row=4, max_row=3 + len(categories))
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 18
    chart.height = 10
    ws_sum.add_chart(chart, "A11")
    _auto_fit_columns(ws_sum, max_width=32)

    _write_standard_sheet(wb, "Selenium", selenium_rows)
    _write_standard_sheet(wb, "Appium", appium_rows)
    _write_standard_sheet(wb, "Flutter", flutter_rows)
    _write_load_sheet(wb, load_summaries, load_cases)
    _write_security_sheet(wb, security_rows)

    OUTPUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUTPUT_XLSX)

    summary_json["TOTAL"] = {
        "total": grand_total,
        "passed": grand_passed,
        "failed": grand_failed,
        "skipped": grand_skipped,
        "pass_pct": grand_pct,
    }
    (OUTPUT_XLSX.parent / "summary.json").write_text(json.dumps(summary_json, indent=2), encoding="utf-8")
    print(json.dumps(summary_json, indent=2))


if __name__ == "__main__":
    main()
