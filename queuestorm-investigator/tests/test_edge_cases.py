from fastapi.testclient import TestClient

from app.main import app


def test_empty_complaint_returns_422() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/analyze-ticket",
            json={"ticket_id": "TKT-EMPTY", "complaint": "   ", "transaction_history": []},
        )

    assert response.status_code == 422
    assert response.json() == {"detail": "Complaint cannot be empty."}


def test_missing_ticket_id_returns_safe_validation_error() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/analyze-ticket",
            json={"complaint": "Payment failed but money cut.", "transaction_history": []},
        )

    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid request body."}


def test_no_transaction_history_returns_null_and_insufficient_data() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/analyze-ticket",
            json={
                "ticket_id": "TKT-NO-HISTORY",
                "complaint": "I sent 5000 taka to a wrong number.",
                "transaction_history": [],
            },
        )
    data = response.json()

    assert response.status_code == 200
    assert data["case_type"] == "wrong_transfer"
    assert data["relevant_transaction_id"] is None
    assert data["evidence_verdict"] == "insufficient_data"


def test_malformed_json_returns_400() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/analyze-ticket",
            content='{"ticket_id": "TKT-BAD", "complaint": ',
            headers={"content-type": "application/json"},
        )

    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid request body."}


def test_bangla_wrong_number_and_bengali_digits_are_supported() -> None:
    bangla_complaint = (
        "\u0986\u09ae\u09bf \u09ad\u09c1\u09b2 \u09a8\u09be\u09ae\u09cd\u09ac\u09be\u09b0\u09c7 "
        "\u09eb\u09e6\u09e6\u09e6 \u099f\u09be\u0995\u09be "
        "\u09aa\u09be\u09a0\u09bf\u09df\u09c7\u099b\u09bf "
        "\u09e6\u09e7\u09ed\u09e7\u09ef\u09ee\u09ed\u09ec\u09eb\u09ea\u09e9"
    )
    with TestClient(app) as client:
        response = client.post(
            "/analyze-ticket",
            json={
                "ticket_id": "TKT-BN-1",
                "complaint": bangla_complaint,
                "language": "bn",
                "transaction_history": [
                    {
                        "transaction_id": "TXN-BN-1",
                        "timestamp": "2026-04-14T14:08:22Z",
                        "type": "transfer",
                        "amount": 5000,
                        "counterparty": "01719876543",
                        "status": "completed",
                    }
                ],
            },
        )
    data = response.json()

    assert response.status_code == 200
    assert data["case_type"] == "wrong_transfer"
    assert data["evidence_verdict"] == "consistent"
    assert data["relevant_transaction_id"] == "TXN-BN-1"
