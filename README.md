# creating-virtualcard

A deliberately small Mastercard Processing Core integration exercise focused on
state, ambiguity, and independent verification.

## Human-authored proof

The first commits in this repository preserve the author's original orchestration
reasoning, provider boundary, data-contract boundary, and invariant tests before
machine completion.

## Safety / correctness contract

- Provider timeout or connection loss is `UNKNOWN`, not `FAILED`.
- `UNKNOWN` is never automatically retried.
- A successful POST response means `PROVISIONED`, not independently `VERIFIED`.
- A separate provider-side status lookup is required to reach `VERIFIED`.
- Credentials and signing keys are environment-only and gitignored.
- The exact Processing Core endpoints/payload are copied from Mastercard's live
  project documentation; this repo intentionally does not guess them.

## Setup

```bash
python -m venv .venv
# activate it
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env` from your Mastercard Developers sandbox project and replace
`order_payload.example.json` with the exact documented sandbox payload.

Mastercard's official Python signer expects a Developer Portal consumer key and
the private `.p12` signing key associated with the project.

## Local proof

```bash
pytest -q
```

## First sandbox card

After the exact endpoint and request contract are copied from the portal, call:

```python
import json
from main import handle_cmd

payload = json.load(open("order_payload.json"))
print(handle_cmd("first-card-001", "order_virtual_card", payload))
print(handle_cmd("first-card-001", "get_card_status"))
```

Do not interpret a timeout as rejection and do not submit a second order while
the first request remains `UNKNOWN`; query provider state first.
