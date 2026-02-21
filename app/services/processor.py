from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccrualEntry, AccrualJob, Company, ProcessingLog
from app.services.accrual_engine import (
    build_schedule_hash,
    compute_equal_monthly_amounts,
    count_inclusive_months,
    month_ends,
    parse_trigger,
    validate_full_month_range,
)
from app.services.je_builder import build_reclass_payload, build_recognition_payload, build_reversal_payload
from app.services.qbo_client import QBOClient

SUPPORTED = {"Bill", "Purchase"}



def _line_key(line: dict, idx: int) -> str:
    if line.get("Id"):
        return f"id:{line['Id']}"
    material = f"{line.get('Amount')}|{line.get('Description')}|{line.get('AccountBasedExpenseLineDetail',{}).get('AccountRef',{}).get('value')}|{idx}"
    import hashlib

    return "hash:" + hashlib.sha256(material.encode()).hexdigest()[:20]


def _extract_doc_type(payload: dict) -> str:
    if "Bill" in payload:
        return "Bill"
    return "Purchase"


def _extract_lines(entity: dict) -> list[dict]:
    return entity.get("Line", [])


def _extract_account_ref(line: dict) -> str | None:
    detail = line.get("AccountBasedExpenseLineDetail") or line.get("JournalEntryLineDetail") or {}
    return detail.get("AccountRef", {}).get("value")


def process_source(company_id: int, entity_name: str, txn_id: str, db: Session) -> None:
    company = db.get(Company, company_id)
    if not company:
        return
    client = QBOClient(db, company)
    payload = client.get_bill(txn_id) if entity_name == "Bill" else client.get_purchase(txn_id)
    doc_type = _extract_doc_type(payload)
    if doc_type not in SUPPORTED:
        return
    source = payload.get(doc_type, {})
    txn_date = date.fromisoformat(source["TxnDate"])
    lines = _extract_lines(source)
    triggered = 0
    for idx, line in enumerate(lines):
        desc = line.get("Description", "")
        parsed = parse_trigger(desc)
        if not parsed:
            continue
        triggered += 1
        line_key = _line_key(line, idx)
        amount = Decimal(str(line.get("Amount", "0"))).copy_abs()
        account_ref = _extract_account_ref(line)
        if amount <= 0 or not account_ref:
            _upsert_review_job(db, company, source, doc_type, txn_date, line_key, amount, "Invalid amount or account")
            continue
        valid, reason = validate_full_month_range(parsed.start_date, parsed.end_date)
        if parsed.ambiguous:
            valid = False
            reason = "Multiple trigger phrases detected on line"
        if not valid:
            _upsert_review_job(db, company, source, doc_type, txn_date, line_key, amount, reason or "Invalid period")
            continue

        prepaid = client.query_account_by_name(company.prepaid_account_name)
        if not prepaid and company.autocreate_prepaid_account:
            prepaid = client.create_prepaid_account(company.prepaid_account_name).get("Account")
        if not prepaid:
            _upsert_review_job(db, company, source, doc_type, txn_date, line_key, amount, "Missing prepaid account")
            continue

        sched_hash = build_schedule_hash(
            company.realm_id,
            doc_type,
            source["Id"],
            txn_date,
            line_key,
            amount,
            account_ref,
            parsed.start_date,
            parsed.end_date,
            prepaid["Id"],
        )
        job = db.execute(
            select(AccrualJob)
            .where(AccrualJob.company_id == company.id)
            .where(AccrualJob.source_type == doc_type)
            .where(AccrualJob.source_txn_id == source["Id"])
            .where(AccrualJob.line_key == line_key)
            .with_for_update()
        ).scalar_one_or_none()

        if job and job.schedule_hash == sched_hash and job.status == "Applied":
            job.last_processed_at = datetime.utcnow()
            db.commit()
            continue

        if job:
            _reverse_active_entries(db, client, job)
        else:
            job = AccrualJob(
                company_id=company.id,
                source_type=doc_type,
                source_txn_id=source["Id"],
                line_key=line_key,
                txn_date=txn_date,
                amount=amount,
                expense_account_ref=account_ref,
            )

        months = count_inclusive_months(parsed.start_date, parsed.end_date)
        monthly = compute_equal_monthly_amounts(amount, months)
        ends = month_ends(parsed.start_date, parsed.end_date)

        job.doc_number = source.get("DocNumber")
        job.payee_hint = source.get("VendorRef", {}).get("name") or source.get("EntityRef", {}).get("name")
        job.period_start = parsed.start_date
        job.period_end = parsed.end_date
        job.months_count = months
        job.prepaid_account_ref = prepaid["Id"]
        job.schedule_hash = sched_hash
        job.status = "Applied"
        job.status_reason = None
        job.last_processed_at = datetime.utcnow()
        db.add(job)
        db.flush()

        note_base = f"Auto-prepaid from {doc_type} {source.get('DocNumber') or source['Id']}; Period {parsed.start_date}-{parsed.end_date}; LineKey {line_key}; JobId {job.id}"
        reclass_payload = build_reclass_payload(amount, txn_date, prepaid["Id"], account_ref, note_base)
        reclass_resp = client.create_journal_entry(reclass_payload)
        db.add(
            AccrualEntry(
                job_id=job.id,
                je_id=reclass_resp["JournalEntry"]["Id"],
                je_type="reclass",
                je_date=txn_date,
                amount=amount,
                source_payload=json.dumps(reclass_payload),
            )
        )

        for i, (dt, amt) in enumerate(zip(ends, monthly, strict=True), start=1):
            payload_je = build_recognition_payload(
                amt,
                dt,
                prepaid["Id"],
                account_ref,
                f"{note_base}; month {i}/{months}",
            )
            resp = client.create_journal_entry(payload_je)
            db.add(
                AccrualEntry(
                    job_id=job.id,
                    je_id=resp["JournalEntry"]["Id"],
                    je_type="recognition",
                    je_date=dt,
                    amount=amt,
                    source_payload=json.dumps(payload_je),
                )
            )
        db.commit()

    if triggered == 0 and (source.get("PrivateNote") or source.get("Memo")):
        if parse_trigger(source.get("PrivateNote", "") or source.get("Memo", "")):
            db.add(ProcessingLog(company_id=company.id, level="WARN", message=f"{doc_type} {txn_id}: trigger found in txn memo only"))
            db.commit()


def _upsert_review_job(db: Session, company: Company, source: dict, doc_type: str, txn_date: date, line_key: str, amount: Decimal, reason: str):
    job = db.execute(
        select(AccrualJob)
        .where(AccrualJob.company_id == company.id)
        .where(AccrualJob.source_type == doc_type)
        .where(AccrualJob.source_txn_id == source["Id"])
        .where(AccrualJob.line_key == line_key)
    ).scalar_one_or_none()
    if not job:
        job = AccrualJob(
            company_id=company.id,
            source_type=doc_type,
            source_txn_id=source["Id"],
            line_key=line_key,
            txn_date=txn_date,
            amount=amount,
            expense_account_ref="unknown",
        )
    job.status = "Needs review"
    job.status_reason = reason
    job.last_processed_at = datetime.utcnow()
    db.add(job)
    db.commit()


def _reverse_active_entries(db: Session, client: QBOClient, job: AccrualJob):
    active = db.execute(select(AccrualEntry).where(AccrualEntry.job_id == job.id).where(AccrualEntry.is_active.is_(True))).scalars().all()
    for entry in active:
        if not entry.source_payload:
            continue
        original_payload = json.loads(entry.source_payload)
        rev_payload = build_reversal_payload(
            original_payload,
            f"Auto-reversal of JE {entry.je_id} due to source edit; JobId {job.id}",
        )
        resp = client.create_journal_entry(rev_payload)
        db.add(
            AccrualEntry(
                job_id=job.id,
                je_id=resp["JournalEntry"]["Id"],
                je_type="reversal",
                je_date=date.fromisoformat(rev_payload["TxnDate"]),
                amount=entry.amount,
                source_payload=json.dumps(rev_payload),
                is_active=False,
            )
        )
        entry.is_active = False
    db.flush()
