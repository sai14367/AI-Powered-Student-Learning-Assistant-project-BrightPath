"""Optional UI smoke test. Run app.py, install playwright and Chromium, then run this file."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE_URL = os.getenv("TEST_BASE_URL", "http://127.0.0.1:5000")
SCREENSHOTS = os.getenv("TEST_SCREENSHOT_DIR")
def screenshot(page, filename):
    if SCREENSHOTS:
        target = Path(SCREENSHOTS)
        target.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target / filename), full_page=True)

with sync_playwright() as playwright:
    executable = os.getenv("CHROMIUM_PATH")
    browser = playwright.chromium.launch(executable_path=executable or None, headless=True, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(BASE_URL)
    expect(page.locator("#provider-label")).to_have_text("Practice mode")
    expect(page.locator("#new-chat")).to_be_enabled()
    screenshot(page, "desktop-welcome.png")
    page.locator("#student-name").fill("Anjali")
    page.locator("#student-grade").select_option("2")
    page.locator("#new-chat").click()
    expect(page.locator("#active-student")).to_have_text("Anjali · Grade 2")
    page.get_by_role("button", name="Why do things fall?").click()
    expect(page.locator("#question")).to_have_value("Explain gravity.")
    page.locator("#send").click()
    expect(page.locator(".message.assistant .message-content")).to_contain_text("Earth pulls")
    expect(page.locator("#history-count")).to_have_text("1")
    expect(page.locator("#send")).to_be_disabled()
    screenshot(page, "grade-2.png")

    page.locator("#question").fill("Give another example.")
    page.locator("#question").press("Enter")
    expect(page.locator(".message.assistant .message-content")).to_have_count(2)
    expect(page.locator(".message.assistant .message-content").last).to_contain_text("gravity")
    page.locator("#student-grade").select_option("8")
    page.locator("#new-chat").click()
    expect(page.locator("#active-student")).to_have_text("Anjali · Grade 8")
    page.locator("#question").fill("Explain gravity.")
    page.locator("#send").click()
    expect(page.locator(".message.assistant .message-content")).to_contain_text("9.8")
    expect(page.locator("#history-count")).to_have_text("2")
    screenshot(page, "grade-8.png")

    page.reload()
    expect(page.locator("#active-student")).to_have_text("Anjali · Grade 8")
    expect(page.locator(".message.assistant .message-content")).to_contain_text("9.8")
    page.locator(".history-item").filter(has_text="Grade 2").click()
    expect(page.locator("#active-student")).to_have_text("Anjali · Grade 2")
    expect(page.locator(".message.assistant .message-content")).to_have_count(2)

    # Simulate a slow upstream response and an API error to verify retry UX.
    page.route("**/api/conversations/*/messages", lambda route: (
        page.wait_for_timeout(500),
        route.fulfill(status=429, content_type="application/json", body='{"error":"Demo quota error. Try again."}')
    ))
    page.locator("#question").fill("Try again")
    page.locator("#send").click()
    expect(page.locator("#typing")).to_be_visible()
    expect(page.locator("#error")).to_have_text("Demo quota error. Try again.")
    expect(page.locator("#question")).to_have_value("Try again")
    expect(page.locator(".message.assistant .message-content")).to_have_count(2)
    page.unroute("**/api/conversations/*/messages")
    page.locator("#question").fill("Explain fractions.")
    page.locator("#send").click()
    expect(page.locator(".message.assistant .message-content")).to_have_count(3)
    expect(page.locator("#error")).to_be_hidden()

    # A different browser context must not see the first student's conversations.
    mobile_context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    mobile = mobile_context.new_page()
    mobile.on("pageerror", lambda error: errors.append(str(error)))
    mobile.goto(BASE_URL)
    expect(mobile.locator("#provider-label")).to_have_text("Practice mode")
    expect(mobile.locator("#history-count")).to_have_text("0")
    screenshot(mobile, "mobile-welcome.png")
    mobile.locator("#setup-profile").click()
    expect(mobile.locator("#sidebar")).to_be_visible()
    mobile.locator("#student-name").fill("Sam")
    mobile.locator("#student-grade").select_option("4")
    mobile.locator("#new-chat").click()
    expect(mobile.locator("#active-student")).to_have_text("Sam · Grade 4")
    expect(mobile.locator("#sidebar")).not_to_be_visible()
    mobile.locator("#question").fill("Explain water cycle.")
    mobile.locator("#send").click()
    expect(mobile.locator(".message.assistant .message-content")).to_contain_text("water")
    screenshot(mobile, "mobile-chat.png")
    assert mobile.evaluate("document.documentElement.scrollWidth === window.innerWidth"), "Horizontal overflow on mobile"
    assert not errors, errors
    browser.close()
    print("PASS: Desktop, mobile, grade comparison, context, reload/history, loading, errors/retry, browser isolation.")
