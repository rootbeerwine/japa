# QBO Expense Accrual App (Internal MVP)

This app watches **expense-side** QuickBooks Online transactions and auto-posts Journal Entries when a line description includes:

- `for the period YYYY-MM-DD - YYYY-MM-DD`
- `for the period MM/DD/YYYY - MM/DD/YYYY`

Supported source types right now:
- Bill
- Expense (Purchase)
- Check (Purchase)

Not supported yet:
- Invoices
- Deposits

## What it does

For each line containing the strict trigger phrase:
1. Validates date range is full months (start = 1st day, end = last day).
2. Creates one reclass JE on source TxnDate:
   - Dr Prepaid Expenses
   - Cr Original expense account
3. Creates monthly recognition JEs on each month-end in range:
   - Dr Original expense account
   - Cr Prepaid Expenses
4. Uses equal-per-month with penny true-up in final month.
5. On edits, reverses prior generated JEs and regenerates.
6. Handles duplicate webhook deliveries using deterministic schedule hash + DB uniqueness.

## Internal app pages (inside QBO)

- `/dashboard` — last 100 accrual runs (Applied / Needs review / Failed style statuses)
- `/settings` — prepaid account name override and auto-create toggle

## Intuit Developer setup (sandbox first)

1. Create a QuickBooks Online app in Intuit Developer.
2. Add OAuth Redirect URI:
   - `https://<your-ngrok-domain>/auth/callback`
3. Add webhook endpoint:
   - `https://<your-ngrok-domain>/webhooks`
4. Save these values for `.env`:
   - Client ID
   - Client Secret
   - Webhook verifier token

## Environment variables

Copy and fill:

```bash
cp .env.example .env
```

Required:
- `INTUIT_CLIENT_ID`
- `INTUIT_CLIENT_SECRET`
- `INTUIT_WEBHOOK_VERIFIER_TOKEN`
- `ENCRYPTION_KEY` (Fernet key)

Default local dev values (already set in `.env.example`):
- `DATABASE_URL=sqlite:///./qbo_accrual.db`
- `QUEUE_MODE=inline`
- `REDIS_URL=` (left blank)

Generate encryption key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Local run (No Postgres/Redis required)

This project now runs in a simple local mode using:
- SQLite file database (`qbo_accrual.db`)
- Inline job processing (no Redis worker)

Install dependencies:

```bash
pip install .
```

Run migrations:

```bash
alembic upgrade head
```

Start the app:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Start OAuth connect flow:
- Open `http://localhost:8000/auth/start`
- Finish consent in QBO sandbox

## Optional production-like local run (Docker + Postgres + Redis)

If you do have Docker and want queue workers, you can still run:

```bash
docker compose up --build
docker compose exec app alembic upgrade head
```

## Ngrok for OAuth + webhooks

1. Run app locally (`docker compose up`).
   - or `uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload` if using no-Docker mode
2. In a second terminal:
   ```bash
   ngrok http 8000
   ```
3. Use ngrok HTTPS URL in Intuit app settings for redirect/webhook.
4. Set matching `INTUIT_REDIRECT_URI` in `.env`.

## Install app into QBO sandbox

From Intuit Developer dashboard, install/connect your app to one sandbox company. After consent, company tokens are stored in `companies` table.

## End-to-end test steps

1. Create an Expense, Check, or Bill in QBO.
2. On one line Description, enter:
   - `for the period 2026-01-01 - 2026-03-31`
3. Save transaction.
4. Verify dashboard row becomes `Applied` and JEs are listed.

Invalid example (should be Needs review):
- `for the period 2026-01-15 - 2026-03-31` (partial month)

## Troubleshooting

- **OAuth callback error**: ensure redirect URI in Intuit exactly matches `.env`.
- **Webhook unauthorized**: verify `INTUIT_WEBHOOK_VERIFIER_TOKEN` and Intuit signature header.
- **No JEs created**: check dashboard `Needs review` reason (partial months, invalid amount/account, missing prepaid account).
- **Rate limiting**: worker retries/backoff can be extended in queue settings; keep webhook endpoint fast and asynchronous.
- **Permissions**: ensure QBO app has accounting scopes and sandbox user can post Journal Entries.

## Security notes

- Tokens are encrypted at rest using Fernet (`cryptography`).
- Avoid logging full transaction payloads in production.
- Keep `ENCRYPTION_KEY` in a secret manager in non-local environments.

## MVP acceptance checklist

- [ ] Create Expense/Check/Bill with trigger line => reclass + recognition JEs created correctly.
- [ ] Edit line amount/account/period => old JEs reversed and new JEs posted.
- [ ] Remove trigger from previously accrued line => prior JEs reversed, no recreation.
- [ ] Partial-month range => Needs review, no JEs created.
- [ ] Duplicate webhook delivery => no duplicate active JE set.
