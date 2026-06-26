from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.models import (
    AnalysisResponse,
    CaseType,
    Department,
    EvidenceVerdict,
    Severity,
    TicketRequest,
    TransactionRecord,
)
from app.safety import sanitize_response_texts
from app.utils import (
    amount_matches,
    extract_amounts,
    extract_entity_ids,
    extract_phone_numbers,
    extract_transaction_ids,
    first_or_none,
    normalize_identifier,
    normalize_phone,
    normalize_text,
)


CASE_KEYWORDS: dict[CaseType, tuple[str, ...]] = {
    CaseType.WRONG_TRANSFER: (
        "wrong number",
        "wrong recipient",
        "wrong transfer",
        "wrong person",
        "mistakenly sent",
        "mistake transfer",
        "sent by mistake",
        "wrong no",
        "vul number",
        "bhul number",
        "vul no",
        "bhul no",
        "ভুল নাম্বার",
        "ভুল নম্বর",
        "ভুল করে",
        "ভুলে পাঠিয়েছি",
        "ভুলে পাঠিয়েছি",
    ),
    CaseType.PAYMENT_FAILED: (
        "payment failed",
        "transaction failed",
        "failed transaction",
        "balance deducted",
        "balance cut",
        "money cut",
        "payment not done",
        "deducted but failed",
        "failed but balance gone",
        "failed but money deducted",
        "taka kete geche",
        "balance kete geche",
        "kete geche",
        "kete gese",
        "টাকা কাটা গেছে",
        "ব্যালেন্স কাটা গেছে",
        "পেমেন্ট হয়নি",
        "পেমেন্ট হয়নি",
        "লেনদেন ব্যর্থ",
    ),
    CaseType.REFUND_REQUEST: (
        "refund",
        "money back",
        "return money",
        "refund chai",
        "taka ferot",
        "taka ferot chai",
        "টাকা ফেরত",
        "রিফান্ড",
        "ফেরত চাই",
    ),
    CaseType.DUPLICATE_PAYMENT: (
        "duplicate",
        "double charge",
        "charged twice",
        "paid two times",
        "paid twice",
        "twice",
        "duibar",
        "dui bar",
        "দুইবার",
        "ডাবল",
        "দুইবার টাকা কাটা",
        "same payment twice",
    ),
    CaseType.MERCHANT_SETTLEMENT_DELAY: (
        "settlement not received",
        "settlement delay",
        "merchant payment pending",
        "merchant balance missing",
        "merchant settlement",
        "settlement pending",
        "settlement missing",
        "মার্চেন্ট সেটেলমেন্ট",
        "সেটেলমেন্ট পাইনি",
        "সেটেলমেন্ট পেন্ডিং",
    ),
    CaseType.AGENT_CASH_IN_ISSUE: (
        "cash in not reflected",
        "cash-in not reflected",
        "cash in issue",
        "cash-in issue",
        "agent deposit issue",
        "cash in korechi but balance nai",
        "cash in korechi",
        "agent taka dise",
        "agent taka diyeche",
        "agent cash in",
        "ক্যাশ ইন সমস্যা",
        "ক্যাশ ইন",
        "এজেন্ট টাকা",
        "ব্যালেন্স আসে নাই",
    ),
    CaseType.PHISHING_OR_SOCIAL_ENGINEERING: (
        "scam",
        "fake call",
        "fraud call",
        "suspicious sms",
        "suspicious link",
        "phishing",
        "fake bkash",
        "fake bKash",
        "otp chai",
        "pin chai",
        "password chai",
        "asked for otp",
        "asks for otp",
        "asked my otp",
        "asked for pin",
        "asks for pin",
        "asked for password",
        "account unblock",
        "unblock scam",
        "prize scam",
        "cashback scam",
        "লিংক",
        "ওটিপি",
        "পিন",
        "পাসওয়ার্ড",
        "পাসওয়ার্ড",
        "প্রতার",
        "ভুয়া কল",
        "ভুয়া কল",
    ),
}

CASE_PRIORITY = (
    CaseType.PHISHING_OR_SOCIAL_ENGINEERING,
    CaseType.DUPLICATE_PAYMENT,
    CaseType.MERCHANT_SETTLEMENT_DELAY,
    CaseType.AGENT_CASH_IN_ISSUE,
    CaseType.WRONG_TRANSFER,
    CaseType.PAYMENT_FAILED,
    CaseType.REFUND_REQUEST,
)

EXPECTED_TYPES: dict[CaseType, set[str]] = {
    CaseType.WRONG_TRANSFER: {"transfer"},
    CaseType.PAYMENT_FAILED: {"payment", "transfer", "cash_out"},
    CaseType.REFUND_REQUEST: {"refund", "payment", "transfer"},
    CaseType.DUPLICATE_PAYMENT: {"payment"},
    CaseType.MERCHANT_SETTLEMENT_DELAY: {"settlement"},
    CaseType.AGENT_CASH_IN_ISSUE: {"cash_in"},
    CaseType.PHISHING_OR_SOCIAL_ENGINEERING: {"transfer", "payment", "cash_out"},
    CaseType.OTHER: set(),
}

DEPARTMENT_BY_CASE: dict[CaseType, Department] = {
    CaseType.WRONG_TRANSFER: Department.DISPUTE_RESOLUTION,
    CaseType.PAYMENT_FAILED: Department.PAYMENTS_OPS,
    CaseType.REFUND_REQUEST: Department.CUSTOMER_SUPPORT,
    CaseType.DUPLICATE_PAYMENT: Department.PAYMENTS_OPS,
    CaseType.MERCHANT_SETTLEMENT_DELAY: Department.MERCHANT_OPERATIONS,
    CaseType.AGENT_CASH_IN_ISSUE: Department.AGENT_OPERATIONS,
    CaseType.PHISHING_OR_SOCIAL_ENGINEERING: Department.FRAUD_RISK,
    CaseType.OTHER: Department.CUSTOMER_SUPPORT,
}

CASE_LABELS: dict[CaseType, str] = {
    CaseType.WRONG_TRANSFER: "a wrong transfer",
    CaseType.PAYMENT_FAILED: "a failed payment or deducted balance",
    CaseType.REFUND_REQUEST: "a refund request",
    CaseType.DUPLICATE_PAYMENT: "a duplicate payment",
    CaseType.MERCHANT_SETTLEMENT_DELAY: "a merchant settlement delay",
    CaseType.AGENT_CASH_IN_ISSUE: "an agent cash-in issue",
    CaseType.PHISHING_OR_SOCIAL_ENGINEERING: "a possible phishing or social engineering attempt",
    CaseType.OTHER: "a support issue",
}


@dataclass(frozen=True)
class ComplaintFacts:
    text: str
    amounts: list[float]
    transaction_ids: list[str]
    normalized_transaction_ids: set[str]
    phones: list[str]
    entity_ids: list[str]


@dataclass(frozen=True)
class TransactionCandidate:
    transaction: TransactionRecord
    score: float
    reason_codes: list[str]


def analyze_ticket(ticket: TicketRequest) -> AnalysisResponse:
    facts = _extract_facts(ticket.complaint)
    case_type, classification_codes = _classify_case(facts.text)

    duplicate_group = _find_duplicate_group(ticket.transaction_history, facts)
    if case_type == CaseType.DUPLICATE_PAYMENT and duplicate_group:
        relevant_candidate = TransactionCandidate(
            transaction=duplicate_group[0],
            score=8.0,
            reason_codes=["transaction_match", "duplicate_transactions"],
        )
    else:
        relevant_candidate = _find_relevant_transaction(ticket.transaction_history, case_type, facts)

    relevant_transaction = relevant_candidate.transaction if relevant_candidate else None
    evidence_verdict = _determine_evidence_verdict(
        case_type=case_type,
        relevant_transaction=relevant_transaction,
        transactions=ticket.transaction_history,
        facts=facts,
        duplicate_group=duplicate_group,
        candidate_reason_codes=relevant_candidate.reason_codes if relevant_candidate else [],
    )

    amount_for_severity = _amount_for_decision(facts, relevant_transaction, duplicate_group)
    severity = _determine_severity(case_type, amount_for_severity)
    department = _determine_department(case_type, severity, evidence_verdict, facts)
    human_review_required = _requires_human_review(
        case_type=case_type,
        severity=severity,
        evidence_verdict=evidence_verdict,
        facts=facts,
    )

    reason_codes = _build_reason_codes(
        case_type=case_type,
        classification_codes=classification_codes,
        relevant_candidate=relevant_candidate,
        evidence_verdict=evidence_verdict,
        severity=severity,
        duplicate_group=duplicate_group,
    )

    agent_summary = _build_agent_summary(case_type, amount_for_severity, relevant_transaction, evidence_verdict)
    recommended_next_action = _build_recommended_next_action(case_type, relevant_transaction, evidence_verdict)
    customer_reply = _build_customer_reply(case_type, relevant_transaction)
    recommended_next_action, customer_reply = sanitize_response_texts(
        recommended_next_action,
        customer_reply,
    )
    confidence = _calculate_confidence(case_type, relevant_transaction, evidence_verdict, reason_codes)

    return AnalysisResponse(
        ticket_id=ticket.ticket_id,
        relevant_transaction_id=relevant_transaction.transaction_id if relevant_transaction else None,
        evidence_verdict=evidence_verdict,
        case_type=case_type,
        severity=severity,
        department=department,
        agent_summary=agent_summary,
        recommended_next_action=recommended_next_action,
        customer_reply=customer_reply,
        human_review_required=human_review_required,
        confidence=confidence,
        reason_codes=reason_codes,
    )


def _extract_facts(complaint: str) -> ComplaintFacts:
    transaction_ids = extract_transaction_ids(complaint)
    return ComplaintFacts(
        text=normalize_text(complaint),
        amounts=extract_amounts(complaint),
        transaction_ids=transaction_ids,
        normalized_transaction_ids={normalize_identifier(value) for value in transaction_ids},
        phones=extract_phone_numbers(complaint),
        entity_ids=extract_entity_ids(complaint),
    )


def _classify_case(normalized_text: str) -> tuple[CaseType, list[str]]:
    hits: dict[CaseType, list[str]] = {}
    for case_type, keywords in CASE_KEYWORDS.items():
        matches = [keyword for keyword in keywords if normalize_text(keyword) in normalized_text]
        if matches:
            hits[case_type] = matches

    for case_type in CASE_PRIORITY:
        if case_type in hits:
            return case_type, [case_type.value, "keyword_match"]

    return CaseType.OTHER, [CaseType.OTHER.value]


def _enum_value(value: object) -> str:
    return str(getattr(value, "value", value))


def _find_relevant_transaction(
    transactions: list[TransactionRecord],
    case_type: CaseType,
    facts: ComplaintFacts,
) -> TransactionCandidate | None:
    if not transactions:
        return None

    candidates = [_score_transaction(tx, case_type, facts, len(transactions)) for tx in transactions]
    candidates.sort(key=lambda item: item.score, reverse=True)
    best = candidates[0]

    threshold = 3.0
    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        strong_phishing_match = (
            "txn_id_match" in best.reason_codes
            or ("amount_match" in best.reason_codes and "counterparty_match" in best.reason_codes)
        )
        if not strong_phishing_match:
            return None
        threshold = 5.0

    if best.score >= threshold:
        return best
    return None


def _score_transaction(
    transaction: TransactionRecord,
    case_type: CaseType,
    facts: ComplaintFacts,
    history_size: int,
) -> TransactionCandidate:
    score = 0.0
    reason_codes: list[str] = []

    transaction_id_norm = normalize_identifier(transaction.transaction_id)
    if transaction_id_norm in facts.normalized_transaction_ids:
        score += 6.0
        reason_codes.append("txn_id_match")

    if any(amount_matches(amount, transaction.amount) for amount in facts.amounts):
        score += 3.0
        reason_codes.append("amount_match")

    if _counterparty_matches(transaction.counterparty, facts):
        score += 4.0
        reason_codes.append("counterparty_match")

    if _enum_value(transaction.type) in EXPECTED_TYPES.get(case_type, set()):
        score += 2.0
        reason_codes.append("type_match")

    status_score, status_code = _status_score(transaction, case_type)
    if status_score:
        score += status_score
        reason_codes.append(status_code)

    if history_size == 1 and case_type != CaseType.OTHER:
        score += 1.5
        reason_codes.append("single_transaction_fallback")

    if reason_codes:
        reason_codes.insert(0, "transaction_match")

    return TransactionCandidate(transaction=transaction, score=score, reason_codes=_unique(reason_codes))


def _counterparty_matches(counterparty: str, facts: ComplaintFacts) -> bool:
    counterparty_phone = normalize_phone(counterparty)
    if counterparty_phone and counterparty_phone in facts.phones:
        return True

    counterparty_id = normalize_identifier(counterparty)
    if not counterparty_id:
        return False

    for entity_id in facts.entity_ids:
        entity_norm = normalize_identifier(entity_id)
        if entity_norm and (entity_norm == counterparty_id or entity_norm in counterparty_id):
            return True
    return False


def _status_score(transaction: TransactionRecord, case_type: CaseType) -> tuple[float, str]:
    status = _enum_value(transaction.status)
    if case_type == CaseType.WRONG_TRANSFER and status == "completed":
        return 1.0, "status_match"
    if case_type == CaseType.PAYMENT_FAILED and status in {"failed", "pending", "reversed"}:
        return 2.0, "status_match"
    if case_type == CaseType.DUPLICATE_PAYMENT and status in {"completed", "pending"}:
        return 1.0, "status_match"
    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY and status in {"pending", "failed"}:
        return 2.0, "status_match"
    if case_type == CaseType.AGENT_CASH_IN_ISSUE and status in {"pending", "failed", "completed"}:
        return 1.0, "status_match"
    if case_type == CaseType.REFUND_REQUEST and status in {"failed", "reversed", "pending"}:
        return 1.0, "status_match"
    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING and status == "completed":
        return 1.0, "status_match"
    return 0.0, ""


def _find_duplicate_group(
    transactions: list[TransactionRecord],
    facts: ComplaintFacts,
) -> list[TransactionRecord]:
    payment_transactions = [
        tx
        for tx in transactions
        if _enum_value(tx.type) == "payment" and _enum_value(tx.status) in {"completed", "pending"}
    ]

    groups: dict[tuple[float, str], list[TransactionRecord]] = {}
    for tx in payment_transactions:
        if facts.amounts and not any(amount_matches(amount, tx.amount) for amount in facts.amounts):
            continue
        key = (round(float(tx.amount), 2), normalize_identifier(tx.counterparty))
        groups.setdefault(key, []).append(tx)

    for group in groups.values():
        if len(group) >= 2:
            return group
    return []


def _determine_evidence_verdict(
    case_type: CaseType,
    relevant_transaction: TransactionRecord | None,
    transactions: list[TransactionRecord],
    facts: ComplaintFacts,
    duplicate_group: list[TransactionRecord],
    candidate_reason_codes: list[str],
) -> EvidenceVerdict:
    if not transactions:
        return EvidenceVerdict.INSUFFICIENT_DATA

    if case_type == CaseType.DUPLICATE_PAYMENT:
        if duplicate_group:
            return EvidenceVerdict.CONSISTENT
        return EvidenceVerdict.INSUFFICIENT_DATA

    if relevant_transaction is None:
        return EvidenceVerdict.INSUFFICIENT_DATA

    tx_type = _enum_value(relevant_transaction.type)
    status = _enum_value(relevant_transaction.status)

    if case_type == CaseType.WRONG_TRANSFER:
        if tx_type == "transfer" and status == "completed":
            return EvidenceVerdict.CONSISTENT
        if tx_type == "transfer" and status in {"failed", "reversed"}:
            return EvidenceVerdict.INCONSISTENT
        return EvidenceVerdict.INSUFFICIENT_DATA

    if case_type == CaseType.PAYMENT_FAILED:
        if status in {"failed", "pending", "reversed"}:
            return EvidenceVerdict.CONSISTENT
        if status == "completed":
            return EvidenceVerdict.INCONSISTENT
        return EvidenceVerdict.INSUFFICIENT_DATA

    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY:
        if tx_type == "settlement" and status in {"pending", "failed"}:
            return EvidenceVerdict.CONSISTENT
        if tx_type == "settlement" and status == "completed":
            return EvidenceVerdict.INCONSISTENT
        return EvidenceVerdict.INSUFFICIENT_DATA

    if case_type == CaseType.AGENT_CASH_IN_ISSUE:
        if tx_type == "cash_in" and status in {"pending", "failed"}:
            return EvidenceVerdict.CONSISTENT
        return EvidenceVerdict.INSUFFICIENT_DATA

    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        clear_related_transaction = (
            "txn_id_match" in candidate_reason_codes
            or ("amount_match" in candidate_reason_codes and "counterparty_match" in candidate_reason_codes)
        )
        if clear_related_transaction and tx_type in {"transfer", "payment", "cash_out"} and status == "completed":
            return EvidenceVerdict.CONSISTENT
        return EvidenceVerdict.INSUFFICIENT_DATA

    if case_type == CaseType.REFUND_REQUEST:
        if tx_type == "refund" and status in {"completed", "reversed"}:
            return EvidenceVerdict.CONSISTENT
        if status in {"failed", "reversed"}:
            return EvidenceVerdict.CONSISTENT
        return EvidenceVerdict.INSUFFICIENT_DATA

    return EvidenceVerdict.INSUFFICIENT_DATA


def _amount_for_decision(
    facts: ComplaintFacts,
    relevant_transaction: TransactionRecord | None,
    duplicate_group: list[TransactionRecord],
) -> float | None:
    if duplicate_group:
        return max(float(tx.amount) for tx in duplicate_group)
    if relevant_transaction is not None:
        return float(relevant_transaction.amount)
    if facts.amounts:
        return max(facts.amounts)
    return None


def _determine_severity(case_type: CaseType, amount: float | None) -> Severity:
    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        return Severity.CRITICAL

    if case_type == CaseType.OTHER:
        return Severity.LOW

    if amount is not None and amount >= 5000:
        return Severity.HIGH

    if case_type == CaseType.WRONG_TRANSFER:
        return Severity.MEDIUM
    if case_type in {CaseType.PAYMENT_FAILED, CaseType.DUPLICATE_PAYMENT}:
        return Severity.MEDIUM
    if case_type == CaseType.REFUND_REQUEST:
        return Severity.MEDIUM if amount is not None and amount >= 1000 else Severity.LOW
    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY:
        return Severity.MEDIUM
    if case_type == CaseType.AGENT_CASH_IN_ISSUE:
        return Severity.MEDIUM
    return Severity.LOW


def _determine_department(
    case_type: CaseType,
    severity: Severity,
    evidence_verdict: EvidenceVerdict,
    facts: ComplaintFacts,
) -> Department:
    if case_type == CaseType.REFUND_REQUEST:
        contested = any(
            keyword in facts.text
            for keyword in ("dispute", "not mine", "unauthorized", "wrongly charged", "chargeback")
        )
        if severity == Severity.HIGH or evidence_verdict == EvidenceVerdict.INCONSISTENT or contested:
            return Department.DISPUTE_RESOLUTION
    return DEPARTMENT_BY_CASE[case_type]


def _requires_human_review(
    case_type: CaseType,
    severity: Severity,
    evidence_verdict: EvidenceVerdict,
    facts: ComplaintFacts,
) -> bool:
    if case_type in {
        CaseType.WRONG_TRANSFER,
        CaseType.PHISHING_OR_SOCIAL_ENGINEERING,
        CaseType.DUPLICATE_PAYMENT,
        CaseType.MERCHANT_SETTLEMENT_DELAY,
        CaseType.AGENT_CASH_IN_ISSUE,
    }:
        return True
    if severity in {Severity.HIGH, Severity.CRITICAL}:
        return True
    if evidence_verdict in {EvidenceVerdict.INCONSISTENT, EvidenceVerdict.INSUFFICIENT_DATA}:
        return True
    if case_type == CaseType.REFUND_REQUEST and (
        "dispute" in facts.text or "unauthorized" in facts.text or "not mine" in facts.text
    ):
        return True
    return False


def _build_reason_codes(
    case_type: CaseType,
    classification_codes: list[str],
    relevant_candidate: TransactionCandidate | None,
    evidence_verdict: EvidenceVerdict,
    severity: Severity,
    duplicate_group: list[TransactionRecord],
) -> list[str]:
    codes: list[str] = [case_type.value]
    codes.extend(code for code in classification_codes if code != case_type.value)
    if relevant_candidate:
        codes.extend(relevant_candidate.reason_codes)
    if duplicate_group:
        codes.append("duplicate_transactions")
    codes.append(evidence_verdict.value)
    if severity in {Severity.HIGH, Severity.CRITICAL}:
        codes.append(f"{severity.value}_severity")
    return _unique(codes)


def _build_agent_summary(
    case_type: CaseType,
    amount: float | None,
    relevant_transaction: TransactionRecord | None,
    evidence_verdict: EvidenceVerdict,
) -> str:
    amount_part = f" of {_format_amount(amount)} BDT" if amount is not None else ""
    transaction_part = (
        f" linked to {relevant_transaction.transaction_id}"
        if relevant_transaction is not None
        else ""
    )
    evidence_text = evidence_verdict.value.replace("_", " ")
    return (
        f"Customer reports {CASE_LABELS[case_type]}{amount_part}{transaction_part}. "
        f"Evidence is {evidence_text} based on the provided transaction history."
    )


def _build_recommended_next_action(
    case_type: CaseType,
    relevant_transaction: TransactionRecord | None,
    evidence_verdict: EvidenceVerdict,
) -> str:
    tx_ref = relevant_transaction.transaction_id if relevant_transaction else "the reported transaction"

    if case_type == CaseType.WRONG_TRANSFER:
        return f"Verify {tx_ref} details through official support records and escalate for human review."
    if case_type == CaseType.PAYMENT_FAILED:
        if evidence_verdict == EvidenceVerdict.INCONSISTENT:
            return f"Review {tx_ref} against processor and ledger records before responding because the provided history does not confirm a failed payment."
        return f"Check processor status and ledger state for {tx_ref}, then process any eligible action after verification."
    if case_type == CaseType.DUPLICATE_PAYMENT:
        return "Compare the duplicate payment records, verify merchant or counterparty state, and escalate for correction if confirmed after review."
    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY:
        return "Check settlement batch, merchant ledger, and pending status, then escalate to merchant operations for reconciliation."
    if case_type == CaseType.AGENT_CASH_IN_ISSUE:
        return "Check agent ledger, cash-in record, and wallet posting status, then escalate to agent operations for reconciliation."
    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        return "Route to fraud risk, review account activity and related transactions, and advise the customer to use only official support channels."
    if case_type == CaseType.REFUND_REQUEST:
        return "Review the original transaction and refund eligibility through official records before taking action."
    return "Collect missing details through official support records and route the case to customer support."


def _build_customer_reply(case_type: CaseType, relevant_transaction: TransactionRecord | None) -> str:
    tx_part = f" about transaction {relevant_transaction.transaction_id}" if relevant_transaction else ""

    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        return (
            "We have noted your security concern. Please use only official support "
            "channels and avoid sharing sensitive credentials with anyone."
        )
    if case_type == CaseType.REFUND_REQUEST:
        return (
            "We have noted your refund-related concern. Any eligible action will be "
            "processed after proper verification through official channels."
        )
    return (
        f"We have noted your concern{tx_part}. Our support team will review it "
        "through official channels."
    )


def _calculate_confidence(
    case_type: CaseType,
    relevant_transaction: TransactionRecord | None,
    evidence_verdict: EvidenceVerdict,
    reason_codes: list[str],
) -> float:
    confidence = 0.45 if case_type == CaseType.OTHER else 0.72
    if "keyword_match" in reason_codes:
        confidence += 0.05
    if relevant_transaction is not None:
        confidence += 0.1
    if evidence_verdict == EvidenceVerdict.CONSISTENT:
        confidence += 0.1
    elif evidence_verdict == EvidenceVerdict.INCONSISTENT:
        confidence -= 0.08
    else:
        confidence -= 0.1
    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        confidence += 0.05
    return round(max(0.0, min(confidence, 0.95)), 2)


def _format_amount(amount: float) -> str:
    if float(amount).is_integer():
        return str(int(amount))
    return f"{amount:.2f}"


def _unique(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    unique_values: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            unique_values.append(value)
    return unique_values
