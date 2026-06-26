# QueueStorm Investigator

QueueStorm Investigator is a FastAPI backend for the SUST CSE Carnival 2026 Codex Community Hackathon problem. It acts as a deterministic support copilot for digital finance complaints by classifying complaint type, matching evidence against transaction history, assigning operational routing, and producing safe agent/customer messages.

The service is API-only. It does not require a frontend or any external LLM/API dependency by default.

## Tech Stack

- Python 3.11+
- FastAPI
- Pydantic
- Uvicorn
- Pytest
- httpx / FastAPI TestClient

## API Endpoints

### GET /health

Returns:

```json
{
  "status": "ok"
}
```

### POST /analyze-ticket

Accepts one complaint ticket and returns a fixed JSON analysis shape.

Request example:

```json
{
  "ticket_id": "TKT-001",
  "complaint": "I sent 5000 taka to a wrong number around 2pm today...",
  "language": "en",
  "channel": "in_app_chat",
  "user_type": "customer",
  "campaign_context": "boishakh_bonanza_day_1",
  "transaction_history": [
    {
      "transaction_id": "TXN-9101",
      "timestamp": "2026-04-14T14:08:22Z",
      "type": "transfer",
      "amount": 5000,
      "counterparty": "+8801719876543",
      "status": "completed"
    }
  ],
  "metadata": {}
}
```

Response example:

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
  "reason_codes": ["wrong_transfer", "keyword_match", "transaction_match", "amount_match", "counterparty_match", "type_match", "status_match", "single_transaction_fallback", "consistent", "high_severity"]
}
```

## Setup

```bash
python -m venv .venv
. .venv/bin/activate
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
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Or:

```bash
sh run.sh
```

## Test

```bash
pytest
```

## Vercel Deployment

Commit and push the deployment files:

```bash
git add .
git commit -m "Prepare FastAPI backend for Vercel"
git push
```

Then deploy from the Vercel dashboard:

- Go to Vercel dashboard
- Add New Project
- Import the GitHub repo
- Framework Preset: Other
- Install Command: `pip install -r requirements.txt`
- Build Command: leave empty
- Output Directory: leave empty
- Deploy

After deployment, test:

```txt
https://YOUR-VERCEL-URL.vercel.app/health
```

Expected:

```json
{"status":"ok"}
```

The hackathon submission URL should be the base URL only:

```txt
https://YOUR-VERCEL-URL.vercel.app
```

Do not submit `/docs` as the hackathon URL.

## Curl Examples

Health:

```bash
curl https://YOUR-VERCEL-URL.vercel.app/health
```

Analyze ticket:

```bash
curl -X POST "https://YOUR-VERCEL-URL.vercel.app/analyze-ticket" \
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

## Docker

Build:

```bash
docker build -t queuestorm-investigator .
```

Run:

```bash
docker run --rm -p 8000:8000 -e PORT=8000 queuestorm-investigator
```

## Deployment Notes

Render, Railway, Fly.io, and EC2 can run this as a normal Python web service.

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- No secret keys are required for the default deterministic analyzer.
- Keep `PORT` configurable because most platforms inject it at runtime.

For EC2, install Python 3.11+, install requirements, open the selected port in the security group, and run the Uvicorn command behind a process manager or reverse proxy.

## AI Approach

The model is a rule-based deterministic investigator, not an external LLM. It uses multilingual keyword and pattern matching for English, Bangla, and Banglish, then compares extracted facts against transaction history.

### MODELS

- Model used: Rule-based deterministic analyzer
- Runs locally inside FastAPI service
- Reason chosen: reliable schema, low latency, no API cost, safer for hackathon hidden tests

## Evidence Reasoning

The analyzer extracts:

- Amounts such as `5000 taka`, `BDT 5000`, `৳5000`, `5,000`, and Bangla digits.
- Transaction IDs such as `TXN-9101`.
- Bangladesh phone numbers such as `+8801719876543` and `01719876543`.
- Merchant and agent identifiers when present.

It scores each transaction using amount match, transaction ID match, counterparty match, expected transaction type, status evidence, and single-transaction fallback. The evidence verdict is one of:

- `consistent`
- `inconsistent`
- `insufficient_data`

Examples:

- Wrong transfer plus matching completed transfer: `consistent`
- Payment failed plus completed payment: `inconsistent`
- Duplicate payment with only one matching payment: `insufficient_data`
- No transaction history: `insufficient_data`

## Safety Logic

The service never asks customers to share sensitive credentials and never promises guaranteed refunds, reversals, recoveries, or account unblocks.

Before returning a response, the safety sanitizer scans `recommended_next_action` and `customer_reply`. If unsafe wording is detected, it replaces the text with safe generic wording.

Safe response style:

- Official support channels only
- Verification before any eligible action
- No credential requests
- No guaranteed recovery promises

## Known Limitations

- The analyzer is deterministic and keyword-driven, so unusual phrasing can be classified as `other`.
- It cannot verify bank/payment processor truth beyond the provided `transaction_history`.
- Bangla and Banglish support covers common complaint phrases, not every dialect or spelling.
- It does not call external fraud systems, account ledgers, or LLM APIs by default.
