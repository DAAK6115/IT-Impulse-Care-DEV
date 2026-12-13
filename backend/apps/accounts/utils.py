import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_phone(value: str) -> str:
    """Normalise un numéro ivoirien : '07 07 00 00 01' -> '+2250707000001'."""
    digits = re.sub(r"[^\d+]", "", value or "")
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    if not digits.startswith("+"):
        digits = "+225" + digits
    return digits


def normalize_identifier(value: str):
    value = (value or "").strip()
    if EMAIL_RE.match(value):
        return value.lower(), "email"
    phone = normalize_phone(value)
    if re.fullmatch(r"\+\d{8,15}", phone):
        return phone, "phone"
    return value, None
