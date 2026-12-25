"""Recognize Spanish identity numbers, accounts, and contact details in plain text."""

from dataclasses import dataclass
import re


IBAN_LENGTHS = {
    "AD": 24, "AT": 20, "BE": 16, "CH": 21, "DE": 22, "DK": 18, "ES": 24, "FI": 18, "FR": 27, "GB": 22,
    "IE": 22, "IT": 27, "LU": 20, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24, "SE": 24,
}
_GAP = r"[ \u00a0\r\n-]{0,3}"
_IBAN = "|".join(rf"{country}\d{{2}}(?:{_GAP}[A-Z0-9]){{{length - 4}}}" for country, length in IBAN_LENGTHS.items())


@dataclass(frozen=True)
class Finding:
    kind: str
    start: int
    end: int


def digits(text):
    return "".join(char for char in text if char.isdigit())


def is_card(text):
    number = digits(text)
    if not 13 <= len(number) <= 19 or len(set(number)) == 1:
        return False
    doubled = (int(digit) * (1 + position % 2) for position, digit in enumerate(reversed(number)))
    return sum(value - 9 if value > 9 else value for value in doubled) % 10 == 0


def is_social_security(text):
    number = digits(text)
    province, serial, control = number[:2], int(number[2:10]), int(number[10:])
    base = int(province) * 10_000_000 + serial if serial < 10_000_000 else int(province + number[2:10])
    return base % 97 == control


# Earlier rows win when two patterns overlap. Identity numbers and IBAN skip their check digit
# on purpose: one with a typo or an OCR error still identifies a person.
PATTERNS = tuple((kind, re.compile(rf"(?<!\w)(?:{pattern})(?!\w)"), valid) for kind, pattern, valid in (
    ("email", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", None),
    ("iban", _IBAN, None),
    ("card", r"\d(?:[ \u00a0-]?\d){12,18}", is_card),
    ("social", r"\d{2}[ /-]?\d{8}[ /-]?\d{2}", is_social_security),
    ("id", r"(?:\d{7,8}|\d{1,2}\.\d{3}\.\d{3})(?:[ \u00a0-]{0,3}[A-Z]|[a-z])", None),
    ("id", r"[XYZ][ \u00a0-]?\d{7}[ \u00a0-]?[A-Z]", None),
    ("company", r"[ABCDEFGHJNPQRSUVW][ \u00a0-]?(?:\d{7}|\d{2}\.\d{3}\.\d{2})[ \u00a0-]?[0-9A-J]", None),
    ("phone", r"(?:(?:\+|00)34[ .-]?)?[6-9]\d{2}(?:(?:[ -]?\d{3}){2}|(?:[ .-]?\d{2}){3})", None),
    ("phone", r"\+\d{1,3}(?:[ .-]?\d){7,12}", None),
    ("plate", r"\d{4}[ -]?[BCDFGHJKLMNPRSTVWXYZ]{3}", None),
))


def find_private_data(text, extra=(), patterns=PATTERNS):
    """Return the findings in reading order. `extra` holds (kind, literal value) pairs to locate as well."""
    taken = []
    literals = (
        (kind, re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, value.split())) + r"(?!\w)", re.IGNORECASE))
        # Longest first, so "Ana López Gil" is not split by a shorter "Ana López".
        for kind, value in sorted(extra, key=lambda item: -len(item[1])) if value.strip()
    )
    for kind, pattern, valid in patterns:
        for hit in pattern.finditer(text):
            start, end = hit.span()
            if (valid is None or valid(hit.group())) and all(end <= item.start or start >= item.end for item in taken):
                taken.append(Finding(kind, start, end))
    for kind, pattern in literals:
        for hit in pattern.finditer(text):
            start, end = hit.span()
            # An address can contain a phone already found. Only skip what is completely covered.
            if not any(item.start <= start and end <= item.end for item in taken):
                taken.append(Finding(kind, start, end))
    return sorted(taken, key=lambda item: item.start)
