"""init

Revision ID: 0001_init
Revises: 
Create Date: 2026-01-01 00:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("realm_id", sa.String(length=64), nullable=False),
        sa.Column("access_token_encrypted", sa.Text(), nullable=False),
        sa.Column("refresh_token_encrypted", sa.Text(), nullable=False),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("token_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("prepaid_account_name", sa.String(length=100), nullable=False),
        sa.Column("autocreate_prepaid_account", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_companies_realm_id", "companies", ["realm_id"], unique=True)

    op.create_table(
        "accrual_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("source_txn_id", sa.String(length=64), nullable=False),
        sa.Column("line_key", sa.String(length=128), nullable=False),
        sa.Column("doc_number", sa.String(length=50), nullable=True),
        sa.Column("payee_hint", sa.String(length=120), nullable=True),
        sa.Column("txn_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("expense_account_ref", sa.String(length=64), nullable=False),
        sa.Column("prepaid_account_ref", sa.String(length=64), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("months_count", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("status_reason", sa.Text(), nullable=True),
        sa.Column("schedule_hash", sa.String(length=64), nullable=True),
        sa.Column("last_processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("company_id", "source_type", "source_txn_id", "line_key", name="uq_job_source_line"),
        sa.UniqueConstraint("company_id", "source_type", "source_txn_id", "line_key", "schedule_hash", name="uq_job_hash"),
    )
    op.create_index("ix_accrual_jobs_company_id", "accrual_jobs", ["company_id"])
    op.create_index("ix_accrual_jobs_source_txn_id", "accrual_jobs", ["source_txn_id"])
    op.create_index("ix_accrual_jobs_line_key", "accrual_jobs", ["line_key"])
    op.create_index("ix_accrual_jobs_status", "accrual_jobs", ["status"])

    op.create_table(
        "accrual_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("accrual_jobs.id"), nullable=False),
        sa.Column("je_id", sa.String(length=64), nullable=False),
        sa.Column("je_type", sa.String(length=20), nullable=False),
        sa.Column("je_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("source_payload", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_accrual_entries_job_id", "accrual_entries", ["job_id"])
    op.create_index("ix_accrual_entries_je_id", "accrual_entries", ["je_id"])

    op.create_table(
        "processing_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=True),
        sa.Column("level", sa.String(length=10), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("processing_logs")
    op.drop_index("ix_accrual_entries_je_id", table_name="accrual_entries")
    op.drop_index("ix_accrual_entries_job_id", table_name="accrual_entries")
    op.drop_table("accrual_entries")
    op.drop_index("ix_accrual_jobs_status", table_name="accrual_jobs")
    op.drop_index("ix_accrual_jobs_line_key", table_name="accrual_jobs")
    op.drop_index("ix_accrual_jobs_source_txn_id", table_name="accrual_jobs")
    op.drop_index("ix_accrual_jobs_company_id", table_name="accrual_jobs")
    op.drop_table("accrual_jobs")
    op.drop_index("ix_companies_realm_id", table_name="companies")
    op.drop_table("companies")
