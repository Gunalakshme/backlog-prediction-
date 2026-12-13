import pytest
from appium.webdriver.common.appiumby import AppiumBy

from conftest import (
    click_by_text,
    find_text_node,
    get_edit_texts,
    set_edit_text,
    wait_for_text,
)


@pytest.mark.parametrize("expected_text", [
    "Welcome Back",
    "Sign in to continue to Web To App",
    "Remember me",
    "Use demo login",
    "Sign In",
    "Demo Account",
    "Email: demo@example.com",
    "Password: password123",
    "Create Account",
])
def test_login_screen_elements_visible(login_screen, expected_text):
    """Login screen displays all expected labels, buttons, and demo info."""
    assert len(find_text_node(login_screen, expected_text)) >= 1


def test_login_screen_has_two_edit_fields(login_screen):
    """Login screen exposes email and password EditText inputs."""
    fields = get_edit_texts(login_screen)
    assert len(fields) == 2


def test_login_password_visibility_toggle(login_screen):
    """Tapping password visibility icon toggles Show password and Hide password."""
    assert len(find_text_node(login_screen, "Show password", exact=True)) >= 1
    click_by_text(login_screen, "Show password", exact=True)
    wait_for_text(login_screen, "Hide password", timeout=5, exact=True)
    click_by_text(login_screen, "Hide password", exact=True)
    wait_for_text(login_screen, "Show password", timeout=5, exact=True)


def test_login_remember_me_checkbox_toggles(login_screen):
    """Remember me checkbox defaults to true and toggles to false and back."""
    cbs = login_screen.find_elements(AppiumBy.CLASS_NAME, "android.widget.CheckBox")
    assert len(cbs) >= 1
    assert cbs[0].get_attribute("checked") == "true"
    cbs[0].click()
    assert login_screen.find_elements(AppiumBy.CLASS_NAME, "android.widget.CheckBox")[0].get_attribute("checked") == "false"
    login_screen.find_elements(AppiumBy.CLASS_NAME, "android.widget.CheckBox")[0].click()
    assert login_screen.find_elements(AppiumBy.CLASS_NAME, "android.widget.CheckBox")[0].get_attribute("checked") == "true"


def test_use_demo_login_populates_email_and_password(login_screen):
    """Tapping Use demo login populates demo email and password into inputs."""
    click_by_text(login_screen, "Use demo login", exact=True)
    fields = get_edit_texts(login_screen)
    assert "demo@example.com" in (fields[0].text or "")
    assert len(fields[1].text or "") > 0


def test_empty_login_submit_shows_both_validation_errors(login_screen):
    """Submitting empty login form displays email and password required errors."""
    click_by_text(login_screen, "Sign In", exact=True)
    wait_for_text(login_screen, "Please enter your email", timeout=5)
    assert len(find_text_node(login_screen, "Please enter your password")) >= 1


INVALID_EMAILS = [
    "plainaddress",
    "missingat.com",
    "@missinglocal.com",
    "user@",
    "user@domain",
    "user@domain.",
    "user@.com",
    "user name@domain.com",
    "user@do main.com",
    "user@@domain.com",
    "a@b@c.com",
    "user@localhost",
    "test@sub.",
    "test@.sub.com",
    "hello world",
    "12345",
    "foo@bar/baz.com",
    "no_tld@server",
    "missing_dot@domaincom",
    "@",
    "@.",
    ".@.",
    "bad_email_01",
    "bad_email_02@",
    "@bad_email_03.org",
    "space @mail.com",
    "mail@space .com",
    "double@@mail.org",
    "trailingdot@mail.",
    ".leading@mail.",
    "no-domain@",
    "only-text",
    "x@y",
    "student@dept",
    "faculty@.edu",
]


@pytest.mark.parametrize("bad_email", INVALID_EMAILS)
def test_login_invalid_email_validation(login_screen, bad_email):
    """Invalid email format triggers email validation error on Sign In."""
    set_edit_text(login_screen, 0, bad_email)
    set_edit_text(login_screen, 1, "password123")
    click_by_text(login_screen, "Sign In", exact=True)
    wait_for_text(login_screen, "Please enter a valid email address", timeout=6)


SHORT_PASSWORDS = [
    "a", "1", "ab", "12", "abc", "123", "abcd", "1234", "abcde", "12345",
    "pw", "xy", "xyz", "p1", "p12", "p123", "p1234", "00000", "zzzzz", "qwert",
]


@pytest.mark.parametrize("short_pwd", SHORT_PASSWORDS)
def test_login_short_password_validation(login_screen, short_pwd):
    """Passwords shorter than 6 chars trigger length validation error on Sign In."""
    set_edit_text(login_screen, 0, "demo@example.com")
    set_edit_text(login_screen, 1, short_pwd)
    click_by_text(login_screen, "Sign In", exact=True)
    wait_for_text(login_screen, "Password must be at least 6 characters", timeout=6)


WRONG_CREDENTIALS = [
    ("demo@example.com", f"wrongpass_{i:02d}") for i in range(1, 21)
] + [
    (f"unknown_{i:02d}@example.com", "password123") for i in range(1, 21)
]


@pytest.mark.parametrize("email,password", WRONG_CREDENTIALS)
def test_login_invalid_credentials_error_banner(login_screen, email, password):
    """Unknown email or wrong password shows Invalid email or password error banner."""
    set_edit_text(login_screen, 0, email)
    set_edit_text(login_screen, 1, password)
    click_by_text(login_screen, "Sign In", exact=True)
    wait_for_text(login_screen, "Invalid email or password.", timeout=8)
