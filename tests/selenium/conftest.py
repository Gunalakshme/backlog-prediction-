import json
import os
import time
import urllib.request
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "reports"
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:4173")

_COLLECTED_RESULTS = {}


def _build_chrome_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1440,900")
    options.set_capability("goog:loggingPrefs", {"browser": "SEVERE"})

    chrome_bin = os.environ.get("CHROME_BIN")
    if chrome_bin and Path(chrome_bin).exists():
        options.binary_location = chrome_bin

    chromedriver_path = os.environ.get("CHROMEDRIVER_PATH")
    if chromedriver_path and Path(chromedriver_path).exists():
        service = Service(executable_path=chromedriver_path)
        return webdriver.Chrome(service=service, options=options)

    try:
        return webdriver.Chrome(options=options)
    except Exception:
        from webdriver_manager.chrome import ChromeDriverManager

        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=options)


@pytest.fixture(scope="session")
def base_url():
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(APP_URL, timeout=2) as resp:
                if resp.status < 500:
                    return APP_URL
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Website is not reachable at {APP_URL}")


@pytest.fixture(scope="module")
def browser(base_url):
    driver = _build_chrome_driver()
    driver.implicitly_wait(2)
    driver.get(base_url)
    yield driver
    driver.quit()


@pytest.fixture
def fresh_app(browser, base_url):
    browser.set_window_size(1440, 900)
    if not browser.current_url.startswith(base_url):
        browser.get(base_url)
    browser.execute_script("window.localStorage.clear();")
    browser.get(base_url)
    WebDriverWait(browser, 10).until(
        EC.presence_of_element_located((By.XPATH, "//h1[contains(., 'Arrear Predictor')]"))
    )
    return browser


def login_as(driver, username, password):
    sign_in_tabs = driver.find_elements(By.XPATH, "//button[normalize-space()='Sign In']")
    if sign_in_tabs:
        sign_in_tabs[0].click()
    user_input = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Enter your registered username...']"))
    )
    pass_input = driver.find_element(By.CSS_SELECTOR, "input[placeholder='••••••••']")
    user_input.clear()
    user_input.send_keys(username)
    pass_input.clear()
    pass_input.send_keys(password)
    driver.find_element(By.XPATH, "//button[contains(., 'Login to Console')]").click()


def seed_demo_data_and_logout(driver):
    login_as(driver, "admin", "admin123")
    seed_btn = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Seed CSE/ECE/ME Demo Data')]"))
    )
    seed_btn.click()
    WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'Registered Accounts Directory (8 profiles)')]"))
    )
    driver.find_element(By.XPATH, "//button[contains(., 'Exit')]").click()
    WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.XPATH, "//h2[contains(., 'Account Sign In')]"))
    )


def set_react_input(driver, element, value):
    driver.execute_script(
        """
        const el = arguments[0];
        const val = String(arguments[1]);
        const proto = el.tagName === 'SELECT'
          ? window.HTMLSelectElement.prototype
          : window.HTMLInputElement.prototype;
        const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
        setter.call(el, val);
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        """,
        element,
        value,
    )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.failed):
        module_name = item.module.__name__.split(".")[-1] if item.module else "selenium"
        doc = (item.obj.__doc__ or "").strip().splitlines()[0] if getattr(item, "obj", None) and item.obj.__doc__ else ""
        expected = doc or f"UI assertion succeeds for {item.name}"
        if rep.passed:
            status = "PASS"
            actual = "Verified expected UI state and behavior"
        elif rep.skipped:
            status = "SKIP"
            actual = str(rep.longrepr[2]) if isinstance(rep.longrepr, tuple) and len(rep.longrepr) > 2 else "Skipped"
        else:
            status = "FAIL"
            actual = str(rep.longrepr).splitlines()[-1][:300] if rep.longrepr else "Assertion failed"
        _COLLECTED_RESULTS[item.nodeid] = {
            "nodeid": item.nodeid,
            "module": module_name,
            "name": item.name,
            "expected": expected,
            "actual": actual,
            "status": status,
            "duration": round(float(rep.duration), 4),
        }


def pytest_sessionfinish(session, exitstatus):
    if not _COLLECTED_RESULTS:
        return
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    worker_id = os.environ.get("PYTEST_XDIST_WORKER", "master")
    out_file = REPORTS_DIR / f"selenium_results_{worker_id}.json"
    items = []
    for idx, rec in enumerate(sorted(_COLLECTED_RESULTS.values(), key=lambda r: r["nodeid"]), start=1):
        items.append({"seq": idx, **rec})
    out_file.write_text(json.dumps(items, indent=2), encoding="utf-8")