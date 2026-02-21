from datetime import datetime, date
from sqlalchemy import String, DateTime, Boolean, Integer, ForeignKey, Date, Numeric, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    realm_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    access_token_encrypted: Mapped[str] = mapped_column(Text)
    refresh_token_encrypted: Mapped[str] = mapped_column(Text)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    token_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    prepaid_account_name: Mapped[str] = mapped_column(String(100), default="Prepaid Expenses")
    autocreate_prepaid_account: Mapped[bool] = mapped_column(Boolean, default=True)

    jobs: Mapped[list["AccrualJob"]] = relationship(back_populates="company")


class AccrualJob(Base):
    __tablename__ = "accrual_jobs"
    __table_args__ = (
        UniqueConstraint("company_id", "source_type", "source_txn_id", "line_key", name="uq_job_source_line"),
        UniqueConstraint("company_id", "source_type", "source_txn_id", "line_key", "schedule_hash", name="uq_job_hash"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    source_type: Mapped[str] = mapped_column(String(20))
    source_txn_id: Mapped[str] = mapped_column(String(64), index=True)
    line_key: Mapped[str] = mapped_column(String(128), index=True)
    doc_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    payee_hint: Mapped[str | None] = mapped_column(String(120), nullable=True)
    txn_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    expense_account_ref: Mapped[str] = mapped_column(String(64))
    prepaid_account_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    months_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), index=True, default="Detected")
    status_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    schedule_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    company: Mapped[Company] = relationship(back_populates="jobs")
    entries: Mapped[list["AccrualEntry"]] = relationship(back_populates="job")


class AccrualEntry(Base):
    __tablename__ = "accrual_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("accrual_jobs.id"), index=True)
    je_id: Mapped[str] = mapped_column(String(64), index=True)
    je_type: Mapped[str] = mapped_column(String(20))
    je_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    source_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    job: Mapped[AccrualJob] = relationship(back_populates="entries")


class ProcessingLog(Base):
    __tablename__ = "processing_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True)
    level: Mapped[str] = mapped_column(String(10), default="INFO")
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
