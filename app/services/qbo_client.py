from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Company
from app.security import decrypt_value, encrypt_value


class QBOClient:
    def __init__(self, db: Session, company: Company):
        self.db = db
        self.company = company
        self.base_url = (
            "https://sandbox-quickbooks.api.intuit.com"
            if settings.intuit_environment == "sandbox"
            else "https://quickbooks.api.intuit.com"
        )

    def _auth_headers(self) -> dict[str, str]:
        access_token = decrypt_value(self.company.access_token_encrypted)
        return {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}

    def refresh_tokens_if_needed(self) -> None:
        if self.company.token_expires_at and self.company.token_expires_at > datetime.now(timezone.utc) + timedelta(minutes=2):
            return
        refresh_token = decrypt_value(self.company.refresh_token_encrypted)
        token_url = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
        resp = httpx.post(
            token_url,
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            auth=(settings.intuit_client_id, settings.intuit_client_secret),
            timeout=30,
        )
        resp.raise_for_status()
        token_data = resp.json()
        self.company.access_token_encrypted = encrypt_value(token_data["access_token"])
        self.company.refresh_token_encrypted = encrypt_value(token_data["refresh_token"])
        self.company.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(token_data.get("expires_in", 3600)))
        self.db.add(self.company)
        self.db.commit()

    def get_bill(self, txn_id: str) -> dict[str, Any]:
        self.refresh_tokens_if_needed()
        url = f"{self.base_url}/v3/company/{self.company.realm_id}/bill/{txn_id}"
        return httpx.get(url, headers=self._auth_headers(), timeout=30).json()

    def get_purchase(self, txn_id: str) -> dict[str, Any]:
        self.refresh_tokens_if_needed()
        url = f"{self.base_url}/v3/company/{self.company.realm_id}/purchase/{txn_id}"
        return httpx.get(url, headers=self._auth_headers(), timeout=30).json()

    def create_journal_entry(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.refresh_tokens_if_needed()
        url = f"{self.base_url}/v3/company/{self.company.realm_id}/journalentry"
        # TODO: verify sparse/update flags for JournalEntry creation in latest API docs:
        # https://developer.intuit.com/app/developer/qbo/docs/api/accounting/all-entities/journalentry#create-a-journalentry
        response = httpx.post(url, headers=self._auth_headers(), json=payload, timeout=30)
        response.raise_for_status()
        return response.json()

    def query_account_by_name(self, name: str) -> dict[str, Any] | None:
        self.refresh_tokens_if_needed()
        query = f"select * from Account where Name = '{name}'"
        url = f"{self.base_url}/v3/company/{self.company.realm_id}/query"
        # TODO: verify query escaping requirements from docs:
        # https://developer.intuit.com/app/developer/qbo/docs/learn/explore-the-quickbooks-online-api/data-queries
        resp = httpx.get(url, headers=self._auth_headers(), params={"query": query}, timeout=30)
        resp.raise_for_status()
        accounts = resp.json().get("QueryResponse", {}).get("Account", [])
        return accounts[0] if accounts else None

    def create_prepaid_account(self, name: str) -> dict[str, Any]:
        self.refresh_tokens_if_needed()
        url = f"{self.base_url}/v3/company/{self.company.realm_id}/account"
        payload = {"Name": name, "AccountType": "Other Current Asset", "AccountSubType": "PrepaidExpenses"}
        # TODO: confirm AccountSubType enum for all realms/docs:
        # https://developer.intuit.com/app/developer/qbo/docs/api/accounting/all-entities/account#create-an-account
        resp = httpx.post(url, headers=self._auth_headers(), json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()
