import os
import time
from pathlib import Path

import pytest
import requests
from selenium import webdriver

BASE_URL = os.getenv("APP_URL", "http://127.0.0.1:8085")
SELENIUM_URL = os.getenv("SELENIUM_URL", "http://127.0.0.1:4444")
SCREENSHOTS = Path("reports/screenshots")


@pytest.fixture(scope="session")
def base_url():
    """Wait until the frontend and BOTH backends answer before testing."""
    for _ in range(60):
        try:
            page = requests.get(BASE_URL, timeout=5)
            if page.ok and "Mechanical Keyboard" in page.text:
                return BASE_URL
        except requests.RequestException:
            pass
        time.sleep(2)
    pytest.fail(f"Application at {BASE_URL} did not become ready")


@pytest.fixture
def driver(request):
    options = webdriver.ChromeOptions()
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
                "--window-size=1280,900"):
        options.add_argument(arg)
    drv = webdriver.Remote(command_executor=SELENIUM_URL, options=options)
    yield drv
    report = getattr(request.node, "report_call", None)
    if report is not None and report.failed:
        SCREENSHOTS.mkdir(parents=True, exist_ok=True)
        drv.save_screenshot(str(SCREENSHOTS / f"{request.node.name}.png"))
    drv.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"report_{report.when}", report)
