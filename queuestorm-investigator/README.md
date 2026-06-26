# QueueStorm Investigator

QueueStorm Investigator is a FastAPI backend for the SUST CSE Carnival 2026 Codex Community Hackathon problem. It analyzes digital finance support tickets, compares the complaint against provided transaction evidence, assigns an operational route, and returns safe support-facing and customer-facing messages.

The project is API-only. It does not include a frontend and does not call any external AI, LLM, fraud, banking, or payment APIs.

## Live API

```txt
https://hackathon-rouge-nu.vercel.app
```

Health check:

```txt
https://hackathon-rouge-nu.vercel.app/health
```

Interactive API docs:

```txt
https://hackathon-rouge-nu.vercel.app/docs
```

For hackathon submission, submit the base URL only:

```txt
https://hackathon-rouge-nu.vercel.app
```

## Features

- Classifies complaint type from English, Bangla, and Banglish-style text.
- Matches ticket evidence against transaction history.
- Produces a fixed JSON response schema for automated evaluation.
- Routes cases to the appropriate support department.
- Flags tickets that require human review.
- Applies safety checks to avoid credential requests and refund/reversal guarantees.
- Runs fully locally with deterministic rule-based logic.

## Tech Stack

- Python 3.12
- FastAPI
- Pydantic
- Uvicorn
- Pytest
- httpx / FastAPI TestClient

## Project Structure

```txt
app/
  __init__.py
  main.py
  index.py
  models.py
  analyzer.py
  safety.py
  utils.py

tests/
requirements.txt
README.md
.python-version
sample_output.json
Dockerfile
.env.example
```

## API Endpoints

### GET /health

Returns exactly:

```json
{
  "status": "ok"
}
```

### POST /analyze-ticket

Accepts one complaint ticket and returns one analysis object.

Request example:

```json
{
  "ticket_id": "TKT-001",
  "complaint": "I sent 5000 taka to the wrong number",
  "language": "en",
  "channel": "in_app_chat",
  "user_type": "customer",
  "transaction_history": [
    {
      "transaction_id": "TXN-9101",
      "timestamp": "2026-04-14T14:08:22Z",
      "type": "transfer",
      "amount": 5000,
      "counterparty": "+8801719876543",
      "status": "completed"
    }
  ]
}
```

Response shape:

```json
{
  "ticket_id": "TKT-001",
  "relevant_transaction_id": "TXN-9101",
  "evidence_verdict": "consistent",
  "case_type": "wrong_transfer",
  "severity": "high",
  "department": "dispute_resolution",
  "agent_summary": "Customer reports a wrong transfer of 5000 BDT linked to TXN-9101. Evidence is consistent based on the provided transaction history.",
  "recommended_next_action": "Verify TXN-9101 details through official support records and escalate for human review.",
  "customer_reply": "We have noted your concern about transaction TXN-9101. Our support team will review it through official channels.",
  "human_review_required": true,
  "confidence": 0.95,
  "reason_codes": [
    "wrong_transfer",
    "keyword_match",
    "transaction_match",
    "amount_match",
    "consistent",
    "high_severity"
  ]
}
```

## Required Enum Values

`evidence_verdict`:

```txt
consistent
inconsistent
insufficient_data
```

`case_type`:

```txt
wrong_transfer
payment_failed
refund_request
duplicate_payment
merchant_settlement_delay
agent_cash_in_issue
phishing_or_social_engineering
other
```

`severity`:

```txt
low
medium
high
critical
```

`department`:

```txt
customer_support
dispute_resolution
payments_ops
merchant_operations
agent_operations
fraud_risk
```

## Setup

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run Locally

```bash
uvicorn app.main:app --reload
```

Then open:

```txt
http://127.0.0.1:8000/health
http://127.0.0.1:8000/docs
```

Alternative run command:

```bash
sh run.sh
```

## Run Tests

```bash
pytest
```

Expected result:

```txt
15 passed
```

## Curl Examples

Use the deployed API:

```bash
export BASE_URL="https://hackathon-rouge-nu.vercel.app"
```

For local testing, use:

```bash
export BASE_URL="http://127.0.0.1:8000"
```

Health check:

```bash
curl "$BASE_URL/health"
```

Analyze ticket:

```bash
curl -X POST "$BASE_URL/analyze-ticket" \
  -H "Content-Type: application/json" \
  -d '{
    "ticket_id": "TKT-001",
    "complaint": "I sent 5000 taka to the wrong number",
    "language": "en",
    "channel": "in_app_chat",
    "user_type": "customer",
    "transaction_history": [
      {
        "transaction_id": "TXN-9101",
        "timestamp": "2026-04-14T14:08:22Z",
        "type": "transfer",
        "amount": 5000,
        "counterparty": "+8801719876543",
        "status": "completed"
      }
    ]
  }'
```

## Vercel Deployment

The Vercel entrypoint is:

```python
from app.main import app
```

in:

```txt
app/index.py
```

Commit and push:

```bash
git add .
git commit -m "Prepare FastAPI backend for Vercel"
git push
```

Vercel dashboard settings:

- Add New Project
- Import the GitHub repository
- Root Directory: `queuestorm-investigator` if the repository contains this project inside a parent folder
- Framework Preset: `Other`
- Install Command: `pip install -r requirements.txt`
- Build Command: leave empty
- Output Directory: leave empty
- Deploy

After deployment, test:

```txt
https://YOUR-VERCEL-URL.vercel.app/health
https://YOUR-VERCEL-URL.vercel.app/docs
```

Expected health response:

```json
{"status":"ok"}
```

## Docker

Build:

```bash
docker build -t queuestorm-investigator .
```

Run:

```bash
docker run --rm -p 8000:8000 -e PORT=8000 queuestorm-investigator
```

## AI and Model Usage

This project does not use a hosted AI model or external LLM. The analyzer is a deterministic rule-based system implemented in Python.

Model approach:

- Keyword and pattern matching for complaint classification.
- Lightweight extraction of amounts, transaction IDs, phone numbers, merchant identifiers, and agent identifiers.
- Transaction scoring based on complaint evidence and transaction history.
- Fixed enum outputs to satisfy automated judging.
- Deterministic summaries, next actions, and customer replies.

Reason for this approach:

- No API key or paid service is required.
- Responses are stable and reproducible.
- The output schema remains predictable for hidden tests.
- Latency is low because all logic runs inside the FastAPI app.

## Evidence Reasoning

The analyzer compares the complaint with `transaction_history` using signals such as:

- Mentioned amount, such as `5000 taka`, `BDT 5000`, or `5,000`.
- Mentioned transaction ID, such as `TXN-9101`.
- Mentioned Bangladesh phone number, such as `+8801719876543` or `01719876543`.
- Complaint type, such as wrong transfer, failed payment, refund request, duplicate payment, merchant settlement delay, agent cash-in issue, or phishing risk.
- Transaction type and status, such as `transfer`, `payment`, `cash_in`, `settlement`, `completed`, `failed`, `pending`, or `reversed`.

Evidence verdict behavior:

- `consistent`: the complaint aligns with the provided transaction evidence.
- `inconsistent`: the provided evidence conflicts with the complaint.
- `insufficient_data`: the app cannot confidently verify or contradict the complaint from the provided data.

## Safety Logic

The service is designed for support triage, not automatic financial action.

Safety rules:

- Never ask customers for PINs, OTPs, passwords, CVVs, or full secret credentials.
- Never guarantee refunds, reversals, recoveries, chargebacks, or account unblocks.
- Recommend verification through official support records before action.
- Escalate sensitive, high-severity, inconsistent, or insufficient-data cases for human review.
- Treat phishing and social engineering complaints as fraud-risk cases.

Before returning a response, the safety layer checks `recommended_next_action` and `customer_reply`. If unsafe phrasing is detected, it replaces the message with safer wording.

## Limitations

- The analyzer is deterministic and keyword-driven, so unusual wording may be classified as `other`.
- It cannot verify real financial truth outside the submitted `transaction_history`.
- It does not connect to bank ledgers, payment processors, fraud systems, or customer databases.
- Bangla and Banglish support covers common complaint patterns, not every spelling, dialect, or mixed-language phrase.
- Confidence is a rule-based estimate, not a statistical model probability.
- Human review is still required for sensitive disputes, fraud risk, high-value cases, and unclear evidence.

## Environment Variables

No environment variables or API keys are required for the default deterministic analyzer.

The included `.env.example` is only a placeholder for platforms or future integrations.
