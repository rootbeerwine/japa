from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from calendar import monthrange
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import re

TRIGGER_RE = re.compile(
    r"for\s+the\s+period\s+(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\s*-\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})",
    re.IGNORECASE,
)


@dataclass
class ParsedPeriod:
    start_date: date
    end_date: date
    format_detected: str
    ambiguous: bool


def _parse_date(raw: str) -> tuple[date, str]:
    if "-" in raw:
        y, m, d = [int(x) for x in raw.split("-")]
        return date(y, m, d), "YYYY-MM-DD"
    m, d, y = [int(x) for x in raw.split("/")]
    return date(y, m, d), "MM/DD/YYYY"


def parse_trigger(description: str) -> ParsedPeriod | None:
    if not description:
        return None
    matches = list(TRIGGER_RE.finditer(description))
    if not matches:
        return None
    first = matches[0]
    start, start_fmt = _parse_date(first.group(1))
    end, _ = _parse_date(first.group(2))
    return ParsedPeriod(start, end, start_fmt, ambiguous=len(matches) > 1)


def clean_description(description: str) -> str:
    return TRIGGER_RE.sub("", description).strip()


def validate_full_month_range(start: date, end: date) -> tuple[bool, str | None]:
    if start > end:
        return False, "Start date must be before or equal to end date"
    if start.day != 1:
        return False, "Start date must be the first day of month"
    if end.day != monthrange(end.year, end.month)[1]:
        return False, "End date must be the last day of month"
    return True, None


def count_inclusive_months(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month + 1


def month_ends(start: date, end: date) -> list[date]:
    total = count_inclusive_months(start, end)
    out: list[date] = []
    y, m = start.year, start.month
    for _ in range(total):
        out.append(date(y, m, monthrange(y, m)[1]))
        m += 1
        if m == 13:
            y += 1
            m = 1
    return out


def compute_equal_monthly_amounts(amount: Decimal, months: int) -> list[Decimal]:
    if months <= 0:
        raise ValueError("months must be positive")
    if months == 1:
        return [amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)]
    base = (amount / Decimal(months)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    values = [base for _ in range(months - 1)]
    last = amount - sum(values)
    values.append(last.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return values


def build_schedule_hash(
    company_realm_id: str,
    source_type: str,
    source_txn_id: str,
    txn_date: date,
    line_key: str,
    amount: Decimal,
    expense_account_ref: str,
    period_start: date,
    period_end: date,
    prepaid_account_ref: str,
) -> str:
    material = "|".join(
        [
            company_realm_id,
            source_type,
            source_txn_id,
            txn_date.isoformat(),
            line_key,
            f"{amount:.2f}",
            expense_account_ref,
            period_start.isoformat(),
            period_end.isoformat(),
            prepaid_account_ref,
        ]
    )
    return hashlib.sha256(material.encode()).hexdigest()
