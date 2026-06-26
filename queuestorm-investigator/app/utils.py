from __future__ import annotations

import re
import unicodedata
from typing import Iterable


BENGALI_DIGIT_TRANSLATION = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def to_ascii_digits(value: str) -> str:
    return str(value or "").translate(BENGALI_DIGIT_TRANSLATION)


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKC", to_ascii_digits(value))
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_identifier(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]", "", to_ascii_digits(value)).upper()


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", to_ascii_digits(value))
    if digits.startswith("880") and len(digits) == 13:
        return "0" + digits[3:]
    if digits.startswith("88") and len(digits) == 13 and digits[2:4] == "01":
        return digits[2:]
    if digits.startswith("1") and len(digits) == 10:
        return "0" + digits
    return digits


def extract_phone_numbers(text: str) -> list[str]:
    compact = re.sub(r"[\s().-]", "", to_ascii_digits(text))
    phones = {
        normalize_phone(match)
        for match in re.findall(r"(?:\+?88)?01[3-9]\d{8}", compact)
    }
    return sorted(phone for phone in phones if phone)


def _parse_amount_token(token: str) -> float | None:
    cleaned = to_ascii_digits(token).replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _append_amount(amounts: list[float], seen: set[float], token: str) -> None:
    amount = _parse_amount_token(token)
    if amount is None:
        return
    normalized = round(amount, 2)
    if normalized not in seen:
        seen.add(normalized)
        amounts.append(amount)


def extract_amounts(text: str) -> list[float]:
    normalized = normalize_text(text)
    amounts: list[float] = []
    seen: set[float] = set()

    currency_words = r"(?:bdt|tk|taka|৳|টাকা)"
    number = r"([0-9][0-9,]*(?:\.[0-9]+)?)"

    for pattern in (
        rf"{currency_words}\s*{number}",
        rf"{number}\s*{currency_words}",
        rf"৳\s*{number}",
    ):
        for match in re.finditer(pattern, normalized):
            token = match.group(1)
            _append_amount(amounts, seen, token)

    general_number = (
        r"(?<![\w+.-])"
        r"([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]{3,9}(?:\.[0-9]+)?)"
        r"(?![\w.-])"
    )
    for match in re.finditer(general_number, normalized):
        _append_amount(amounts, seen, match.group(1))

    return amounts


def extract_transaction_ids(text: str) -> list[str]:
    normalized = to_ascii_digits(text)
    ids: set[str] = set()

    for match in re.finditer(r"\b((?:txn|trx)[\s:_-]*[a-zA-Z0-9][a-zA-Z0-9_-]*)\b", normalized, re.I):
        ids.add(match.group(1).strip().upper().replace(" ", "-").replace("_", "-"))

    for match in re.finditer(r"\b([A-Z]{2,6}-[0-9][A-Z0-9-]*)\b", normalized, re.I):
        ids.add(match.group(1).strip().upper())

    return sorted(ids)


def extract_entity_ids(text: str) -> list[str]:
    normalized = normalize_text(text)
    ids: set[str] = set()
    patterns = (
        r"\b(?:merchant|mrc|mid)\s*(?:id)?\s*[:#-]?\s*([a-z0-9][a-z0-9_-]{2,})",
        r"\b(?:agent|agt|aid)\s*(?:id)?\s*[:#-]?\s*([a-z0-9][a-z0-9_-]{2,})",
        r"(?:মার্চেন্ট|এজেন্ট)\s*(?:আইডি)?\s*[:#-]?\s*([a-z0-9][a-z0-9_-]{2,})",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, normalized, re.I):
            ids.add(match.group(1).upper())
    return sorted(ids)


def amount_matches(claimed_amount: float, actual_amount: float, tolerance: float = 0.01) -> bool:
    return abs(float(claimed_amount) - float(actual_amount)) <= tolerance


def first_or_none(values: Iterable[str]) -> str | None:
    for value in values:
        return value
    return None
