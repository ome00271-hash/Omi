"""
Configuration and constants for the Pixel 10 Pro Google One Gemini Bot.
"""

import os

# ── Telegram ──────────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")

# ── Google URLs ───────────────────────────────────────────────────────────────
GMAIL_LOGIN_URL = "https://accounts.google.com/signin/v2/identifier"
GOOGLE_ONE_URL = "https://one.google.com/"
GOOGLE_ONE_OFFERS_URL = "https://one.google.com/about/plans"

# ── Selenium / WebDriver ──────────────────────────────────────────────────────
WEBDRIVER_TIMEOUT = 30
IMPLICIT_WAIT = 10
PAGE_LOAD_TIMEOUT = 60
HEADLESS = True

# ── Device identity (fixed hardware profile: Pixel 10 Pro) ────────────────────
DEVICE_MODEL = "Pixel 10 Pro"
DEVICE_BRAND = "google"
DEVICE_MANUFACTURER = "Google"
ANDROID_VERSION = "16"
ANDROID_SDK = "36"
BUILD_ID = "BP2A.250605.031.A2"

# ── Viewport (Pixel 10 Pro) ───────────────────────────────────────────────────
DEVICE_VIEWPORT_WIDTH = 412
DEVICE_VIEWPORT_HEIGHT = 915
DEVICE_PIXEL_RATIO = 3.0

# ── Chrome ────────────────────────────────────────────────────────────────────
CHROME_MAJOR_VERSION = "131"

# ── User-Agent templates ──────────────────────────────────────────────────────
USER_AGENT_TEMPLATES = [
    (
        "Mozilla/5.0 (Linux; Android {android}; {model}) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/{chrome} Mobile Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Linux; Android {android}; {model} Build/{build}) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/{chrome} Mobile Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Linux; Android {android}; {model}) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/{chrome} Mobile Safari/537.36 EdgA/{chrome}"
    ),
]

# ── Gemini offer detection ────────────────────────────────────────────────────
GEMINI_OFFER_KEYWORDS = [
    "gemini",
    "google one",
    "12 month",
    "free trial",
    "activate",
    "redeem",
    "upgrade",
    "pro plan",
    "offer",
]

# ── Session storage ───────────────────────────────────────────────────────────
SESSION_STORE: dict = {}

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
