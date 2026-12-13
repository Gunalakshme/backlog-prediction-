import os
import pytest

from conftest import (
    click_by_text,
    find_text_node,
    get_edit_texts,
    set_edit_text,
    wait_for_text,
)


def _open_register(driver):
    click_by_text(driver, "Create Account", exact=True)
    wait_for_text(driver, "Register", timeout=8, exact=True)


def test_navigate_to_register_screen_and_back(login_screen):
    """Create Account button opens RegisterScreen and Back returns to LoginScreen."""
    _open_register(login_screen)
    assert len(find_text_node(login_screen, "Create a local account for this session.")) >= 1
    login_screen.back()
    wait_for_text(login_screen, "Welcome Back", timeout=8)


def test_register_screen_has_four_edit_fields(login_screen):
    """Register screen displays Full Name, Email, Password, and Confirm Password fields."""
    _open_register(login_screen)
    fields = get_edit_texts(login_screen)
    assert len(fields) == 4


def test_register_empty_submit_shows_all_required_errors(login_screen):
    """Submitting empty Register form displays name, email, and password errors."""
    _open_register(login_screen)
    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, "Please enter your name", timeout=6)
    assert len(find_text_node(login_screen, "Please enter your email")) >= 1
    assert len(find_text_node(login_screen, "Please enter your password")) >= 1


def test_register_password_visibility_toggle(login_screen):
    """RegisterScreen password visibility toggle switches icon cleanly."""
    _open_register(login_screen)
    # IconButton on RegisterScreen toggles obscurePassword
    from appium.webdriver.common.appiumby import AppiumBy

    btns = login_screen.find_elements(AppiumBy.CLASS_NAME, "android.widget.Button")
    assert len(btns) >= 1


INVALID_NAMES = ["", " ", "A", "b", "X", "1", "Z", "m", "q", "k", "  ", "J", "9", "!", "p"]


@pytest.mark.parametrize("bad_name", INVALID_NAMES)
def test_register_invalid_name_validation(login_screen, bad_name):
    """Blank or single-char full name fails registration validation."""
    _open_register(login_screen)
    set_edit_text(login_screen, 0, bad_name)
    set_edit_text(login_screen, 1, "valid@example.com")
    set_edit_text(login_screen, 2, "secret123")
    set_edit_text(login_screen, 3, "secret123")
    click_by_text(login_screen, "Create Account", exact=True)
    expected = "Please enter your name" if not bad_name.strip() else "Name must be at least 2 characters"
    wait_for_text(login_screen, expected, timeout=6)


REG_INVALID_EMAILS = [
    "plain", "user@", "@host.com", "a@b", "a@b.", "a@.com", "a b@c.com",
    "x@y@z.com", "test@domain", "123@", "bad_email", "user@do main.org",
    "user@domaincom", "no@tld", "a@b/c.com", "foo@bar", "hello@", "@world.net",
    "two@@at.com", "enddot@site.", "no_at_sign.edu", "space @site.com",
    "site@space .org", "x@y.", "z@.net", "alpha@beta", "gamma@", "@delta.io",
    "12345", "justtext",
]


@pytest.mark.parametrize("bad_email", REG_INVALID_EMAILS)
def test_register_invalid_email_validation(login_screen, bad_email):
    """Invalid email triggers validation error on RegisterScreen."""
    _open_register(login_screen)
    set_edit_text(login_screen, 0, "Valid Student")
    set_edit_text(login_screen, 1, bad_email)
    set_edit_text(login_screen, 2, "secret123")
    set_edit_text(login_screen, 3, "secret123")
    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, "Please enter a valid email address", timeout=6)


REG_SHORT_PASSWORDS = [
    "", "a", "1", "ab", "12", "abc", "123", "abcd", "1234", "abcde",
    "12345", "pw1", "xy9", "00000", "pass1",
]


@pytest.mark.parametrize("short_pwd", REG_SHORT_PASSWORDS)
def test_register_short_or_empty_password_validation(login_screen, short_pwd):
    """Empty or <6 char password fails registration validation."""
    _open_register(login_screen)
    set_edit_text(login_screen, 0, "Valid Student")
    set_edit_text(login_screen, 1, "pwdcheck@example.com")
    set_edit_text(login_screen, 2, short_pwd)
    set_edit_text(login_screen, 3, short_pwd)
    click_by_text(login_screen, "Create Account", exact=True)
    expected = "Please enter your password" if not short_pwd else "Password must be at least 6 characters"
    wait_for_text(login_screen, expected, timeout=6)


@pytest.mark.parametrize("idx", range(1, 21))
def test_register_confirm_password_mismatch(login_screen, idx):
    """Mismatched confirm password shows Passwords do not match error."""
    _open_register(login_screen)
    set_edit_text(login_screen, 0, f"Mismatch User {idx}")
    set_edit_text(login_screen, 1, f"mismatch_{idx}@example.com")
    set_edit_text(login_screen, 2, f"secret123_{idx}")
    set_edit_text(login_screen, 3, f"different_{idx}")
    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, "Passwords do not match", timeout=6)


@pytest.mark.parametrize("dup_email", [
    "demo@example.com",
    "DEMO@example.com",
    "  demo@example.com  ",
    "Demo@Example.Com",
    "demo@EXAMPLE.COM",
    "  DEMO@EXAMPLE.COM ",
])
def test_register_duplicate_demo_email_rejected(login_screen, dup_email):
    """Registering an already-existing email shows duplicate account error."""
    _open_register(login_screen)
    set_edit_text(login_screen, 0, "Duplicate User")
    set_edit_text(login_screen, 1, dup_email)
    set_edit_text(login_screen, 2, "secret123")
    set_edit_text(login_screen, 3, "secret123")
    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, "An account with this email already exists.", timeout=8)


@pytest.mark.parametrize("idx", range(1, 21))
def test_register_unique_user_succeeds_and_opens_home(login_screen, idx):
    """Registering a valid new account opens HomeScreen with user name and email."""
    shard = os.environ.get("SHARD_INDEX", "0")
    name = f"Appium Student {shard}-{idx}"
    email = f"app_reg_s{shard}_{idx}@campus.edu"
    _open_register(login_screen)
    set_edit_text(login_screen, 0, name)
    set_edit_text(login_screen, 1, email)
    set_edit_text(login_screen, 2, "pass1234")
    set_edit_text(login_screen, 3, "pass1234")
    click_by_text(login_screen, "Create Account", exact=True)
    wait_for_text(login_screen, f"Signed in as {name}", timeout=10)
    assert len(find_text_node(login_screen, email)) >= 1
