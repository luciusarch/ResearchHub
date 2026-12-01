"""Finance, applications and audit records."""

from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Budget(Base):
    __tablename__ = "budgets"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    project_id: Mapped[int] = mapped_column(sa.BigInteger())
    allocated_amount: Mapped[Decimal] = mapped_column(sa.Numeric(14, 2))
    currency: Mapped[str] = mapped_column(sa.Text())

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            name="fk_budgets_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint('project_id', name="uq_budgets_project_id"),
        sa.CheckConstraint(
            "allocated_amount >= 0 AND allocated_amount < 'Infinity'::numeric",
            name="ck_budgets_allocated_amount",
        ),
        sa.CheckConstraint(
            # ISO 4217 List One snapshot published 2026-01-01.
            "currency COLLATE \"C\" IN ("
            "'AED', 'AFN', 'ALL', 'AMD', 'AOA', 'ARS', 'AUD', 'AWG', 'AZN', "
            "'BAM', 'BBD', 'BDT', 'BHD', 'BIF', 'BMD', 'BND', 'BOB', 'BOV', "
            "'BRL', 'BSD', 'BTN', 'BWP', 'BYN', 'BZD', 'CAD', 'CDF', 'CHE', "
            "'CHF', 'CHW', 'CLF', 'CLP', 'CNY', 'COP', 'COU', 'CRC', 'CUP', "
            "'CVE', 'CZK', 'DJF', 'DKK', 'DOP', 'DZD', 'EGP', 'ERN', 'ETB', "
            "'EUR', 'FJD', 'FKP', 'GBP', 'GEL', 'GHS', 'GIP', 'GMD', 'GNF', "
            "'GTQ', 'GYD', 'HKD', 'HNL', 'HTG', 'HUF', 'IDR', 'ILS', 'INR', "
            "'IQD', 'IRR', 'ISK', 'JMD', 'JOD', 'JPY', 'KES', 'KGS', 'KHR', "
            "'KMF', 'KPW', 'KRW', 'KWD', 'KYD', 'KZT', 'LAK', 'LBP', 'LKR', "
            "'LRD', 'LSL', 'LYD', 'MAD', 'MDL', 'MGA', 'MKD', 'MMK', 'MNT', "
            "'MOP', 'MRU', 'MUR', 'MVR', 'MWK', 'MXN', 'MXV', 'MYR', 'MZN', "
            "'NAD', 'NGN', 'NIO', 'NOK', 'NPR', 'NZD', 'OMR', 'PAB', 'PEN', "
            "'PGK', 'PHP', 'PKR', 'PLN', 'PYG', 'QAR', 'RON', 'RSD', 'RUB', "
            "'RWF', 'SAR', 'SBD', 'SCR', 'SDG', 'SEK', 'SGD', 'SHP', 'SLE', "
            "'SOS', 'SRD', 'SSP', 'STN', 'SVC', 'SYP', 'SZL', 'THB', 'TJS', "
            "'TMT', 'TND', 'TOP', 'TRY', 'TTD', 'TWD', 'TZS', 'UAH', 'UGX', "
            "'USD', 'USN', 'UYI', 'UYU', 'UYW', 'UZS', 'VED', 'VES', 'VND', "
            "'VUV', 'WST', 'XAD', 'XAF', 'XAG', 'XAU', 'XBA', 'XBB', 'XBC', "
            "'XBD', 'XCD', 'XCG', 'XDR', 'XOF', 'XPD', 'XPF', 'XPT', 'XSU', "
            "'XTS', 'XUA', 'XXX', 'YER', 'ZAR', 'ZMW', 'ZWG')",
            name="ck_budgets_currency_iso4217",
        ),
    )

class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    budget_id: Mapped[int] = mapped_column(sa.BigInteger())
    requester_id: Mapped[int] = mapped_column(sa.BigInteger())
    decided_by: Mapped[int | None] = mapped_column(sa.BigInteger())
    category: Mapped[str] = mapped_column(sa.Text())
    amount: Mapped[Decimal] = mapped_column(sa.Numeric(14, 2))
    status: Mapped[str] = mapped_column(sa.Text())
    submitted_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.Index("ix_rh011_expense_budget_state", "budget_id", "status"),
        sa.ForeignKeyConstraint(
            ['budget_id'],
            ['budgets.id'],
            name="fk_expenses_budget_id_budgets",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['requester_id'],
            ['users.id'],
            name="fk_expenses_requester_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['decided_by'],
            ['users.id'],
            name="fk_expenses_decided_by_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled')",
            name="ck_expenses_status",
        ),
        sa.CheckConstraint(
            "amount > 0 AND amount < 'Infinity'::numeric",
            name="ck_expenses_amount",
        ),
        sa.CheckConstraint(
            '(decided_by IS NULL) = (decided_at IS NULL)',
            name="ck_expenses_decision_pair",
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND decided_at IS NULL) OR (status IN ('approved', 'rejected') AND decided_at IS NOT NULL) OR status = 'cancelled'",
            name="ck_expenses_decision_status",
        ),
        sa.CheckConstraint(
            'decided_at >= submitted_at',
            name="ck_expenses_decision_time",
        ),
        sa.CheckConstraint(
            "status <> 'approved' OR decided_by <> requester_id",
            name="ck_expenses_no_self_approval",
        ),
    )

class Application(Base):
    __tablename__ = "applications"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    project_id: Mapped[int] = mapped_column(sa.BigInteger())
    opportunity_id: Mapped[int] = mapped_column(sa.BigInteger())
    submitted_by: Mapped[int] = mapped_column(sa.BigInteger())
    submitted_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    status: Mapped[str] = mapped_column(sa.Text())

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ['project_id', 'opportunity_id'],
            ['projects.id', 'projects.opportunity_id'],
            name="fk_applications_project_id_opportunity_id_projects",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['submitted_by'],
            ['users.id'],
            name="fk_applications_submitted_by_users",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint('project_id', 'opportunity_id', name="uq_applications_project_id_opportunity_id"),
        sa.CheckConstraint(
            "status IN ('submitted', 'under_review', 'accepted', 'rejected', 'withdrawn')",
            name="ck_applications_status",
        ),
    )

class ApplicationEvaluation(Base):
    __tablename__ = "application_evaluations"
    application_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    evaluator_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    score: Mapped[Decimal | None] = mapped_column(sa.Numeric(5, 2))
    feedback: Mapped[str | None] = mapped_column(sa.Text())
    published_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ['application_id'],
            ['applications.id'],
            name="fk_application_evaluations_application_id_applications",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['evaluator_id'],
            ['users.id'],
            name="fk_application_evaluations_evaluator_id_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            'score BETWEEN 0 AND 100',
            name="ck_application_evaluations_score",
        ),
        sa.CheckConstraint(
            'published_at IS NULL OR score IS NOT NULL',
            name="ck_application_evaluations_publication",
        ),
    )

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(sa.BigInteger())
    action: Mapped[str] = mapped_column(sa.Text())
    entity_type: Mapped[str] = mapped_column(sa.Text())
    entity_id: Mapped[int] = mapped_column(sa.BigInteger())
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    old_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB())
    new_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB())

    __table_args__ = (
        sa.ForeignKeyConstraint(
            ['actor_id'],
            ['users.id'],
            name="fk_audit_logs_actor_id_users",
            ondelete="RESTRICT",
        ),
    )
