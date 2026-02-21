from datetime import date
from decimal import Decimal

from app.services.je_builder import build_reclass_payload, build_recognition_payload, build_reversal_payload
from app.services.idempotency import determine_job_action


def test_reclass_payload_shape():
    payload = build_reclass_payload(Decimal("10.00"), date(2026, 1, 5), "200", "500", "note")
    assert payload["TxnDate"] == "2026-01-05"
    assert payload["Line"][0]["JournalEntryLineDetail"]["PostingType"] == "Debit"
    assert payload["Line"][1]["JournalEntryLineDetail"]["PostingType"] == "Credit"


def test_recognition_payload_shape():
    payload = build_recognition_payload(Decimal("3.33"), date(2026, 1, 31), "200", "500", "note")
    assert payload["Line"][0]["JournalEntryLineDetail"]["AccountRef"]["value"] == "500"
    assert payload["Line"][1]["JournalEntryLineDetail"]["AccountRef"]["value"] == "200"


def test_reversal_swaps_debit_credit():
    original = build_reclass_payload(Decimal("10.00"), date(2026, 1, 5), "200", "500", "note")
    rev = build_reversal_payload(original, "reverse")
    assert rev["Line"][0]["JournalEntryLineDetail"]["PostingType"] == "Credit"
    assert rev["Line"][1]["JournalEntryLineDetail"]["PostingType"] == "Debit"


def test_idempotency_replacement_logic():
    assert determine_job_action(None, "h1", True) == "create"
    assert determine_job_action("h1", "h1", True) == "noop"
    assert determine_job_action("h1", "h2", True) == "replace"
    assert determine_job_action("h1", None, False) == "reverse_only"
