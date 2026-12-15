"""
Android Pixel 10 Pro device simulator.

Each session gets unique identifiers (IMEI, Android ID, device fingerprint,
Chrome version patch) while the hardware identity remains "Pixel 10 Pro".
"""

import random
import string
import uuid
from dataclasses import dataclass, field

import config


# ── Helpers ───────────────────────────────────────────────────────────────────

def _luhn_sum(number: str) -> int:
    """Return the Luhn sum mod 10 for a numeric string (0 == valid)."""
    digits = [int(d) for d in number]
    odd_digits = digits[-1::-2]          # not doubled
    even_digits = digits[-2::-2]         # doubled
    total = sum(odd_digits)
    for d in even_digits:
        total += sum(divmod(d * 2, 10))
    return total % 10


def _luhn_check_digit(partial: str) -> str:
    """Return the check digit needed to make `partial + digit` Luhn-valid."""
    return str((10 - _luhn_sum(partial + "0")) % 10)


def _is_valid_imei(imei: str) -> bool:
    """Validate a 15-digit IMEI via the Luhn algorithm."""
    return len(imei) == 15 and imei.isdigit() and _luhn_sum(imei) == 0


def _generate_imei() -> str:
    """Generate a syntactically valid 15-digit IMEI with Luhn check digit."""
    # Google-allocated TAC range (UK BABT "35" prefix)
    tac = "35" + "".join(random.choices(string.digits, k=6))
    serial = "".join(random.choices(string.digits, k=6))
    partial = tac + serial                # 14 digits
    return partial + _luhn_check_digit(partial)


def _generate_android_id() -> str:
    """Generate a 16-character hex Android ID (64-bit)."""
    return "".join(random.choices("0123456789abcdef", k=16))


def _generate_device_fingerprint(
    brand: str,
    model: str,
    build_id: str,
    android: str,
    incremental: str | None = None,
) -> str:
    """
    Return a realistic Android build fingerprint.

    Format: {brand}/{product}/{device}:{release}/{id}/{incremental}:{type}/{tags}
    Example: google/husky/husky:15/AP4A.250105.002/12701944:user/release-keys
    """
    slug = model.lower().replace(" ", "_")
    inc = incremental or "".join(random.choices(string.digits, k=8))
    return (
        f"{brand.lower()}/{slug}/{slug}:{android}/"
        f"{build_id}/{inc}:user/release-keys"   # ✅ release build → user/release-keys
    )


def _random_chrome_patch() -> str:
    """Return a slightly randomised Chrome version string."""
    major = config.CHROME_MAJOR_VERSION
    minor = 0
    build = random.randint(6360, 6380)
    patch = random.randint(70, 100)
    return f"{major}.{minor}.{build}.{patch}"


# ── Device profile dataclass ──────────────────────────────────────────────────

@dataclass
class DeviceProfile:
    imei: str
    android_id: str
    device_fingerprint: str
    user_agent: str
    chrome_version: str
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    # Fixed Pixel 10 Pro hardware identity
    model: str = config.DEVICE_MODEL
    brand: str = config.DEVICE_BRAND
    manufacturer: str = config.DEVICE_MANUFACTURER
    android_version: str = config.ANDROID_VERSION
    android_sdk: str = config.ANDROID_SDK
    build_id: str = config.BUILD_ID

    def __post_init__(self) -> None:
        # Sanity-check generated identifiers
        if not _is_valid_imei(self.imei):
            raise ValueError(f"Generated IMEI is not Luhn-valid: {self.imei}")

    def as_headers(self) -> dict:
        """Return HTTP headers that identify this device."""
        return {
            "User-Agent": self.user_agent,
            "X-Device-Model": self.model,
            "X-Android-ID": self.android_id,
            "X-Android-Version": self.android_version,
            "X-Android-SDK": self.android_sdk,
            "X-Device-Fingerprint": self.device_fingerprint,
            "X-Session-ID": self.session_id,
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
        }

    def summary(self) -> str:
        """Human-readable summary for Telegram messages."""
        return (
            f"📱 *Device Profile*\n"
            f"Model: {self.model}\n"
            f"Android: {self.android_version} (SDK {self.android_sdk})\n"
            f"IMEI: `{self.imei}`\n"
            f"Android ID: `{self.android_id}`\n"
            f"Fingerprint: `{self.device_fingerprint}`\n"
            f"Session: `{self.session_id[:8]}…`"
        )


# ── Public factory ────────────────────────────────────────────────────────────

def create_device_profile() -> DeviceProfile:
    """
    Create a fresh Pixel 10 Pro device profile with unique per-session
    identifiers.
    """
    chrome_version = _random_chrome_patch()
    template = random.choice(config.USER_AGENT_TEMPLATES)
    user_agent = template.format(
        android=config.ANDROID_VERSION,
        model=config.DEVICE_MODEL,
        build=config.BUILD_ID,
        chrome=chrome_version,
    )
    fingerprint = _generate_device_fingerprint(
        brand=config.DEVICE_BRAND,
        model=config.DEVICE_MODEL,
        build_id=config.BUILD_ID,
        android=config.ANDROID_VERSION,
    )
    return DeviceProfile(
        imei=_generate_imei(),
        android_id=_generate_android_id(),
        device_fingerprint=fingerprint,
        user_agent=user_agent,
        chrome_version=chrome_version,
    )
