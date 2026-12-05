"""Field rules for a public application. enrollmentValidation.js mirrors them."""
import re
import unicodedata
from datetime import date

NAME_PUNCTUATION = " '‘’-‐‑."
# A generational suffix typed into the one-box emergency contact name.
GENERATION = re.compile(r",?\s+(jr\.?|sr\.?|[ivx]+|[0-9]{1,2}(st|nd|rd|th)\.?)$", re.IGNORECASE)
MOBILE_INPUT = re.compile(r"\+?[0-9 ()\-]+")
MOBILE_NUMBER = re.compile(r"(09|\+639)[0-9]{9}")

# field: (rule, longest value, required)
RULES = {
    "first_name": ("name", 100, True),
    "middle_name": ("initial", None, False),
    "last_name": ("name", 100, True),
    "suffix": ("suffix", 20, False),
    "sex": (("Female", "Male"), None, True),
    "barangay": ("line", 100, True),
    "address_line": ("line", 200, True),
    "guardian_first_name": ("name", 60, True),
    "guardian_middle_name": ("initial", None, False),
    "guardian_last_name": ("name", 60, True),
    "guardian_suffix": ("suffix", 20, False),
    "guardian_relationship": ("line", 50, True),
    "guardian_mobile": ("mobile", 30, True),
    "emergency_name": ("full_name", 150, True),
    "emergency_relationship": ("line", 50, True),
    "emergency_mobile": ("mobile", 30, True),
    "allergies": ("text", 500, False),
    "medical_conditions": ("text", 500, False),
    "preferred_session": (("AM", "PM"), None, False),
}
KEYS = frozenset({*RULES, "birth_date", "privacy_version", "privacy_consent"})

REQUIRED = "This field is required."
BAD_DATE = "Enter a valid date of birth that is not in the future."
BAD_NAME = "Use letters, spaces, apostrophes, hyphens and periods only."
BAD_INITIAL = "Enter one letter only, for example B."
BAD_SUFFIX = "Enter a suffix such as Jr., III or 2nd."
BAD_CHOICE = "Choose one of the listed options."
BAD_LINE = "Enter this on one line, without special control characters."
BAD_MOBILE = "Enter 09 and 9 more digits, or +639 and 9 more digits."
BAD_CONSENT = "Read and accept the current Privacy Notice."


def _letters(value):
    return any(unicodedata.category(c).startswith("L") for c in value)


def _name(value):
    return _letters(value) and all(
        c in NAME_PUNCTUATION or unicodedata.category(c)[0] in "LM" for c in value
    )


def _printable(value, allowed=""):
    return all(
        c in allowed or unicodedata.category(c) not in ("Cc", "Cs", "Zl", "Zp") for c in value
    )


def birth_date(value):
    """The date string when it is a real, past or present YYYY-MM-DD date, else None."""
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return value if parsed.isoformat() == value and parsed <= date.today() else None


def _check(rule, limit, value):
    """(stored value, error message or None) for a nonblank, trimmed value."""
    if isinstance(rule, tuple):
        return value, None if value in rule else BAD_CHOICE
    if rule == "initial":
        letter = unicodedata.normalize("NFC", value).removesuffix(".")
        upper = letter.upper()
        if len(letter) != 1 or len(upper) != 1 or not _letters(letter):
            return value, BAD_INITIAL
        return f"{upper}.", None
    if len(value) > limit:
        return value, f"Use {limit} characters or fewer."
    if rule == "name":
        return value, None if _name(value) else BAD_NAME
    if rule == "full_name":
        return value, None if _name(GENERATION.sub("", value)) else BAD_NAME
    if rule == "suffix":
        allowed = all(
            c in NAME_PUNCTUATION or c in "0123456789" or unicodedata.category(c)[0] in "LM"
            for c in value
        )
        return value, None if allowed and _letters(value) else BAD_SUFFIX
    if rule == "mobile":
        number = re.sub(r"[ ()\-]", "", value)
        if MOBILE_INPUT.fullmatch(value) and MOBILE_NUMBER.fullmatch(number):
            return number, None
        return value, BAD_MOBILE
    if rule == "line":
        return value, None if _printable(value) else BAD_LINE
    return value, None if _printable(value, "\r\n\t") else BAD_LINE


def validate_application(body):
    """(cleaned application, field errors), or None when the request shape is wrong."""
    if (
        not isinstance(body, dict)
        or set(body) != KEYS
        or not all(isinstance(body[field], str) for field in (*RULES, "birth_date"))
        or type(body["privacy_version"]) is not int
        or type(body["privacy_consent"]) is not bool
    ):
        return None
    cleaned, errors = dict(body), {}
    for field, (rule, limit, required) in RULES.items():
        value = body[field].strip()
        if not value:
            cleaned[field] = ""
            if required:
                errors[field] = REQUIRED
            continue
        cleaned[field], error = _check(rule, limit, value)
        if error:
            errors[field] = error
    cleaned["birth_date"] = body["birth_date"].strip()
    if birth_date(cleaned["birth_date"]) is None:
        errors["birth_date"] = BAD_DATE
    if body["privacy_consent"] is not True:
        errors["privacy_consent"] = BAD_CONSENT
    return cleaned, errors
