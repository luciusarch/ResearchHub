"""Finance, applications and audit records."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006_records"
down_revision = "0005_project_work"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "budgets",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("allocated_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_budgets"),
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
            'currency COLLATE "C" ~ \'^[A-Z]{3}$\'',
            name="ck_budgets_currency_format",
        ),
    )
    op.create_table(
        "expenses",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("budget_id", sa.BigInteger(), nullable=False),
        sa.Column("requester_id", sa.BigInteger(), nullable=False),
        sa.Column("decided_by", sa.BigInteger(), nullable=True),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id', name="pk_expenses"),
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
    )
    op.create_table(
        "applications",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("opportunity_id", sa.BigInteger(), nullable=False),
        sa.Column("submitted_by", sa.BigInteger(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_applications"),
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
    op.create_table(
        "application_evaluations",
        sa.Column("application_id", sa.BigInteger(), nullable=False),
        sa.Column("evaluator_id", sa.BigInteger(), nullable=False),
        sa.Column("score", sa.Numeric(5, 2), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('application_id', 'evaluator_id', name="pk_application_evaluations"),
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
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("actor_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("old_data", JSONB(), nullable=True),
        sa.Column("new_data", JSONB(), nullable=True),
        sa.PrimaryKeyConstraint('id', name="pk_audit_logs"),
        sa.ForeignKeyConstraint(
            ['actor_id'],
            ['users.id'],
            name="fk_audit_logs_actor_id_users",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    """Remove this revision’s tables and their data."""
    op.drop_table("audit_logs")
    op.drop_table("application_evaluations")
    op.drop_table("applications")
    op.drop_table("expenses")
    op.drop_table("budgets")
