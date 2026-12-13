import os
import pytest
from appium.webdriver.common.appiumby import AppiumBy

from conftest import (
    APP_PACKAGE,
    click_by_text,
    find_text_node,
    set_edit_text,
    wait_for_text,
)


def _demo_login(driver, remember=True):
    cbs = driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.CheckBox")
    if cbs:
        is_checked = cbs[0].get_attribute("checked") == "true"
        if is_checked != remember:
            cbs[0].click()
    click_by_text(driver, "Use demo login", exact=True)
    click_by_text(driver, "Sign In", exact=True)
    wait_for_text(driver, "Signed in as Demo User", timeout=10)


@pytest.mark.parametrize("attempt", range(1, 4))
def test_demo_login_remember_me_checked_shows_remembered_chip(login_screen, attempt):
    """Logging in with Remember me checked displays Session: Remembered on HomeScreen."""
    _demo_login(login_screen, remember=True)
    wait_for_text(login_screen, "Session: Remembered", timeout=6)
    assert len(find_text_node(login_screen, "demo@example.com")) >= 1


@pytest.mark.parametrize("attempt", range(1, 4))
def test_demo_login_remember_me_unchecked_shows_temporary_chip(login_screen, attempt):
    """Logging in with Remember me unchecked displays Session: Temporary on HomeScreen."""
    _demo_login(login_screen, remember=False)
    wait_for_text(login_screen, "Session: Temporary", timeout=6)


@pytest.mark.parametrize("email_variant", [
    "demo@example.com",
    "DEMO@EXAMPLE.COM",
    "  demo@example.com  ",
    "Demo@Example.Com",
    "  DEMO@example.COM ",
    "dEmO@eXaMpLe.CoM",
])
def test_login_case_insensitive_email_variants(login_screen, email_variant):
    """Login normalizes case and surrounding whitespace on email."""
    set_edit_text(login_screen, 0, email_variant)
    set_edit_text(login_screen, 1, "password123")
    click_by_text(login_screen, "Sign In", exact=True)
    wait_for_text(login_screen, "Signed in as Demo User", timeout=10)


@pytest.mark.parametrize("cycle", range(1, 11))
def test_home_screen_logout_returns_to_login(login_screen, cycle):
    """Sign Out from HomeScreen returns cleanly to LoginScreen across repeated cycles."""
    _demo_login(login_screen, remember=(cycle % 2 == 0))
    wait_for_text(login_screen, "Web To App", timeout=6)
    click_by_text(login_screen, "Sign Out", exact=True)
    wait_for_text(login_screen, "Welcome Back", timeout=10)


@pytest.mark.parametrize("idx", range(1, 21))
def test_register_logout_and_relogin_roundtrip(login_screen, idx):
    """Newly registered user can log out and log back in within the same session."""
    shard = os.environ.get("SHARD_INDEX", "0")
    name = f"Roundtrip {shard}-{idx}"
    email = f"rt_s{shard}_{idx}@edu.org"
    pwd = f"secret{idx:02d}"

    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, "Register", timeout=8, exact=True)
    set_edit_text(login_screen, 0, name)
    set_edit_text(login_screen, 1, email)
    set_edit_text(login_screen, 2, pwd)
    set_edit_text(login_screen, 3, pwd)
    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, f"Signed in as {name}", timeout=10)

    click_by_text(login_screen, "Sign Out", exact=True)
    wait_for_text(login_screen, "Welcome Back", timeout=10)

    set_edit_text(login_screen, 0, email)
    set_edit_text(login_screen, 1, pwd)
    click_by_text(login_screen, "Sign In", exact=True)
    wait_for_text(login_screen, f"Signed in as {name}", timeout=10)


@pytest.mark.parametrize("idx", range(1, 16))
def test_long_profile_names_render_cleanly_on_home(login_screen, idx):
    """Long student names and emails render without crashing on HomeScreen."""
    shard = os.environ.get("SHARD_INDEX", "0")
    name = f"Dr. Arrear Predictor Scholar Number {shard}_{idx}"
    email = f"long_scholar_profile_{shard}_{idx}@university.edu"

    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, "Register", timeout=8, exact=True)
    set_edit_text(login_screen, 0, name)
    set_edit_text(login_screen, 1, email)
    set_edit_text(login_screen, 2, "pass1234")
    set_edit_text(login_screen, 3, "pass1234")
    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, "Signed in as", timeout=10)
    assert len(find_text_node(login_screen, email)) >= 1


@pytest.mark.parametrize("screen_type", ["login", "register", "home"])
@pytest.mark.parametrize("orientation", ["LANDSCAPE", "PORTRAIT"])
def test_screen_orientation_preserves_ui(login_screen, screen_type, orientation):
    """Rotating device between Portrait and Landscape keeps screens interactive."""
    if screen_type == "register":
        click_by_text(login_screen, "Create Account", exact=True)
        wait_for_text(login_screen, "Register", timeout=8, exact=True)
    elif screen_type == "home":
        _demo_login(login_screen, remember=True)

    try:
        login_screen.orientation = orientation
        if screen_type == "login":
            wait_for_text(login_screen, "Welcome Back", timeout=6)
        elif screen_type == "register":
            wait_for_text(login_screen, "Register", timeout=6, exact=True)
        else:
            wait_for_text(login_screen, "Signed in as Demo User", timeout=6)
    finally:
        login_screen.orientation = "PORTRAIT"


@pytest.mark.parametrize("screen_type", ["login", "home"])
@pytest.mark.parametrize("bg_seconds", [1, 2, 3])
def test_background_and_foreground_resume(login_screen, screen_type, bg_seconds):
    """Sending app to background and resuming preserves active screen state."""
    if screen_type == "home":
        _demo_login(login_screen, remember=True)
    login_screen.background_app(bg_seconds)
    if screen_type == "login":
        wait_for_text(login_screen, "Welcome Back", timeout=8)
    else:
        wait_for_text(login_screen, "Signed in as Demo User", timeout=8)


@pytest.mark.parametrize("cycle", range(1, 7))
def test_app_terminate_and_relaunch_starts_at_login(login_screen, cycle):
    """Terminating and reactivating the app starts cleanly on LoginScreen."""
    login_screen.terminate_app(APP_PACKAGE)
    login_screen.activate_app(APP_PACKAGE)
    wait_for_text(login_screen, "Welcome Back", timeout=15)


@pytest.mark.parametrize("label", [
    "Welcome Back",
    "Sign in to continue to Web To App",
    "Remember me",
    "Use demo login",
    "Sign In",
    "Demo Account",
    "Create Account",
])
def test_login_elements_have_valid_positive_bounds(login_screen, label):
    """Every interactive LoginScreen element renders with positive screen bounds."""
    els = find_text_node(login_screen, label)
    assert len(els) >= 1
    rect = els[0].rect
    assert rect["width"] > 0 and rect["height"] > 0


@pytest.mark.parametrize("label", [
    "Web To App",
    "Signed in as Demo User",
    "demo@example.com",
    "Session: Remembered",
    "Sign Out",
])
def test_home_elements_have_valid_positive_bounds(login_screen, label):
    """Every HomeScreen element renders with positive screen bounds."""
    _demo_login(login_screen, remember=True)
    els = find_text_node(login_screen, label)
    assert len(els) >= 1
    rect = els[0].rect
    assert rect["width"] > 0 and rect["height"] > 0
