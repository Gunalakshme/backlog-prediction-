import json
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from conftest import login_as, seed_demo_data_and_logout


DEMO_USERS = [
    ("sarah_cse", "password123", "Dr. Sarah Jenkins", "CSE", "staff"),
    ("alan_ece", "password123", "Prof. Alan Turing", "ECE", "staff"),
    ("nikola_me", "password123", "Dr. Nikola Tesla", "ME", "staff"),
    ("alice_cse", "password123", "Alice Smith", "CSE", "student"),
    ("bob_cse", "password123", "Bob Johnson", "CSE", "student"),
    ("charlie_ece", "password123", "Charlie Brown", "ECE", "student"),
    ("david_me", "password123", "David Miller", "ME", "student"),
    ("gunalakshme", "guna@2323", "Gunalakshme P", "CSE", "student"),
]

DEPARTMENTS = ["CSE", "ECE", "ME", "IT", "EEE", "Civil"]


@pytest.fixture
def seeded_app(fresh_app):
    seed_demo_data_and_logout(fresh_app)
    return fresh_app


def _open_register_tab(driver):
    driver.find_element(By.XPATH, "//button[normalize-space()='Create Account']").click()
    WebDriverWait(driver, 5).until(
        EC.presence_of_element_located((By.XPATH, "//h2[contains(., 'Register New Account')]"))
    )


def _fill_register_form(driver, username="", password="", name="", role="student", dept="CSE", extra="CSE-2026-88"):
    _open_register_tab(driver)
    u_el = driver.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. jane_doe']")
    p_el = driver.find_element(By.CSS_SELECTOR, "input[placeholder='Min 4 chars']")
    n_el = driver.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. Jane Doe']")
    u_el.clear()
    u_el.send_keys(username)
    p_el.clear()
    p_el.send_keys(password)
    n_el.clear()
    n_el.send_keys(name)

    selects = driver.find_elements(By.TAG_NAME, "select")
    Select(selects[0]).select_by_value(role)
    Select(selects[1]).select_by_value(dept)

    if role == "student":
        ext_el = driver.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. CSE-2026-44']")
    else:
        ext_el = driver.find_element(By.CSS_SELECTOR, "input[placeholder='e.g. Senior Professor']")
    ext_el.clear()
    ext_el.send_keys(extra)
    driver.find_element(By.XPATH, "//button[contains(., 'Create Account & Login')]").click()


# -------------------- Portal UI & Initial State --------------------

def test_portal_page_title(fresh_app):
    """Document title matches Arrear Predictor web application."""
    assert "arrear-predictor" in fresh_app.title.lower()


def test_portal_main_heading(fresh_app):
    """Main heading renders Arrear Predictor & Study Planner."""
    h1 = fresh_app.find_element(By.TAG_NAME, "h1")
    assert "Arrear Predictor & Study Planner" in h1.text


def test_portal_subtitle_visible(fresh_app):
    """Subtitle describes departmental backlog risk and study tracker."""
    assert "Role-based Departmental Backlog Risk & Study Tracker" in fresh_app.find_element(By.TAG_NAME, "body").text


def test_portal_signin_tab_active_by_default(fresh_app):
    """Account Sign In heading is visible by default."""
    assert fresh_app.find_element(By.XPATH, "//h2[contains(., 'Account Sign In')]").is_displayed()


def test_portal_username_input_type_text(fresh_app):
    """Login username field has type text."""
    el = fresh_app.find_element(By.CSS_SELECTOR, "input[placeholder='Enter your registered username...']")
    assert el.get_attribute("type") == "text"


def test_portal_password_input_masked(fresh_app):
    """Login password field has type password."""
    el = fresh_app.find_element(By.CSS_SELECTOR, "input[placeholder='••••••••']")
    assert el.get_attribute("type") == "password"


def test_portal_login_footer_hint(fresh_app):
    """Login tab displays registered credentials footer note."""
    assert "Enter your registered credentials to sign in." in fresh_app.page_source


def test_portal_switch_to_register_and_back(fresh_app):
    """Switching between Create Account and Sign In tabs updates form and footer."""
    _open_register_tab(fresh_app)
    assert "local browser storage" in fresh_app.page_source
    fresh_app.find_element(By.XPATH, "//button[normalize-space()='Sign In']").click()
    assert fresh_app.find_element(By.XPATH, "//h2[contains(., 'Account Sign In')]").is_displayed()


def test_register_role_dropdown_options(fresh_app):
    """Registration role dropdown contains student and staff options."""
    _open_register_tab(fresh_app)
    opts = [o.get_attribute("value") for o in Select(fresh_app.find_elements(By.TAG_NAME, "select")[0]).options]
    assert opts == ["student", "staff"]


@pytest.mark.parametrize("dept", DEPARTMENTS)
def test_register_department_option_present(fresh_app, dept):
    """Department dropdown includes all configured academic departments."""
    _open_register_tab(fresh_app)
    opts = [o.get_attribute("value") for o in Select(fresh_app.find_elements(By.TAG_NAME, "select")[1]).options]
    assert dept in opts


def test_register_role_toggle_switches_roll_to_designation(fresh_app):
    """Changing role from student to staff switches Roll Number field to Designation."""
    _open_register_tab(fresh_app)
    assert len(fresh_app.find_elements(By.CSS_SELECTOR, "input[placeholder='e.g. CSE-2026-44']")) == 1
    Select(fresh_app.find_elements(By.TAG_NAME, "select")[0]).select_by_value("staff")
    assert len(fresh_app.find_elements(By.CSS_SELECTOR, "input[placeholder='e.g. Senior Professor']")) == 1


# -------------------- Admin Auth & Negative Login --------------------

@pytest.mark.parametrize("admin_user", ["admin", "ADMIN", "  admin  "])
def test_admin_login_variants(fresh_app, admin_user):
    """Admin login accepts case-insensitive and whitespace-trimmed username."""
    login_as(fresh_app, admin_user, "admin123")
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, "//h2[contains(., 'System Administrator Console')]"))
    )
    assert "Signed in: System Administrator" in fresh_app.find_element(By.TAG_NAME, "body").text


@pytest.mark.parametrize("bad_pwd", ["", "wrong", "admin", "Admin123", "admin1234"])
def test_admin_wrong_password_rejected(fresh_app, bad_pwd):
    """Incorrect admin password displays error and blocks access."""
    login_as(fresh_app, "admin", bad_pwd)
    assert "Incorrect admin password." in fresh_app.page_source


@pytest.mark.parametrize("unknown_user", ["nobody", "alice_cse", "sarah_cse", "test_user", "root"])
def test_unseeded_unknown_username_rejected(fresh_app, unknown_user):
    """Unregistered username shows not found message before seeding."""
    login_as(fresh_app, unknown_user, "password123")
    assert "Username not found. Register a new account to sign in." in fresh_app.page_source


def test_empty_login_shows_not_found(fresh_app):
    """Submitting blank login shows username not found error."""
    login_as(fresh_app, "", "")
    assert "Username not found." in fresh_app.page_source


# -------------------- Seeded Demo Accounts Auth --------------------

@pytest.mark.parametrize("username,password,full_name,dept,role", DEMO_USERS)
def test_seeded_user_login_success(seeded_app, username, password, full_name, dept, role):
    """Every seeded user signs in and sees personalized header and department."""
    login_as(seeded_app, username, password)
    WebDriverWait(seeded_app, 5).until(
        EC.presence_of_element_located((By.XPATH, f"//*[contains(., '{full_name}')]"))
    )
    assert f"({dept})" in seeded_app.page_source
    if role == "staff":
        assert f"Student Tracking Roster ({dept} Department)" in seeded_app.page_source
    else:
        assert "Backlog Risk Predictor" in seeded_app.page_source


@pytest.mark.parametrize("username,password,full_name,dept,role", DEMO_USERS)
def test_seeded_user_case_and_whitespace_login(seeded_app, username, password, full_name, dept, role):
    """Seeded login normalizes uppercase and surrounding spaces."""
    login_as(seeded_app, f"  {username.upper()} ", password)
    WebDriverWait(seeded_app, 5).until(
        EC.presence_of_element_located((By.XPATH, f"//*[contains(., '{full_name}')]"))
    )
    assert "Signed in:" in seeded_app.page_source


@pytest.mark.parametrize("username,password,full_name,dept,role", DEMO_USERS)
@pytest.mark.parametrize("bad_pwd", ["wrongpass", ""])
def test_seeded_user_wrong_password_rejected(seeded_app, username, password, full_name, dept, role, bad_pwd):
    """Wrong password for seeded user shows Incorrect password error."""
    login_as(seeded_app, username, bad_pwd)
    assert "Incorrect password." in seeded_app.page_source


@pytest.mark.parametrize("username,password,full_name,dept,role", DEMO_USERS)
def test_seeded_user_logout_returns_to_portal(seeded_app, username, password, full_name, dept, role):
    """Clicking Exit logs user out and clears ap_currentUser."""
    login_as(seeded_app, username, password)
    WebDriverWait(seeded_app, 5).until(
        EC.element_to_be_clickable((By.XPATH, "//button[contains(., 'Exit')]"))
    ).click()
    WebDriverWait(seeded_app, 5).until(
        EC.presence_of_element_located((By.XPATH, "//h2[contains(., 'Account Sign In')]"))
    )
    assert json.loads(seeded_app.execute_script("return localStorage.getItem('ap_currentUser');")) is None


# -------------------- Registration Validation --------------------

@pytest.mark.parametrize("bad_user", ["", "   "])
def test_register_empty_username_error(fresh_app, bad_user):
    """Blank username in registration triggers required error."""
    _fill_register_form(fresh_app, username=bad_user, password="pass123", name="Test User")
    assert "Username is required." in fresh_app.page_source


def test_register_empty_password_error(fresh_app):
    """Blank password triggers password required error."""
    _fill_register_form(fresh_app, username="user1", password="", name="Test User")
    assert "Password is required." in fresh_app.page_source


@pytest.mark.parametrize("short_pwd", ["a", "ab", "123"])
def test_register_short_password_error(fresh_app, short_pwd):
    """Passwords shorter than 4 chars fail validation."""
    _fill_register_form(fresh_app, username="user1", password=short_pwd, name="Test User")
    assert "Password must be at least 4 characters long." in fresh_app.page_source


@pytest.mark.parametrize("bad_name", ["", "   "])
def test_register_empty_name_error(fresh_app, bad_name):
    """Blank full name triggers required error."""
    _fill_register_form(fresh_app, username="user1", password="pass123", name=bad_name)
    assert "Full Name is required." in fresh_app.page_source


@pytest.mark.parametrize("bad_roll", ["", "   "])
def test_register_student_missing_roll_error(fresh_app, bad_roll):
    """Student registration without roll number fails."""
    _fill_register_form(fresh_app, username="stud1", password="pass123", name="Stud One", role="student", extra=bad_roll)
    assert "Roll Number is required for students." in fresh_app.page_source


@pytest.mark.parametrize("bad_desig", ["", "   "])
def test_register_staff_missing_designation_error(fresh_app, bad_desig):
    """Staff registration without designation fails."""
    _fill_register_form(fresh_app, username="staff1", password="pass123", name="Prof One", role="staff", extra=bad_desig)
    assert "Designation is required for staff." in fresh_app.page_source


@pytest.mark.parametrize("existing_user", [u[0] for u in DEMO_USERS])
def test_register_duplicate_seeded_username_rejected(seeded_app, existing_user):
    """Registering an already-taken username displays duplicate error."""
    _fill_register_form(seeded_app, username=existing_user, password="pass123", name="Dup User")
    assert "Username is already taken." in seeded_app.page_source


# -------------------- Registration Success & Persistence --------------------

@pytest.mark.parametrize("dept", DEPARTMENTS)
def test_register_student_all_departments(fresh_app, dept):
    """Student registration succeeds across every department and auto-logs in."""
    uname = f"stud_{dept.lower()}"
    _fill_register_form(
        fresh_app, username=uname, password="abcd", name=f"Student {dept}", role="student", dept=dept, extra=f"{dept}-01"
    )
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, f"//*[contains(., 'Student {dept}')]"))
    )
    assert f"({dept})" in fresh_app.page_source
    assert "Backlog Risk Predictor" in fresh_app.page_source


@pytest.mark.parametrize("dept", DEPARTMENTS)
def test_register_staff_all_departments(fresh_app, dept):
    """Staff registration succeeds across every department and opens staff portal."""
    uname = f"prof_{dept.lower()}"
    _fill_register_form(
        fresh_app, username=uname, password="abcd", name=f"Prof {dept}", role="staff", dept=dept, extra="Professor"
    )
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, f"//*[contains(., 'Prof {dept}')]"))
    )
    assert f"Student Tracking Roster ({dept} Department)" in fresh_app.page_source


@pytest.mark.parametrize("dept", DEPARTMENTS)
def test_registered_student_persists_after_reload_and_relogin(fresh_app, dept):
    """Registered student session persists across refresh and works after logout."""
    uname = f"persist_{dept.lower()}"
    _fill_register_form(
        fresh_app, username=uname, password="pass123", name=f"Persist {dept}", role="student", dept=dept, extra=f"{dept}-99"
    )
    WebDriverWait(fresh_app, 5).until(EC.presence_of_element_located((By.XPATH, "//button[contains(., 'Exit')]")))
    fresh_app.refresh()
    WebDriverWait(fresh_app, 5).until(EC.presence_of_element_located((By.XPATH, f"//*[contains(., 'Persist {dept}')]")))
    fresh_app.find_element(By.XPATH, "//button[contains(., 'Exit')]").click()
    login_as(fresh_app, uname, "pass123")
    WebDriverWait(fresh_app, 5).until(EC.presence_of_element_located((By.XPATH, f"//*[contains(., 'Persist {dept}')]")))


# -------------------- Admin Console Management & Recovery --------------------

def test_admin_empty_state_before_seed(fresh_app):
    """Before seeding, admin sees empty subject templates and 0 profiles."""
    login_as(fresh_app, "admin", "admin123")
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'Registered Accounts Directory (0 profiles)')]"))
    )
    assert "No course templates logged." in fresh_app.page_source


def test_admin_seed_populates_7_subjects(fresh_app):
    """Seeding creates 7 default subjects across CSE, ECE, and ME."""
    login_as(fresh_app, "admin", "admin123")
    fresh_app.find_element(By.XPATH, "//button[contains(., 'Seed CSE/ECE/ME Demo Data')]").click()
    subjects = json.loads(fresh_app.execute_script("return localStorage.getItem('ap_subjects');"))
    assert len(subjects) == 7


@pytest.mark.parametrize("subject_name", [
    "Data Structures", "Discrete Maths", "DBMS",
    "Signals & Systems", "Analog Circuits", "Thermodynamics", "Fluid Mechanics"
])
def test_admin_seed_displays_subject_template(fresh_app, subject_name):
    """Admin Global Subject Templates Directory lists each seeded course."""
    login_as(fresh_app, "admin", "admin123")
    fresh_app.find_element(By.XPATH, "//button[contains(., 'Seed CSE/ECE/ME Demo Data')]").click()
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, f"//*[contains(., '{subject_name}')]"))
    )


@pytest.mark.parametrize("idx", range(8))
def test_admin_delete_user_removes_account(fresh_app, idx):
    """Admin delete button removes specific account from directory and localStorage."""
    login_as(fresh_app, "admin", "admin123")
    fresh_app.find_element(By.XPATH, "//button[contains(., 'Seed CSE/ECE/ME Demo Data')]").click()
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'Registered Accounts Directory (8 profiles)')]"))
    )
    delete_buttons = fresh_app.find_elements(By.CSS_SELECTOR, "button[title='Delete Account']")
    assert len(delete_buttons) == 8
    delete_buttons[idx].click()
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'Registered Accounts Directory (7 profiles)')]"))
    )


def test_admin_wipe_database_logs_out_and_clears_storage(fresh_app):
    """Wiping database returns to login screen and empties ap_* storage keys."""
    login_as(fresh_app, "admin", "admin123")
    fresh_app.find_element(By.XPATH, "//button[contains(., 'Seed CSE/ECE/ME Demo Data')]").click()
    fresh_app.find_element(By.XPATH, "//button[contains(., 'Wipe Entire Database Clean')]").click()
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, "//h2[contains(., 'Account Sign In')]"))
    )
    users_val = fresh_app.execute_script("return localStorage.getItem('ap_users');")
    subj_val = fresh_app.execute_script("return localStorage.getItem('ap_subjects');")
    assert users_val is None or json.loads(users_val) == {}
    assert subj_val is None or json.loads(subj_val) == []


@pytest.mark.parametrize("corrupt_key", ["ap_currentUser", "ap_users", "ap_subjects", "ap_studentDb", "ap_reg"])
def test_corrupt_localstorage_recovers_gracefully(fresh_app, corrupt_key):
    """Invalid JSON in localStorage does not crash the React application."""
    fresh_app.execute_script(f"localStorage.setItem('{corrupt_key}', '{{invalid_json');")
    fresh_app.refresh()
    WebDriverWait(fresh_app, 5).until(
        EC.presence_of_element_located((By.XPATH, "//h1[contains(., 'Arrear Predictor')]"))
    )
    assert len(fresh_app.find_elements(By.TAG_NAME, "h1")) >= 1
