from __future__ import annotations

import re

from app.utils import normalize_text


SAFE_CUSTOMER_REPLY = (
    "We have noted your concern. Our support team will review it through official "
    "channels, and any eligible action will be processed after proper verification."
)

SAFE_NEXT_ACTION = (
    "Verify the case using official support records, document the evidence, and "
    "escalate for human review when required."
)

_CREDENTIAL_PATTERNS = (
    r"\b(send|share|provide|give|tell|submit|enter)\b.{0,60}\b(otp|pin|password|full card number|card number|card details)\b",
    r"\b(otp|pin|password|full card number|card number|card details)\b.{0,60}\b(send|share|provide|give|tell|submit|enter)\b",
    r"\b(otp|pin|password)\b.{0,30}\b(chai|dao|den|din|দিন|দেন)\b",
)

_PROMISE_PATTERNS = (
    r"\bwe\s+will\s+refund\b",
    r"\bwe\s+will\s+reverse\b",
    r"\bwe\s+will\s+recover\b",
    r"\byour\s+money\s+will\s+be\s+returned\b",
    r"\byour\s+transaction\s+will\s+be\s+reversed\b",
    r"\btransaction\s+will\s+be\s+reversed\b",
    r"\bwill\s+be\s+refunded\b",
    r"\bwill\s+be\s+reversed\b",
    r"\bconfirmed\s+(refund|reversal|recovery|account unblock)\b",
    r"\bguaranteed\s+(refund|reversal|recovery)\b",
    r"\baccount\s+will\s+be\s+unblocked\b",
)

_NEGATION_MARKERS = ("do not", "don't", "never", "avoid", "without")


def _is_negated(text: str, start: int) -> bool:
    prefix = text[max(0, start - 24) : start]
    return any(marker in prefix for marker in _NEGATION_MARKERS)


def contains_unsafe_content(text: str) -> bool:
    normalized = normalize_text(text)

    for pattern in _CREDENTIAL_PATTERNS:
        for match in re.finditer(pattern, normalized):
            if not _is_negated(normalized, match.start()):
                return True

    return any(re.search(pattern, normalized) for pattern in _PROMISE_PATTERNS)


def sanitize_customer_reply(text: str) -> str:
    if contains_unsafe_content(text):
        return SAFE_CUSTOMER_REPLY
    return text


def sanitize_recommended_next_action(text: str) -> str:
    if contains_unsafe_content(text):
        return SAFE_NEXT_ACTION
    return text


def sanitize_response_texts(recommended_next_action: str, customer_reply: str) -> tuple[str, str]:
    return (
        sanitize_recommended_next_action(recommended_next_action),
        sanitize_customer_reply(customer_reply),
    )
