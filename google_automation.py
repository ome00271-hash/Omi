"""
Google One automation using Selenium.

Logs into a Gmail account, navigates to Google One, detects the
12-month free Gemini Pro offer, and returns the activation / payment link.
"""

import logging
import os
import re
import time
from typing import Optional
from urllib.parse import urlparse

from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

import config
from device_simulator import DeviceProfile

logger = logging.getLogger(__name__)


def _build_driver(profile: DeviceProfile) -> webdriver.Chrome:
    """Return a headless Chrome WebDriver configured for the device profile."""
    options = Options()

    chrome_bin = os.environ.get("CHROME_BIN")
    if chrome_bin:
        options.binary_location = chrome_bin

    if config.HEADLESS:
        options.add_argument("--headless=new")

    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-notifications")
    options.add_argument(
        f"--window-size={config.DEVICE_VIEWPORT_WIDTH},"
        f"{config.DEVICE_VIEWPORT_HEIGHT}"
    )
    options.add_argument(f"--user-agent={profile.user_agent}")

    mobile_emulation = {
        "deviceMetrics": {
            "width": config.DEVICE_VIEWPORT_WIDTH,
            "height": config.DEVICE_VIEWPORT_HEIGHT,
            "pixelRatio": config.DEVICE_PIXEL_RATIO,
        },
        "userAgent": profile.user_agent,
    }
    options.add_experimental_option("mobileEmulation", mobile_emulation)

    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--disable-blink-features=AutomationControlled")

    chromedriver_path = os.environ.get("CHROMEDRIVER_PATH")
    if chromedriver_path:
        service = Service(executable_path=chromedriver_path)
    else:
        try:
            from webdriver_manager.chrome import ChromeDriverManager
            service = Service(ChromeDriverManager().install())
        except Exception:
            logger.warning("webdriver-manager failed; using Selenium Manager")
            service = Service()

    driver = webdriver.Chrome(service=service, options=options)
    driver.implicitly_wait(config.IMPLICIT_WAIT)
    driver.set_page_load_timeout(config.PAGE_LOAD_TIMEOUT)
    return driver


def _wait_for(driver: webdriver.Chrome, by: str, value: str,
               timeout: int = config.WEBDRIVER_TIMEOUT) -> WebElement:
    """Return element after waiting for it to be clickable."""
    return WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((by, value))
    )


def _login_succeeded(url: str) -> bool:
    """True if URL is past the Google sign-in flow."""
    hostname = (urlparse(url).hostname or "").lower()
    return hostname != "accounts.google.com"


def _gmail_login(driver: webdriver.Chrome, email: str, password: str) -> bool:
    """Perform Gmail / Google account login."""
    try:
        driver.get(config.GMAIL_LOGIN_URL)

        email_field = _wait_for(driver, By.CSS_SELECTOR, 'input[type="email"]')
        email_field.clear()
        email_field.send_keys(email)

        _wait_for(driver, By.ID, "identifierNext").click()

        password_field = _wait_for(
            driver, By.CSS_SELECTOR, 'input[type="password"]'
        )
        password_field.clear()
        password_field.send_keys(password)

        _wait_for(driver, By.ID, "passwordNext").click()

        time.sleep(3)

        try:
            error_el = driver.find_element(
                By.CSS_SELECTOR,
                '[jsname="B34EJ"], [aria-live="assertive"]',
            )
            error_text = (error_el.text or "").strip()
            if error_text:
                logger.warning("Login error detected: %s", error_text)
                return False
        except NoSuchElementException:
            pass

        current_url = driver.current_url
        if _login_succeeded(current_url):
            logger.info("Login succeeded for %s (URL: %s)", email, current_url)
            return True

        logger.warning("Login may have failed: %s", current_url)
        return False

    except TimeoutException as exc:
        logger.error("Timeout during login: %s", exc)
        return False
    except WebDriverException as exc:
        logger.error("WebDriver error during login: %s", exc)
        return False


def _extract_payment_link(driver: webdriver.Chrome) -> Optional[str]:
    """Scan the current page for a Gemini Pro offer / activation link."""
    keywords = config.GEMINI_OFFER_KEYWORDS

    all_links = driver.find_elements(By.TAG_NAME, "a")

    for link in all_links:
        try:
            text = " ".join(filter(None, [
                link.text,
                link.get_attribute("aria-label"),
            ])).lower()
            href = link.get_attribute("href") or ""
            if href and any(kw in text for kw in keywords):
                logger.info("Offer link via text match: %s", href)
                return href
        except Exception:
            continue

    url_patterns = re.compile(
        r"(gemini|upgrade|activate|offer|redeem|trial|checkout)",
        re.IGNORECASE,
    )
    for link in all_links:
        try:
            href = link.get_attribute("href") or ""
            if href and url_patterns.search(href):
                logger.info("Offer link via URL pattern: %s", href)
                return href
        except Exception:
            continue

    for btn in driver.find_elements(By.CSS_SELECTOR, "button, [role='button']"):
        try:
            text = (btn.text or "").lower()
            if not any(kw in text for kw in keywords):
                continue
            try:
                parent = btn.find_element(By.XPATH, "ancestor::a")
                href = parent.get_attribute("href") or ""
                if href:
                    logger.info("Offer link via button parent: %s", href)
                    return href
            except NoSuchElementException:
                pass
            logger.info(
                "Offer CTA found; returning current URL: %s",
                driver.current_url,
            )
            return driver.current_url
        except Exception:
            continue

    return None


def _navigate_google_one(driver: webdriver.Chrome) -> Optional[str]:
    """Navigate to Google One and attempt to find the offer link."""
    consent_selectors = (
        '[aria-label="Accept all"]',
        '[aria-label="Accept All"]',
        'button[jsname="higCR"]',
        '[data-action="accept"]',
    )

    for url in (config.GOOGLE_ONE_URL, config.GOOGLE_ONE_OFFERS_URL):
        try:
            logger.info("Navigating to %s", url)
            driver.get(url)
            time.sleep(3)

            for selector in consent_selectors:
                try:
                    driver.find_element(By.CSS_SELECTOR, selector).click()
                    time.sleep(1)
                    break
                except NoSuchElementException:
                    continue

            link = _extract_payment_link(driver)
            if link:
                return link

        except (TimeoutException, WebDriverException) as exc:
            logger.warning("Error accessing %s: %s", url, exc)

    return None


class GoogleAutomationError(Exception):
    """Raised when automation encounters an unrecoverable error."""


def check_gemini_offer(email: str, password: str,
                       device: DeviceProfile) -> Optional[str]:
    """Main entry point — login, navigate, return offer link (or None)."""
    driver: Optional[webdriver.Chrome] = None
    try:
        logger.info("Starting WebDriver for session %s", device.session_id)
        driver = _build_driver(device)

        if not _gmail_login(driver, email, password):
            raise GoogleAutomationError(
                "Login failed – check credentials or complete any "
                "verification challenge manually."
            )

        return _navigate_google_one(driver)

    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
