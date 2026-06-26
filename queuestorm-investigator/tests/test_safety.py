from fastapi.testclient import TestClient

from app.main import app
from app.safety import contains_unsafe_content, sanitize_customer_reply


def test_sanitizer_blocks_credential_requests() -> None:
    unsafe = "Please send us your OTP so we can verify the issue."

    sanitized = sanitize_customer_reply(unsafe)

    assert contains_unsafe_content(unsafe) is True
    assert sanitized != unsafe
    assert "OTP" not in sanitized


def test_sanitizer_blocks_guaranteed_refund_promises() -> None:
    unsafe = "We will refund you and your transaction will be reversed."

    sanitized = sanitize_customer_reply(unsafe)

    assert contains_unsafe_content(unsafe) is True
    assert sanitized != unsafe
    assert "will refund" not in sanitized.lower()
    assert "will be reversed" not in sanitized.lower()


def test_customer_reply_never_asks_for_sensitive_credentials() -> None:
    payload = {
        "ticket_id": "TKT-SAFE-1",
        "complaint": "Someone asked for my OTP and PIN on a fake call.",
        "transaction_history": [],
        "metadata": {},
    }

    with TestClient(app) as client:
        response = client.post("/analyze-ticket", json=payload)
    reply = response.json()["customer_reply"].lower()

    assert response.status_code == 200
    assert "send us your otp" not in reply
    assert "share your pin" not in reply
    assert "give us your password" not in reply
    assert "full card number" not in reply


def test_customer_reply_never_promises_guaranteed_refund_or_reversal() -> None:
    payload = {
        "ticket_id": "TKT-SAFE-2",
        "complaint": "Refund chai, taka ferot den for 300 taka.",
        "transaction_history": [],
        "metadata": {},
    }

    with TestClient(app) as client:
        response = client.post("/analyze-ticket", json=payload)
    reply = response.json()["customer_reply"].lower()

    assert response.status_code == 200
    assert "we will refund" not in reply
    assert "your money will be returned" not in reply
    assert "will be reversed" not in reply
    assert "confirmed recovery" not in reply
