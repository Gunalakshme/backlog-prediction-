import json
import os
import time
from pathlib import Path

import pytest
from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "reports"
APPIUM_SERVER = os.environ.get("APPIUM_SERVER_URL", "http://127.0.0.1:4723")
APK_PATH = os.environ.get(
    "APK_PATH",
    str(REPO_ROOT / "web_to_app" / "build" / "app" / "outputs" / "flutter-apk" / "app-debug.apk"),
)
APP_PACKAGE = "com.example.web_to_app"
APP_ACTIVITY = ".MainActivity"

_COLLECTED_RESULTS = {}


def pytest_collection_modifyitems(config, items):
    shard_count = int(os.environ.get("SHARD_COUNT", "1"))
    shard_index = int(os.environ.get("SHARD_INDEX", "0"))
    if shard_count > 1:
        selected = [item for idx, item in enumerate(items) if idx % shard_count == shard_index]
        items[:] = selected


def _build_driver():
    options = UiAutomator2Options()
    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"
    options.device_name = os.environ.get("ANDROID_DEVICE_NAME", "Android Emulator")
    options.app_package = APP_PACKAGE
    options.app_activity = APP_ACTIVITY
    options.no_reset = False
    options.new_command_timeout = 180
    options.auto_grant_permissions = True
    if Path(APK_PATH).exists():
        options.app = APK_PATH
    return webdriver.Remote(APPIUM_SERVER, options=options)


@pytest.fixture(scope="session")
def appium_driver():
    driver = _build_driver()
    driver.implicitly_wait(2)
    wait_for_text(driver, "Welcome Back", timeout=30)
    yield driver
    try:
        driver.quit()
    except Exception:
        pass


def hide_keyboard_safe(driver):
    try:
        driver.hide_keyboard()
    except Exception:
        pass


def find_text_node(driver, text_fragment, exact=False):
    if exact:
        xp = f"//*[@content-desc='{text_fragment}' or @text='{text_fragment}']"
    else:
        xp = f"//*[contains(@content-desc, '{text_fragment}') or contains(@text, '{text_fragment}')]"
    return driver.find_elements(AppiumBy.XPATH, xp)


def wait_for_text(driver, text_fragment, timeout=12, exact=False):
    def _cond(d):
        els = find_text_node(d, text_fragment, exact=exact)
        return els[0] if els else False

    return WebDriverWait(driver, timeout).until(_cond)


def scroll_down_once(driver):
    size = driver.get_window_size()
    x = int(size["width"] * 0.5)
    y_start = int(size["height"] * 0.78)
    y_end = int(size["height"] * 0.25)
    driver.swipe(x, y_start, x, y_end, 400)


def click_by_text(driver, text_fragment, exact=True, timeout=10):
    hide_keyboard_safe(driver)
    deadline = time.time() + timeout
    while time.time() < deadline:
        els = find_text_node(driver, text_fragment, exact=exact)
        visible = [e for e in els if e.is_displayed()]
        clickable = [
            e for e in visible
            if e.get_attribute("clickable") == "true"
            or "Button" in (e.get_attribute("className") or "")
        ]
        target_list = clickable if clickable else visible
        if target_list:
            target_list[-1].click()
            return target_list[-1]
        scroll_down_once(driver)
        time.sleep(0.2)
    raise AssertionError(f"Could not find clickable element with text: {text_fragment}")


def get_edit_texts(driver):
    return driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")


def set_edit_text(driver, index, value):
    fields = get_edit_texts(driver)
    if index >= len(fields):
        scroll_down_once(driver)
        fields = get_edit_texts(driver)
    assert index < len(fields), f"Expected at least {index + 1} EditText fields, found {len(fields)}"
    el = fields[index]
    el.click()
    try:
        el.clear()
    except Exception:
        pass
    if value:
        el.send_keys(value)
    hide_keyboard_safe(driver)


def ensure_login_screen(driver):
    try:
        driver.orientation = "PORTRAIT"
    except Exception:
        pass
    hide_keyboard_safe(driver)
    if find_text_node(driver, "Welcome Back"):
        # Clear fields by tapping Sign Out/back? Better: clear EditTexts so state is clean
        for el in get_edit_texts(driver):
            try:
                el.click()
                el.clear()
            except Exception:
                pass
        hide_keyboard_safe(driver)
        # Ensure Remember me checkbox is checked by default
        cbs = driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.CheckBox")
        if cbs and cbs[0].get_attribute("checked") == "false":
            cbs[0].click()
        return

    # If on HomeScreen, click Sign Out
    if find_text_node(driver, "Signed in as"):
        sign_out = find_text_node(driver, "Sign Out")
        if sign_out:
            sign_out[0].click()
            wait_for_text(driver, "Welcome Back", timeout=10)
            return

    # If on RegisterScreen, navigate back
    if find_text_node(driver, "Register", exact=True):
        back_btns = find_text_node(driver, "Back", exact=True)
        if back_btns:
            back_btns[0].click()
        else:
            driver.back()
        if find_text_node(driver, "Welcome Back"):
            return

    # Fallback: restart app cleanly
    driver.terminate_app(APP_PACKAGE)
    driver.activate_app(APP_PACKAGE)
    wait_for_text(driver, "Welcome Back", timeout=15)


@pytest.fixture
def login_screen(appium_driver):
    ensure_login_screen(appium_driver)
    return appium_driver


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.failed):
        module_name = item.module.__name__.split(".")[-1] if item.module else "appium"
        doc = (item.obj.__doc__ or "").strip().splitlines()[0] if getattr(item, "obj", None) and item.obj.__doc__ else ""
        expected = doc or f"Mobile UI assertion succeeds for {item.name}"
        if rep.passed:
            status = "PASS"
            actual = "Verified expected Android app behavior"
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
    shard_id = os.environ.get("SHARD_INDEX", "0")
    out_file = REPORTS_DIR / f"appium_results_shard_{shard_id}.json"
    items = []
    for idx, rec in enumerate(sorted(_COLLECTED_RESULTS.values(), key=lambda r: r["nodeid"]), start=1):
        items.append({"seq": idx, **rec})
    out_file.write_text(json.dumps(items, indent=2), encoding="utf-8")
