"""Opportunities and projects."""

import sqlalchemy as sa
from alembic import op

revision = "0003_projects"
down_revision = "0002_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "opportunities",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("coordinator_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("organizer", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("eligibility_text", sa.Text(), nullable=False),
        sa.Column("opens_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("max_team_size", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_opportunities"),
        sa.ForeignKeyConstraint(
            ['coordinator_id'],
            ['users.id'],
            name="fk_opportunities_coordinator_id_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'open', 'closed')",
            name="ck_opportunities_status",
        ),
        sa.CheckConstraint(
            'closes_at > opens_at',
            name="ck_opportunities_window",
        ),
        sa.CheckConstraint(
            'max_team_size > 0',
            name="ck_opportunities_max_team_size",
        ),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("opportunity_id", sa.BigInteger(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("target_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("independent_team_limit", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_projects"),
        sa.ForeignKeyConstraint(
            ['opportunity_id'],
            ['opportunities.id'],
            name="fk_projects_opportunity_id_opportunities",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['created_by'],
            ['users.id'],
            name="fk_projects_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint('id', 'opportunity_id', name="uq_projects_id_opportunity_id"),
        sa.CheckConstraint(
            "status IN ('planning', 'active', 'completed', 'archived')",
            name="ck_projects_status",
        ),
        sa.CheckConstraint(
            'target_end_at >= starts_at',
            name="ck_projects_date_order",
        ),
        sa.CheckConstraint(
            '(opportunity_id IS NULL AND independent_team_limit IS NOT NULL AND independent_team_limit > 0) OR (opportunity_id IS NOT NULL AND independent_team_limit IS NULL)',
            name="ck_projects_team_limit",
        ),
    )


def downgrade() -> None:
    """Remove this revision’s tables and their data."""
    op.drop_table("projects")
    op.drop_table("opportunities")
