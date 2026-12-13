import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "reports"


def parse_npm_audit(path: Path):
    checks = []
    if not path.exists():
        return checks
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except Exception as exc:
        return [{
            "tool": "npm audit",
            "module": "Dependencies",
            "vulnerability": "npm audit JSON parse",
            "severity": "Info",
            "location": "package-lock.json",
            "fix": "Ensure npm audit runs cleanly.",
            "expected": "Valid npm audit output",
            "actual": str(exc),
            "status": "FAIL",
            "duration": 0.0,
        }]

    vulns = data.get("vulnerabilities", {}) or {}
    meta_vulns = (data.get("metadata", {}) or {}).get("vulnerabilities", {}) or {}
    for sev in ["critical", "high", "moderate", "low", "info"]:
        count = int(meta_vulns.get(sev, 0) or 0)
        passed = count == 0 if sev in ("critical", "high") else True
        checks.append({
            "tool": "npm audit",
            "module": "npm Severity Gate",
            "vulnerability": f"npm {sev} vulnerability threshold",
            "severity": sev.capitalize(),
            "location": "package-lock.json",
            "fix": "Run npm audit fix or upgrade affected packages." if count else "No action needed",
            "expected": f"0 {sev} vulnerabilities" if sev in ("critical", "high") else f"Tracked {sev} count",
            "actual": f"{count} {sev} vulnerabilities found",
            "status": "PASS" if passed else "FAIL",
            "duration": 0.0,
        })

    for pkg_name, info in vulns.items():
        sev = str(info.get("severity", "unknown")).capitalize()
        via = info.get("via", [])
        titles = []
        for v in via:
            if isinstance(v, dict) and v.get("title"):
                titles.append(v["title"])
            elif isinstance(v, str):
                titles.append(v)
        summary = "; ".join(titles[:2]) or f"Vulnerability in {pkg_name}"
        checks.append({
            "tool": "npm audit",
            "module": "npm Packages",
            "vulnerability": f"{pkg_name}: {summary}",
            "severity": sev,
            "location": f"node_modules/{pkg_name}",
            "fix": f"Update {pkg_name} ({info.get('fixAvailable', 'check advisory')})",
            "expected": f"No known vulnerability in {pkg_name}",
            "actual": f"{sev} advisory ({summary})",
            "status": "FAIL",
            "duration": 0.0,
        })
    return checks


def parse_trivy(path: Path):
    checks = []
    if not path.exists():
        return checks
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except Exception as exc:
        return [{
            "tool": "Trivy",
            "module": "Filesystem Scan",
            "vulnerability": "Trivy JSON parse",
            "severity": "Info",
            "location": ".",
            "fix": "Verify Trivy scan output.",
            "expected": "Valid Trivy JSON report",
            "actual": str(exc),
            "status": "FAIL",
            "duration": 0.0,
        }]

    results = data.get("Results", []) or []
    for res in results:
        target = res.get("Target", "workspace")
        vulns = res.get("Vulnerabilities", []) or []
        misconfigs = res.get("Misconfigurations", []) or []
        secrets = res.get("Secrets", []) or []

        checks.append({
            "tool": "Trivy",
            "module": "Target Scan",
            "vulnerability": f"Clean Trivy scan for {target}",
            "severity": "Info",
            "location": target,
            "fix": "Keep dependencies and configs updated.",
            "expected": "0 high/critical vulnerabilities or secrets",
            "actual": f"{len(vulns)} vulns, {len(misconfigs)} misconfigs, {len(secrets)} secrets",
            "status": "PASS" if (len(vulns) == 0 and len(secrets) == 0) else "FAIL",
            "duration": 0.0,
        })

        for v in vulns:
            sev = str(v.get("Severity", "MEDIUM")).capitalize()
            vid = v.get("VulnerabilityID", "CVE")
            pkg = v.get("PkgName", "pkg")
            fixed = v.get("FixedVersion", "upgrade package")
            checks.append({
                "tool": "Trivy",
                "module": "Dependencies",
                "vulnerability": f"{vid} in {pkg} ({v.get('Title', '')[:80]})",
                "severity": sev,
                "location": target,
                "fix": f"Upgrade {pkg} from {v.get('InstalledVersion', '?')} to {fixed}",
                "expected": f"No {vid} in {pkg}",
                "actual": f"{sev}: {vid} ({v.get('InstalledVersion', '?')})",
                "status": "FAIL",
                "duration": 0.0,
            })

        for m in misconfigs:
            sev = str(m.get("Severity", "MEDIUM")).capitalize()
            checks.append({
                "tool": "Trivy",
                "module": "Misconfiguration",
                "vulnerability": f"{m.get('ID', 'MISCONF')}: {m.get('Title', '')}",
                "severity": sev,
                "location": target,
                "fix": m.get("Resolution", "Review configuration"),
                "expected": f"Pass {m.get('ID', 'check')}",
                "actual": f"{sev}: {m.get('Message', m.get('Title', ''))[:160]}",
                "status": "FAIL" if m.get("Status") == "FAIL" else "PASS",
                "duration": 0.0,
            })

        for s in secrets:
            sev = str(s.get("Severity", "HIGH")).capitalize()
            checks.append({
                "tool": "Trivy",
                "module": "Secrets",
                "vulnerability": f"Secret detected: {s.get('RuleID', 'secret')} ({s.get('Title', '')})",
                "severity": sev,
                "location": target,
                "fix": "Revoke exposed secret and move to environment/secret manager.",
                "expected": "No hardcoded secrets in repository",
                "actual": f"Match at line {s.get('StartLine', '?')}",
                "status": "FAIL",
                "duration": 0.0,
            })

    if not results:
        checks.append({
            "tool": "Trivy",
            "module": "Filesystem Scan",
            "vulnerability": "Repository vulnerability, secret & config scan",
            "severity": "Info",
            "location": ".",
            "fix": "None required",
            "expected": "0 vulnerabilities/secrets",
            "actual": "0 findings across repository",
            "status": "PASS",
            "duration": 0.0,
        })
    return checks


def parse_zap(json_path: Path, stdout_path: Path):
    checks = []
    seen_ids = set()

    # 1. Parse alerts from zap_report.json
    if json_path.exists():
        try:
            data = json.loads(json_path.read_text(encoding="utf-8", errors="ignore"))
            for site in data.get("site", []) or []:
                site_name = site.get("@name", "http://127.0.0.1:4173")
                for alert in site.get("alerts", []) or []:
                    pid = str(alert.get("pluginid", ""))
                    name = alert.get("name") or alert.get("alert") or f"ZAP-{pid}"
                    risk_desc = str(alert.get("riskdesc", "Low")).split(" ")[0]
                    solution = re.sub(r"<[^>]+>", "", alert.get("solution", "")).strip()[:200]
                    instances = alert.get("instances", []) or []
                    uri = instances[0].get("uri", site_name) if instances else site_name
                    seen_ids.add(pid)
                    checks.append({
                        "tool": "OWASP ZAP",
                        "module": "ZAP Passive Rule",
                        "vulnerability": f"[{pid}] {name}",
                        "severity": risk_desc,
                        "location": uri,
                        "fix": solution or "Apply OWASP recommended header/config remediation.",
                        "expected": f"ZAP rule {pid} ({name}) passes",
                        "actual": f"WARN/FAIL ({len(instances)} instance(s), risk={alert.get('riskdesc', '')})",
                        "status": "FAIL",
                        "duration": 0.0,
                    })
        except Exception:
            pass

    # 2. Parse EVERY ZAP rule line (PASS / WARN-NEW / FAIL-NEW / IGNORE) from zap_stdout.txt
    if stdout_path.exists():
        txt = stdout_path.read_text(encoding="utf-8", errors="ignore")
        # Format: PASS: Cookie No HttpOnly Flag [10010]
        # Format: WARN-NEW: Content Security Policy (CSP) Header Not Set [10038] x 3
        pattern = re.compile(r"^(PASS|WARN-NEW|WARN-INPROG|FAIL-NEW|FAIL-INPROG|IGNORE):\s+(.+?)\s+\[(\d+)\](.*)$")
        for line in txt.splitlines():
            m = pattern.match(line.strip())
            if not m:
                continue
            outcome, rule_name, rule_id, extra = m.groups()
            if rule_id in seen_ids:
                continue
            seen_ids.add(rule_id)
            passed = outcome in ("PASS", "IGNORE")
            sev = "Info" if passed else ("High" if outcome.startswith("FAIL") else "Medium")
            checks.append({
                "tool": "OWASP ZAP",
                "module": "ZAP Passive Rule",
                "vulnerability": f"[{rule_id}] {rule_name}",
                "severity": sev,
                "location": "http://127.0.0.1:4173",
                "fix": "None required" if passed else f"Address ZAP alert [{rule_id}] {rule_name}.",
                "expected": f"ZAP rule {rule_id} passes",
                "actual": f"{outcome}{extra}".strip(),
                "status": "PASS" if passed else "FAIL",
                "duration": 0.0,
            })

    return checks


def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    all_checks = []

    pytest_path = REPORTS_DIR / "security_pytest.json"
    if pytest_path.exists():
        all_checks.extend(json.loads(pytest_path.read_text(encoding="utf-8", errors="ignore")))

    all_checks.extend(parse_npm_audit(REPORTS_DIR / "npm_audit.json"))
    all_checks.extend(parse_trivy(REPORTS_DIR / "trivy_fs.json"))
    all_checks.extend(parse_zap(REPORTS_DIR / "zap_report.json", REPORTS_DIR / "zap_stdout.txt"))

    for idx, c in enumerate(all_checks, start=1):
        c["id"] = f"SEC-{idx:03d}"

    (REPORTS_DIR / "security_results.json").write_text(json.dumps(all_checks, indent=2), encoding="utf-8")

    total = len(all_checks)
    failed = sum(1 for c in all_checks if c["status"] == "FAIL")
    skipped = sum(1 for c in all_checks if c["status"] == "SKIP")

    suite = ET.Element(
        "testsuite",
        name="SecurityScansAndTests",
        tests=str(total),
        failures=str(failed),
        errors="0",
        skipped=str(skipped),
    )
    for c in all_checks:
        tc = ET.SubElement(
            suite,
            "testcase",
            classname=f"security.{c['tool'].lower().replace(' ', '_')}",
            name=f"{c['id']} {c['vulnerability'][:120]}",
            time=str(c.get("duration", 0.0)),
        )
        if c["status"] == "FAIL":
            f_el = ET.SubElement(tc, "failure", message=c["expected"])
            f_el.text = f"[{c['severity']}] {c['actual']} | Fix: {c['fix']}"
    ET.ElementTree(suite).write(REPORTS_DIR / "security_junit.xml", encoding="utf-8", xml_declaration=True)
    print(f"Security aggregation complete: {total} checks ({total - failed - skipped} passed, {failed} failed)")


if __name__ == "__main__":
    main()
