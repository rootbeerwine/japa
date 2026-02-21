from datetime import date
from decimal import Decimal

from app.services.accrual_engine import (
    build_schedule_hash,
    compute_equal_monthly_amounts,
    count_inclusive_months,
    month_ends,
    parse_trigger,
    validate_full_month_range,
)


def test_parse_trigger_iso():
    p = parse_trigger("hosting for the period 2026-01-01 - 2026-03-31")
    assert p is not None
    assert p.start_date == date(2026, 1, 1)
    assert p.end_date == date(2026, 3, 31)


def test_parse_trigger_us_format():
    p = parse_trigger("for the period 01/01/2026 - 03/31/2026")
    assert p is not None
    assert p.format_detected == "MM/DD/YYYY"


def test_validate_full_month_range_reject_partial():
    ok, reason = validate_full_month_range(date(2026, 1, 2), date(2026, 3, 31))
    assert not ok
    assert "first day" in reason


def test_month_count_and_ends():
    assert count_inclusive_months(date(2026, 1, 1), date(2026, 3, 31)) == 3
    assert month_ends(date(2026, 1, 1), date(2026, 3, 31)) == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]


def test_rounding_trueup():
    vals = compute_equal_monthly_amounts(Decimal("100.00"), 3)
    assert vals == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]


def test_schedule_hash_stability():
    h1 = build_schedule_hash("1", "Bill", "44", date(2026, 1, 1), "id:1", Decimal("100.00"), "88", date(2026, 1, 1), date(2026, 3, 31), "99")
    h2 = build_schedule_hash("1", "Bill", "44", date(2026, 1, 1), "id:1", Decimal("100.00"), "88", date(2026, 1, 1), date(2026, 3, 31), "99")
    assert h1 == h2
