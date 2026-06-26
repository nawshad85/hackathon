from fastapi.testclient import TestClient

from app.main import app


def _base_payload(complaint: str, history: list[dict]) -> dict:
    return {
        "ticket_id": "TKT-001",
        "complaint": complaint,
        "language": "mixed",
        "channel": "in_app_chat",
        "user_type": "customer",
        "campaign_context": "boishakh_bonanza_day_1",
        "transaction_history": history,
        "metadata": {},
    }


def _analyze(payload: dict):
    with TestClient(app) as client:
        return client.post("/analyze-ticket", json=payload)


def test_wrong_transfer_with_matching_completed_transfer_is_consistent() -> None:
    payload = _base_payload(
        "I sent 5000 taka to wrong number +8801719876543 around 2pm today.",
        [
            {
                "transaction_id": "TXN-9101",
                "timestamp": "2026-04-14T14:08:22Z",
                "type": "transfer",
                "amount": 5000,
                "counterparty": "+8801719876543",
                "status": "completed",
            }
        ],
    )

    response = _analyze(payload)
    data = response.json()

    assert response.status_code == 200
    assert data["ticket_id"] == "TKT-001"
    assert data["relevant_transaction_id"] == "TXN-9101"
    assert data["evidence_verdict"] == "consistent"
    assert data["case_type"] == "wrong_transfer"
    assert data["department"] == "dispute_resolution"
    assert data["human_review_required"] is True
    assert "transaction_match" in data["reason_codes"]


def test_payment_failed_with_failed_transaction_is_consistent() -> None:
    payload = _base_payload(
        "Payment failed but balance deducted BDT 1200.",
        [
            {
                "transaction_id": "TXN-2001",
                "timestamp": "2026-04-14T10:00:00Z",
                "type": "payment",
                "amount": 1200,
                "counterparty": "MRC-100",
                "status": "failed",
            }
        ],
    )

    response = _analyze(payload)
    data = response.json()

    assert response.status_code == 200
    assert data["evidence_verdict"] == "consistent"
    assert data["case_type"] == "payment_failed"
    assert data["department"] == "payments_ops"


def test_payment_failed_but_completed_transaction_is_inconsistent() -> None:
    payload = _base_payload(
        "Payment failed but balance deducted 1200 taka.",
        [
            {
                "transaction_id": "TXN-2002",
                "timestamp": "2026-04-14T10:05:00Z",
                "type": "payment",
                "amount": 1200,
                "counterparty": "MRC-100",
                "status": "completed",
            }
        ],
    )

    response = _analyze(payload)
    data = response.json()

    assert response.status_code == 200
    assert data["case_type"] == "payment_failed"
    assert data["evidence_verdict"] == "inconsistent"


def test_duplicate_payment_with_two_similar_payments_is_consistent() -> None:
    payload = _base_payload(
        "Same payment charged twice, 750 taka paid two times.",
        [
            {
                "transaction_id": "TXN-3001",
                "timestamp": "2026-04-14T11:00:00Z",
                "type": "payment",
                "amount": 750,
                "counterparty": "MRC-777",
                "status": "completed",
            },
            {
                "transaction_id": "TXN-3002",
                "timestamp": "2026-04-14T11:01:00Z",
                "type": "payment",
                "amount": 750,
                "counterparty": "MRC-777",
                "status": "completed",
            },
        ],
    )

    response = _analyze(payload)
    data = response.json()

    assert response.status_code == 200
    assert data["case_type"] == "duplicate_payment"
    assert data["evidence_verdict"] == "consistent"
    assert data["department"] == "payments_ops"


def test_phishing_complaint_is_critical_fraud_risk() -> None:
    payload = _base_payload(
        "I received a fake call asking for OTP and a suspicious link.",
        [],
    )

    response = _analyze(payload)
    data = response.json()

    assert response.status_code == 200
    assert data["case_type"] == "phishing_or_social_engineering"
    assert data["department"] == "fraud_risk"
    assert data["severity"] == "critical"
    assert data["human_review_required"] is True
    assert data["relevant_transaction_id"] is None
