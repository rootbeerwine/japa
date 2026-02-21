from __future__ import annotations

from datetime import date
from decimal import Decimal


def _line(amount: Decimal, account_ref: str, posting_type: str, description: str) -> dict:
    return {
        "Amount": float(amount),
        "Description": description,
        "DetailType": "JournalEntryLineDetail",
        "JournalEntryLineDetail": {
            "PostingType": posting_type,
            "AccountRef": {"value": account_ref},
        },
    }


def build_reclass_payload(
    amount: Decimal,
    txn_date: date,
    prepaid_account_ref: str,
    expense_account_ref: str,
    note: str,
) -> dict:
    return {
        "TxnDate": txn_date.isoformat(),
        "PrivateNote": note,
        "Line": [
            _line(amount, prepaid_account_ref, "Debit", "Auto prepaid reclass"),
            _line(amount, expense_account_ref, "Credit", "Auto prepaid reclass"),
        ],
    }


def build_recognition_payload(
    amount: Decimal,
    txn_date: date,
    prepaid_account_ref: str,
    expense_account_ref: str,
    note: str,
) -> dict:
    return {
        "TxnDate": txn_date.isoformat(),
        "PrivateNote": note,
        "Line": [
            _line(amount, expense_account_ref, "Debit", "Auto prepaid recognition"),
            _line(amount, prepaid_account_ref, "Credit", "Auto prepaid recognition"),
        ],
    }


def build_reversal_payload(original_payload: dict, note: str) -> dict:
    rev_lines = []
    for line in original_payload.get("Line", []):
        detail = line["JournalEntryLineDetail"]
        posting = detail["PostingType"]
        rev_lines.append(
            {
                **line,
                "JournalEntryLineDetail": {
                    **detail,
                    "PostingType": "Debit" if posting == "Credit" else "Credit",
                },
            }
        )
    return {
        "TxnDate": original_payload["TxnDate"],
        "PrivateNote": note,
        "Line": rev_lines,
    }
