import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from conftest import login_as, seed_demo_data_and_logout, set_react_input


@pytest.fixture(scope="module")
def student_driver(browser, base_url):
    """Module-level seeded driver logged in as alice_cse for fast predictor/planner checks."""
    browser.set_window_size(1440, 900)
    browser.get(base_url)
    browser.execute_script("window.localStorage.clear();")
    browser.get(base_url)
    WebDriverWait(browser, 10).until(
        EC.presence_of_element_located((By.XPATH, "//h1[contains(., 'Arrear Predictor')]"))
    )
    seed_demo_data_and_logout(browser)
    login_as(browser, "alice_cse", "password123")
    WebDriverWait(browser, 10).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'OVERALL RISK')]"))
    )
    return browser


@pytest.fixture
def alice_predictor(fresh_app):
    seed_demo_data_and_logout(fresh_app)
    login_as(fresh_app, "alice_cse", "password123")
    WebDriverWait(fresh_app, 10).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'OVERALL RISK')]"))
    )
    return fresh_app


def _subject_card(driver, name):
    return driver.find_element(
        By.XPATH, f"//div[contains(@class,'rounded-xl') and .//span[normalize-space()='{name}']]"
    )


def _planner_card(driver, name):
    return driver.find_element(
        By.XPATH, f"//div[contains(@class,'rounded-xl') and .//h3[normalize-space()='{name}']]"
    )


def _open_planner(driver):
    driver.find_element(By.XPATH, "//button[contains(., 'Exam Study Planner')]").click()
    WebDriverWait(driver, 5).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'Task Progress')]"))
    )


def _open_predictor(driver):
    driver.find_element(By.XPATH, "//button[contains(., 'Backlog Risk Predictor')]").click()
    WebDriverWait(driver, 5).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'OVERALL RISK')]"))
    )


# -------------------- Seeded Student Views --------------------

@pytest.mark.parametrize("username,password,expected_subjects", [
    ("alice_cse", "password123", ["Data Structures", "Discrete Maths", "DBMS"]),
    ("bob_cse", "password123", ["Data Structures", "Discrete Maths", "DBMS"]),
    ("charlie_ece", "password123", ["Signals & Systems", "Analog Circuits"]),
    ("david_me", "password123", ["Thermodynamics", "Fluid Mechanics"]),
    ("gunalakshme", "guna@2323", ["Data Structures", "Discrete Maths", "DBMS"]),
])
def test_student_sees_department_subjects(fresh_app, username, password, expected_subjects):
    """Student sees only subjects belonging to their department."""
    seed_demo_data_and_logout(fresh_app)
    login_as(fresh_app, username, password)
    WebDriverWait(fresh_app, 10).until(
        EC.presence_of_element_located((By.XPATH, "//*[contains(., 'OVERALL RISK')]"))
    )
    body_text = fresh_app.find_element(By.TAG_NAME, "body").text
    for subj in expected_subjects:
        assert subj in body_text


def test_overall_risk_card_and_recharts_render(alice_predictor):
    """Overall Risk card and Recharts SVG bar chart render on Predictor tab."""
    assert "OVERALL RISK" in alice_predictor.page_source
    assert "RISK BY SUBJECT" in alice_predictor.page_source
    svgs = alice_predictor.find_elements(By.CSS_SELECTOR, "svg.recharts-surface")
    assert len(svgs) >= 1


def test_disclaimer_banner_visible(alice_predictor):
    """Guidance disclaimer banner renders at bottom of student view."""
    assert "guidance tool, not a verdict" in alice_predictor.page_source


# -------------------- Profile Input Clamping & Updates --------------------

@pytest.mark.parametrize("raw_cgpa,expected_cgpa", [
    ("0", "0"),
    ("5.5", "5.5"),
    ("8.2", "8.2"),
    ("10", "10"),
    ("12.5", "10"),
    ("-3", "0"),
])
def test_prev_cgpa_input_clamping(alice_predictor, raw_cgpa, expected_cgpa):
    """Previous CGPA input clamps between 0 and 10."""
    cgpa_el = alice_predictor.find_element(By.XPATH, "//label[contains(., 'Previous CGPA')]//input")
    set_react_input(alice_predictor, cgpa_el, raw_cgpa)
    assert cgpa_el.get_attribute("value") == expected_cgpa


@pytest.mark.parametrize("raw_arrears,expected_arrears", [
    ("0", "0"),
    ("1", "1"),
    ("5", "5"),
    ("30", "30"),
    ("45", "30"),
    ("-2", "0"),
])
def test_existing_arrears_input_clamping(alice_predictor, raw_arrears, expected_arrears):
    """Existing arrears input clamps between 0 and 30."""
    arr_el = alice_predictor.find_element(By.XPATH, "//label[contains(., 'Existing arrears')]//input")
    set_react_input(alice_predictor, arr_el, raw_arrears)
    assert arr_el.get_attribute("value") == expected_arrears


# -------------------- Parametrized Risk Matrix (Live Slider & Mark Inputs) --------------------

@pytest.mark.parametrize("attendance", [0, 45, 65, 74, 75, 90, 100])
@pytest.mark.parametrize("assignment", [0, 50, 75, 100])
@pytest.mark.parametrize("internal", [0, 20, 35])
def test_live_risk_matrix_updates_ui_and_pass_advice(student_driver, attendance, assignment, internal):
    """Changing attendance, assignments, and internal marks recomputes risk %, drivers, and pass advice live."""
    _open_predictor(student_driver)
    card = _subject_card(student_driver, "Data Structures")
    ranges = card.find_elements(By.CSS_SELECTOR, "input[type='range']")
    numbers = card.find_elements(By.CSS_SELECTOR, "input[type='number']")
    assert len(ranges) == 2
    assert len(numbers) == 2

    set_react_input(student_driver, ranges[0], attendance)
    set_react_input(student_driver, ranges[1], assignment)
    set_react_input(student_driver, numbers[0], internal)

    card_text = card.text or card.get_attribute("innerText") or ""
    assert f"{attendance}%" in card_text
    assert f"{assignment}%" in card_text
    assert "%" in card_text
    assert "why this score" in card_text.lower()
    assert "to pass this subject" in card_text.lower()
    if attendance < 73:
        assert "low attendance" in card_text.lower()


@pytest.mark.parametrize("raw_internal,expected_internal", [
    ("-5", "0"),
    ("0", "0"),
    ("24", "24"),
    ("40", "40"),
    ("99", "40"),
])
def test_internal_marks_clamped_to_max(alice_predictor, raw_internal, expected_internal):
    """Internal marks input clamps between 0 and subject internalMax (40)."""
    card = _subject_card(alice_predictor, "Data Structures")
    num_input = card.find_elements(By.CSS_SELECTOR, "input[type='number']")[0]
    set_react_input(alice_predictor, num_input, raw_internal)
    assert num_input.get_attribute("value") == expected_internal


def test_max_internal_input_is_disabled_for_student(alice_predictor):
    """Max internal marks field is read-only/disabled in student view."""
    card = _subject_card(alice_predictor, "Data Structures")
    max_input = card.find_elements(By.CSS_SELECTOR, "input[type='number']")[1]
    assert not max_input.is_enabled()


@pytest.mark.parametrize("subject_name,expected_driver", [
    ("Discrete Maths", "Low attendance"),
    ("Discrete Maths", "Weak internal marks"),
    ("Discrete Maths", "Pending assignments"),
    ("Discrete Maths", "Zero study topics completed"),
])
def test_explainability_driver_badges(alice_predictor, subject_name, expected_driver):
    """Weak metrics surface corresponding explainability driver pills."""
    card = _subject_card(alice_predictor, subject_name)
    assert expected_driver in card.text


def test_no_major_drivers_when_all_metrics_high(alice_predictor):
    """Strong metrics across all inputs clear academic risk driver pills."""
    cgpa_el = alice_predictor.find_element(By.XPATH, "//label[contains(., 'Previous CGPA')]//input")
    set_react_input(alice_predictor, cgpa_el, "9.0")
    card = _subject_card(alice_predictor, "Data Structures")
    ranges = card.find_elements(By.CSS_SELECTOR, "input[type='range']")
    num = card.find_elements(By.CSS_SELECTOR, "input[type='number']")[0]
    set_react_input(alice_predictor, ranges[0], 95)
    set_react_input(alice_predictor, ranges[1], 100)
    set_react_input(alice_predictor, num, 38)
    # Complete all tasks in planner so prep floor is removed
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, "Data Structures")
    for cb in pcard.find_elements(By.CSS_SELECTOR, "input[type='checkbox']"):
        if not cb.is_selected():
            cb.click()
    _open_predictor(alice_predictor)
    card = _subject_card(alice_predictor, "Data Structures")
    alice_predictor.execute_script("arguments[0].scrollIntoView({block: 'center'});", card)
    card_text = card.text or card.get_attribute("innerText") or ""
    assert "no major risk drivers" in card_text.lower()


def test_low_cgpa_and_arrears_trigger_driver_tags(alice_predictor):
    """Low CGPA and existing arrears add corresponding risk driver badges."""
    cgpa_el = alice_predictor.find_element(By.XPATH, "//label[contains(., 'Previous CGPA')]//input")
    arr_el = alice_predictor.find_element(By.XPATH, "//label[contains(., 'Existing arrears')]//input")
    set_react_input(alice_predictor, cgpa_el, "4.5")
    set_react_input(alice_predictor, arr_el, "4")
    card = _subject_card(alice_predictor, "Data Structures")
    assert "Low prior CGPA" in card.text
    assert "Existing arrear history" in card.text


def test_need_external_percentage_displayed_for_low_internals(alice_predictor):
    """Pass advice shows required external exam percentage when internals are low."""
    card = _subject_card(alice_predictor, "Discrete Maths")
    alice_predictor.execute_script("arguments[0].scrollIntoView({block: 'center'});", card)
    card_text = (card.text or card.get_attribute("innerText") or "").lower()
    assert "in the final external exam" in card_text


# -------------------- Exam Study Planner & Mitigation --------------------

def test_planner_tab_displays_three_metric_cards(alice_predictor):
    """Exam Study Planner shows Task Progress, Study Tracker, and Next Exam Countdown."""
    _open_planner(alice_predictor)
    text = alice_predictor.page_source
    assert "Task Progress" in text
    assert "Study Tracker" in text
    assert "Next Exam Countdown" in text


@pytest.mark.parametrize("subject_name,expected_tasks", [
    ("Data Structures", ["Review Linked Lists & Trees", "Implement Graph Traversals (DFS/BFS)", "Solve 2025 Final Exam Paper"]),
    ("Discrete Maths", ["Practice Propositional Logic proofs", "Review recurrence relations formulas", "Solve 5 Induction problems"]),
    ("DBMS", ["Review Normalization (1NF, 2NF, 3NF, BCNF)", "Practice SQL queries on join & group by"]),
])
def test_planner_renders_subject_topics(alice_predictor, subject_name, expected_tasks):
    """Planner displays every syllabus checklist topic under its subject card."""
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, subject_name)
    for topic in expected_tasks:
        assert topic in pcard.text


@pytest.mark.parametrize("subject_name", ["Data Structures", "Discrete Maths", "DBMS"])
def test_checking_all_tasks_reaches_100_percent_done(alice_predictor, subject_name):
    """Checking every topic checkbox updates subject completion to 100% Done."""
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, subject_name)
    for cb in pcard.find_elements(By.CSS_SELECTOR, "input[type='checkbox']"):
        if not cb.is_selected():
            cb.click()
    assert "100% Done" in pcard.text


def test_unchecking_all_tasks_triggers_high_risk_floor(alice_predictor):
    """Unchecking all tasks enforces 75% unstarted prep floor on Predictor tab."""
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, "Data Structures")
    for cb in pcard.find_elements(By.CSS_SELECTOR, "input[type='checkbox']"):
        if cb.is_selected():
            cb.click()
    assert "0% Done (0/3)" in pcard.text
    _open_predictor(alice_predictor)
    card = _subject_card(alice_predictor, "Data Structures")
    assert "unstarted prep" in card.text
    assert "75%" in card.text


def test_completing_tasks_reduces_risk_and_removes_prep_floor(alice_predictor):
    """Completing all Data Structures tasks removes incomplete prep badge and lowers risk."""
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, "Data Structures")
    for cb in pcard.find_elements(By.CSS_SELECTOR, "input[type='checkbox']"):
        if not cb.is_selected():
            cb.click()
    _open_predictor(alice_predictor)
    card = _subject_card(alice_predictor, "Data Structures")
    assert "unstarted prep" not in card.text
    assert "incomplete prep" not in card.text
    assert "prep" in card.text


@pytest.mark.parametrize("hours,minutes,expected_h,expected_m", [
    ("0", "0", "0", "0"),
    ("5", "30", "5", "30"),
    ("12", "45", "12", "45"),
    ("-3", "75", "0", "59"),
])
def test_planner_logged_hours_and_minutes_clamping(alice_predictor, hours, minutes, expected_h, expected_m):
    """Logged hours clamp >= 0 and logged minutes clamp to 0..59."""
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, "Data Structures")
    nums = pcard.find_elements(By.CSS_SELECTOR, "input[type='number']")
    assert len(nums) == 2
    set_react_input(alice_predictor, nums[0], hours)
    set_react_input(alice_predictor, nums[1], minutes)
    assert nums[0].get_attribute("value") == expected_h
    assert nums[1].get_attribute("value") == expected_m


def test_planner_task_progress_persists_across_reload(alice_predictor):
    """Checked syllabus tasks persist in localStorage after page refresh."""
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, "DBMS")
    for cb in pcard.find_elements(By.CSS_SELECTOR, "input[type='checkbox']"):
        if not cb.is_selected():
            cb.click()
    alice_predictor.refresh()
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, "DBMS")
    assert "100% Done (2/2)" in pcard.text


@pytest.mark.parametrize("hrs", [2, 6, 10, 14])
def test_planner_logged_time_accomplished_bar_updates(alice_predictor, hrs):
    """Logging study hours updates Time Accomplished percentage on planner card."""
    _open_planner(alice_predictor)
    pcard = _planner_card(alice_predictor, "Discrete Maths")
    nums = pcard.find_elements(By.CSS_SELECTOR, "input[type='number']")
    set_react_input(alice_predictor, nums[0], str(hrs))
    set_react_input(alice_predictor, nums[1], "0")
    expected_pct = round(min(100, (hrs / 15.0) * 100))
    assert f"{expected_pct}%" in pcard.text
