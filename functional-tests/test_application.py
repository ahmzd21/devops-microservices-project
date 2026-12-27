from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def wait_for_text(driver, text):
    WebDriverWait(driver, 15).until(
        EC.text_to_be_present_in_element((By.TAG_NAME, "body"), text))


def test_homepage_lists_products(driver, base_url):
    driver.get(base_url)
    assert "Wrong Title" in driver.title
    names = [h.text for h in driver.find_elements(By.CSS_SELECTOR, ".card h3")]
    assert names == ["Mechanical Keyboard", "Wireless Mouse", "USB-C Hub"]


def test_place_order_appears_in_recent_orders(driver, base_url):
    driver.get(base_url)
    card = driver.find_elements(By.CSS_SELECTOR, ".grid .card")[1]
    quantity = card.find_element(By.NAME, "quantity")
    quantity.clear()
    quantity.send_keys("2")
    card.find_element(By.TAG_NAME, "button").click()
    wait_for_text(driver, "Order created successfully")
    wait_for_text(driver, "2 × Wireless Mouse")


def test_quantity_above_stock_is_blocked(driver, base_url):
    driver.get(base_url)
    quantity = driver.find_element(By.NAME, "quantity")
    quantity.clear()
    quantity.send_keys("9999")
    valid = driver.execute_script("return arguments[0].checkValidity();", quantity)
    assert valid is False
