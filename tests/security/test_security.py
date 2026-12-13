import json
import os
import re
import time
from pathlib import Path

import pytest
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "reports"
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:4173")

_SEC_RESULTS = {}


def _build_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1280,800")

    chrome_bin = os.environ.get("CHROME_BIN")
    if chrome_bin and Path(chrome_bin).exists():
        options.binary_location = chrome_bin
    chromedriver_path = os.environ.get("CHROMEDRIVER_PATH")
    if chromedriver_path and Path(chromedriver_path).exists():
        return webdriver.Chrome(service=Service(executable_path=chromedriver_path), options=options)
    try:
        return webdriver.Chrome(options=options)
    except Exception:
        from webdriver_manager.chrome import ChromeDriverManager
        return webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)


@pytest.fixture(scope="session")
def sec_url():
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            r = requests.get(APP_URL, timeout=2)
            if r.status_code < 500:
                return APP_URL
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Website unreachable at {APP_URL}")


@pytest.fixture(scope="module")
def sec_browser(sec_url):
    driver = _build_driver()
    driver.implicitly_wait(1.5)
    driver.get(sec_url)
    yield driver
    driver.quit()


@pytest.fixture
def clean_sec_browser(sec_browser, sec_url):
    sec_browser.get(sec_url)
    sec_browser.execute_script("window.localStorage.clear(); window.__xss = false;")
    sec_browser.get(sec_url)
    WebDriverWait(sec_browser, 10).until(
        EC.presence_of_element_located((By.XPATH, "//h1[contains(., 'Arrear Predictor')]"))
    )
    sec_browser.execute_script("window.__xss = false;")
    return sec_browser


def _record_meta(item, meta):
    item._sec_meta = meta


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.failed):
        meta = getattr(item, "_sec_meta", {})
        module_name = meta.get("module") or (item.module.__name__.split(".")[-1] if item.module else "security")
        expected = meta.get("expected") or ((item.obj.__doc__ or "").strip().splitlines()[0] if getattr(item, "obj", None) and item.obj.__doc__ else f"Security check passes for {item.name}")
        if rep.passed:
            status = "PASS"
            actual = meta.get("actual", "Security control verified")
        elif rep.skipped:
            status = "SKIP"
            actual = "Skipped"
        else:
            status = "FAIL"
            actual = meta.get("actual") or (str(rep.longrepr).splitlines()[-1][:300] if rep.longrepr else "Security check failed")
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


# -------------------- 1. HTTP Security Headers & Transport (14 checks) --------------------

SECURITY_HEADERS = [
    ("X-Content-Type-Options", "nosniff", "Medium", "Add X-Content-Type-Options: nosniff header at reverse proxy/server."),
    ("X-Frame-Options", "DENY", "Medium", "Add X-Frame-Options: DENY or SAMEORIGIN to prevent clickjacking."),
    ("Content-Security-Policy", "default-src", "High", "Configure strict Content-Security-Policy header."),
    ("Strict-Transport-Security", "max-age", "High", "Serve over HTTPS with Strict-Transport-Security header."),
    ("Referrer-Policy", "no-referrer", "Low", "Add Referrer-Policy: strict-origin-when-cross-origin or no-referrer."),
    ("Permissions-Policy", "camera", "Low", "Add Permissions-Policy header restricting unused browser APIs."),
    ("Cross-Origin-Opener-Policy", "same-origin", "Low", "Set Cross-Origin-Opener-Policy: same-origin."),
    ("Cross-Origin-Resource-Policy", "same-origin", "Low", "Set Cross-Origin-Resource-Policy: same-origin."),
    ("X-XSS-Protection", "0", "Info", "Set explicit X-XSS-Protection or rely on strong CSP."),
    ("Cache-Control", "no-store", "Low", "Ensure sensitive responses specify Cache-Control policy."),
]


@pytest.mark.parametrize("header_name,expected_sub,severity,fix", SECURITY_HEADERS)
def test_http_security_header(request, sec_url, header_name, expected_sub, severity, fix):
    """Verify HTTP security header is configured on web server response."""
    resp = requests.get(sec_url, timeout=5)
    val = resp.headers.get(header_name)
    _record_meta(request.node, {
        "module": "HTTP Headers",
        "vulnerability": f"Missing/Weak {header_name} Header",
        "severity": severity,
        "location": sec_url,
        "fix": fix,
        "expected": f"{header_name} header present",
        "actual": f"{header_name}={val}" if val else f"{header_name} header absent",
    })
    assert val is not None and len(val.strip()) > 0, f"Missing security header: {header_name}"


def test_server_banner_not_leaking_version(request, sec_url):
    """Verify Server / X-Powered-By headers do not disclose detailed versions."""
    resp = requests.get(sec_url, timeout=5)
    server = resp.headers.get("Server", "")
    powered = resp.headers.get("X-Powered-By", "")
    _record_meta(request.node, {
        "module": "HTTP Headers",
        "vulnerability": "Server Version Disclosure",
        "severity": "Info",
        "location": sec_url,
        "fix": "Suppress Server and X-Powered-By version headers in production.",
    })
    assert not re.search(r"\d+\.\d+", server) and not powered, f"Disclosed: Server={server}, X-Powered-By={powered}"


def test_https_transport_enabled(request, sec_url):
    """Verify endpoint uses HTTPS transport in production deployment."""
    _record_meta(request.node, {
        "module": "Transport Security",
        "vulnerability": "Cleartext HTTP Transport (Non-HTTPS)",
        "severity": "Medium",
        "location": sec_url,
        "fix": "Terminate TLS/HTTPS at reverse proxy or CDN in production.",
        "expected": "URL scheme is https",
        "actual": f"Served over {sec_url.split('://')[0]}",
    })
    assert sec_url.startswith("https://"), f"Site served over HTTP: {sec_url}"


def test_cookies_secure_httponly_samesite_flags(request, sec_url):
    """Verify any Set-Cookie headers enforce HttpOnly, Secure, and SameSite flags."""
    resp = requests.get(sec_url, timeout=5)
    set_cookie = resp.headers.get("Set-Cookie", "")
    _record_meta(request.node, {
        "module": "Cookie Security",
        "vulnerability": "Insecure Cookie Flags",
        "severity": "Medium",
        "location": sec_url,
        "fix": "Mark session cookies HttpOnly, Secure, and SameSite=Strict.",
    })
    if set_cookie:
        lower = set_cookie.lower()
        assert "httponly" in lower and "samesite" in lower


def test_no_source_map_exposure(request, sec_url):
    """Verify production bundle does not serve .js.map source maps."""
    resp = requests.get(sec_url, timeout=5)
    m = re.search(r'src="(/assets/[^"]+\.js)"', resp.text)
    map_url = f"{sec_url}{m.group(1)}.map" if m else f"{sec_url}/assets/index.js.map"
    map_resp = requests.get(map_url, timeout=5)
    _record_meta(request.node, {
        "module": "Bundle Exposure",
        "vulnerability": "Exposed JavaScript Source Map",
        "severity": "Low",
        "location": map_url,
        "fix": "Ensure sourcemap: false in vite.config.js build options.",
    })
    assert "mappings" not in map_resp.text[:200]


# -------------------- 2. Path Traversal, Sensitive Files & HTTP Methods (25 checks) --------------------

SENSITIVE_PATHS = [
    "/.env", "/.env.local", "/.env.production", "/.git/config", "/.git/HEAD",
    "/package.json", "/package-lock.json", "/vite.config.js", "/web_to_app/pubspec.yaml",
    "/../../etc/passwd", "/..%2f..%2fetc%2fpasswd", "/%2e%2e/%2e%2e/etc/passwd",
    "/assets/../../package.json", "/admin/.env", "/config.json", "/backup.sql",
    "/db.sqlite", "/.htaccess", "/server-status", "/robots.txt.bak",
]


@pytest.mark.parametrize("path", SENSITIVE_PATHS)
def test_sensitive_path_not_exposed(request, sec_url, path):
    """Verify sensitive config/git/traversal path does not leak raw file contents."""
    url = f"{sec_url}{path}"
    resp = requests.get(url, timeout=5)
    body = resp.text
    leaked = any(tok in body for tok in ["[core]", "DB_PASSWORD", "arrear-predictor-app", "root:x:0:0", "flutter_lints"])
    _record_meta(request.node, {
        "module": "Path Traversal & Files",
        "vulnerability": f"Sensitive File Exposure ({path})",
        "severity": "High",
        "location": url,
        "fix": "Block dotfiles, repo metadata, and directory traversal at web server.",
    })
    assert not leaked, f"Sensitive contents leaked at {url}"


@pytest.mark.parametrize("method", ["TRACE", "TRACK", "PUT", "DELETE", "PATCH"])
def test_dangerous_http_methods_rejected(request, sec_url, method):
    """Verify dangerous HTTP methods do not return 2xx success."""
    resp = requests.request(method, sec_url, timeout=5)
    _record_meta(request.node, {
        "module": "HTTP Methods",
        "vulnerability": f"Unsafe HTTP Method Allowed ({method})",
        "severity": "Low",
        "location": sec_url,
        "fix": f"Disable {method} method on static web server.",
    })
    assert resp.status_code >= 400 or resp.status_code == 405, f"{method} returned {resp.status_code}"


# -------------------- 3. Static Code & Sensitive Data Exposure (23 checks) --------------------

DANGEROUS_PATTERNS = [
    ("eval(", "Dangerous eval() Usage", "High"),
    ("new Function(", "Dynamic Function() Constructor", "High"),
    ("dangerouslySetInnerHTML", "React dangerouslySetInnerHTML XSS Sink", "High"),
    ("document.write(", "DOM document.write() Sink", "Medium"),
    ("innerHTML =", "Direct innerHTML Assignment", "Medium"),
    ("outerHTML =", "Direct outerHTML Assignment", "Medium"),
    ("AKIA", "Potential Hardcoded AWS Key", "Critical"),
    ("PRIVATE KEY", "Potential Hardcoded Private Key", "Critical"),
    ("ghp_", "Potential Hardcoded GitHub Token", "Critical"),
    ("sk_live_", "Potential Hardcoded Stripe Live Key", "Critical"),
    ("AIza", "Potential Hardcoded Google API Key", "High"),
    ("xoxb-", "Potential Hardcoded Slack Token", "Critical"),
    ("http://", "Insecure Non-HTTPS External URL in Source", "Low"),
]


@pytest.mark.parametrize("pattern,vuln_name,severity", DANGEROUS_PATTERNS)
def test_static_source_code_pattern(request, pattern, vuln_name, severity):
    """Scan React and Flutter source code for dangerous sinks and hardcoded secrets."""
    hits = []
    for folder in [REPO_ROOT / "src", REPO_ROOT / "web_to_app" / "lib"]:
        if not folder.exists():
            continue
        for f in folder.rglob("*"):
            if f.suffix in {".js", ".jsx", ".ts", ".tsx", ".dart"}:
                txt = f.read_text(encoding="utf-8", errors="ignore")
                for line_no, line in enumerate(txt.splitlines(), start=1):
                    if pattern in line:
                        if pattern == "http://" and ("localhost" in line or "127.0.0.1" in line or "xmlns" in line):
                            continue
                        hits.append(f"{f.relative_to(REPO_ROOT)}:{line_no}")
    _record_meta(request.node, {
        "module": "Static Code Audit",
        "vulnerability": vuln_name,
        "severity": severity,
        "location": "src/ & web_to_app/lib/",
        "fix": f"Remove or sanitize occurrences of {pattern} in application source.",
    })
    assert not hits, f"Found {pattern} in: {', '.join(hits[:5])}"


def test_no_mixed_content_in_built_dist(request):
    """Verify built dist/index.html contains no insecure http:// subresource URLs."""
    dist_idx = REPO_ROOT / "dist" / "index.html"
    _record_meta(request.node, {
        "module": "Mixed Content",
        "vulnerability": "Insecure HTTP Subresource in Built HTML",
        "severity": "Medium",
        "location": "dist/index.html",
        "fix": "Use HTTPS or relative URLs for all scripts, styles, and fonts.",
    })
    if dist_idx.exists():
        html = dist_idx.read_text(encoding="utf-8", errors="ignore")
        bad = re.findall(r'http://(?!localhost|127\.0\.0\.1)[^\s"\']+', html)
        assert not bad, f"Mixed content URLs: {bad}"


def test_localstorage_does_not_store_plaintext_passwords(request, clean_sec_browser):
    """Verify registered user passwords are hashed/omitted rather than plaintext in localStorage."""
    clean_sec_browser.find_element(By.XPATH, "//button[normalize-space()='Create Account']").click()
    clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. jane_doe']").send_keys("sec_test_user")
    clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='Min 4 chars']").send_keys("MySecretPass99!")
    clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. Jane Doe']").send_keys("Sec Test")
    clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. CSE-2026-44']").send_keys("CSE-SEC-01")
    clean_sec_browser.find_element(By.XPATH, "//button[contains(., 'Create Account & Login')]").click()
    WebDriverWait(clean_sec_browser, 5).until(
        EC.presence_of_element_located((By.XPATH, "//button[contains(., 'Exit')]"))
    )
    ap_users = clean_sec_browser.execute_script("return localStorage.getItem('ap_users');") or ""
    _record_meta(request.node, {
        "module": "Sensitive Data Exposure",
        "vulnerability": "Plaintext Password Stored in localStorage",
        "severity": "High",
        "location": "localStorage['ap_users']",
        "fix": "Hash passwords (e.g. PBKDF2/Argon2) on a backend server; never store plaintext passwords in localStorage.",
        "expected": "Plaintext password not stored in localStorage",
        "actual": "Plaintext password present in localStorage" if "MySecretPass99!" in ap_users else "Password not stored in plaintext",
    })
    assert "MySecretPass99!" not in ap_users, "Plaintext password exposed in localStorage['ap_users']"


def test_admin_table_does_not_expose_plaintext_passwords(request, clean_sec_browser):
    """Verify Admin directory does not render raw user passwords in DOM."""
    clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='Enter your registered username...']").send_keys("admin")
    clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='••••••••']").send_keys("admin123")
    clean_sec_browser.find_element(By.XPATH, "//button[contains(., 'Login to Console')]").click()
    WebDriverWait(clean_sec_browser, 5).until(
        EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Seed CSE/ECE/ME Demo Data')]"))
    ).click()
    WebDriverWait(clean_sec_browser, 5).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'Registered Accounts Directory (8 profiles)')]"))
    )
    page = clean_sec_browser.page_source
    _record_meta(request.node, {
        "module": "Sensitive Data Exposure",
        "vulnerability": "Plaintext Passwords Rendered in Admin Directory DOM",
        "severity": "High",
        "location": "Admin Console -> Registered Accounts Directory",
        "fix": "Remove password column from UI table and mask/hash stored credentials.",
    })
    assert "guna@2323" not in page and "password123" not in page, "Plaintext user passwords rendered in Admin table"


# -------------------- 4. Dynamic XSS Payload Tests (30 payloads * 3 inputs = 90 checks) --------------------

XSS_PAYLOADS = [
    "<script>window.__xss=1</script>",
    "<img src=x onerror=window.__xss=1>",
    "<svg onload=window.__xss=1>",
    "<body onload=window.__xss=1>",
    "'\"><script>window.__xss=1</script>",
    "<iframe src='javascript:window.__xss=1'></iframe>",
    "<details open ontoggle=window.__xss=1>",
    "<input autofocus onfocus=window.__xss=1>",
    "<marquee onstart=window.__xss=1>x</marquee>",
    "<video src=x onerror=window.__xss=1>",
    "<audio src=x onerror=window.__xss=1>",
    "<object data='javascript:window.__xss=1'>",
    "<a href='javascript:window.__xss=1'>click</a>",
    "<math><mtext><option><FAKEFAKE><option></option><mglyph><svg><mtext><textarea><path id=x onload=window.__xss=1>",
    "javascript:window.__xss=1",
    "<div style='width:expression(window.__xss=1)'>",
    "<ScRiPt>window.__xss=1</ScRiPt>",
    "%3Cscript%3Ewindow.__xss%3D1%3C%2Fscript%3E",
    "&lt;script&gt;window.__xss=1&lt;/script&gt;",
    "<img src=1 href=1 onerror=\"javascript:window.__xss=1\">",
    "<svg><script>window.__xss=1</script></svg>",
    "<form><button formaction='javascript:window.__xss=1'>X</button></form>",
    "<isindex type=image src=1 onerror=window.__xss=1>",
    "<embed src='javascript:window.__xss=1'>",
    "\"onmouseover=\"window.__xss=1",
    "'onfocus='window.__xss=1' autofocus='",
    "<script src=//evil.example/xss.js></script>",
    "<link rel=import href='javascript:window.__xss=1'>",
    "<table background='javascript:window.__xss=1'>",
    "<select autofocus onfocus=window.__xss=1></select>",
]


@pytest.mark.parametrize("payload_idx,payload", list(enumerate(XSS_PAYLOADS, start=1)))
@pytest.mark.parametrize("surface", ["login_username", "register_fullname", "register_roll"])
def test_xss_payload_neutralized(request, clean_sec_browser, payload_idx, payload, surface):
    """Verify XSS payload does not execute script or inject DOM script tags."""
    _record_meta(request.node, {
        "module": f"XSS ({surface})",
        "vulnerability": f"Reflected/DOM XSS Check #{payload_idx} ({surface})",
        "severity": "High",
        "location": f"{APP_URL} [{surface}]",
        "fix": "Ensure React JSX escaping is preserved and validate/sanitize untrusted strings.",
    })
    if surface == "login_username":
        u_el = clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='Enter your registered username...']")
        u_el.send_keys(payload)
        clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='••••••••']").send_keys("badpass")
        clean_sec_browser.find_element(By.XPATH, "//button[contains(., 'Login to Console')]").click()
    else:
        clean_sec_browser.find_element(By.XPATH, "//button[normalize-space()='Create Account']").click()
        clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. jane_doe']").send_keys(f"xss_{surface}_{payload_idx}")
        clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='Min 4 chars']").send_keys("pass1234")
        name_el = clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. Jane Doe']")
        roll_el = clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. CSE-2026-44']")
        if surface == "register_fullname":
            name_el.send_keys(payload)
            roll_el.send_keys("CSE-01")
        else:
            name_el.send_keys("Safe Name")
            roll_el.send_keys(payload)
        clean_sec_browser.find_element(By.XPATH, "//button[contains(., 'Create Account & Login')]").click()

    xss_triggered = clean_sec_browser.execute_script("return Boolean(window.__xss);")
    injected_scripts = clean_sec_browser.execute_script(
        "return Array.from(document.querySelectorAll('script')).filter(s => (s.textContent || '').includes('__xss')).length;"
    )
    assert not xss_triggered and injected_scripts == 0


# -------------------- 5. SQLi / NoSQLi / Command Auth-Bypass Tests (40 * 2 = 80 checks) --------------------

INJECTION_PAYLOADS = [
    "' OR '1'='1",
    "' OR 1=1 --",
    "admin'--",
    "\" OR \"\"=\"",
    "' OR 'x'='x",
    "1' OR '1'='1' /*",
    "admin' #",
    "') OR ('1'='1",
    "'; DROP TABLE users;--",
    "1; SELECT * FROM users",
    "' UNION SELECT 1,2,3--",
    "{\"$ne\": null}",
    "{\"$gt\": \"\"}",
    "{\"$regex\": \".*\"}",
    "admin' OR '1'='1",
    "' OR true--",
    "admin\" OR \"1\"=\"1",
    "1' AND 1=0 UNION SELECT 'admin','admin123'--",
    "'; EXEC xp_cmdshell('whoami');--",
    "' OR SLEEP(5)--",
    "1' WAITFOR DELAY '0:0:5'--",
    "{{7*7}}",
    "${7*7}",
    "#{7*7}",
    "<%= 7*7 %>",
    "$(id)",
    "`whoami`",
    "; ls -la",
    "| cat /etc/passwd",
    "&& echo pwned",
    "../admin",
    "admin\x00",
    "admin%00",
    "' OR 1=1 LIMIT 1--",
    "' OR ''='",
    "x' OR 1=1 OR 'x'='y",
    "admin' AND '1'='1",
    "1 OR 1=1",
    "true, $where: '1 == 1'",
    "{$where: 'return true'}",
]


@pytest.mark.parametrize("payload_idx,payload", list(enumerate(INJECTION_PAYLOADS, start=1)))
@pytest.mark.parametrize("target_field", ["username_bypass", "admin_password_bypass"])
def test_injection_auth_bypass_rejected(request, clean_sec_browser, payload_idx, payload, target_field):
    """Verify SQLi/NoSQLi/SSTI/Command injection payloads cannot bypass authentication."""
    _record_meta(request.node, {
        "module": f"Auth Injection ({target_field})",
        "vulnerability": f"Auth Bypass Injection Check #{payload_idx} ({target_field})",
        "severity": "Critical",
        "location": f"{APP_URL} [Login]",
        "fix": "Validate credentials strictly using parameterized queries / constant-time comparisons.",
    })
    u_el = clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='Enter your registered username...']")
    p_el = clean_sec_browser.find_element(By.CSS_SELECTOR, "input[placeholder='••••••••']")
    if target_field == "username_bypass":
        u_el.send_keys(payload)
        p_el.send_keys("invalid")
    else:
        u_el.send_keys("admin")
        p_el.send_keys(payload)
    clean_sec_browser.find_element(By.XPATH, "//button[contains(., 'Login to Console')]").click()

    # Must stay on Sign In screen and never enter console
    assert len(clean_sec_browser.find_elements(By.XPATH, "//button[contains(., 'Exit')]")) == 0
    assert len(clean_sec_browser.find_elements(By.XPATH, "//h2[contains(., 'Account Sign In')]")) == 1
