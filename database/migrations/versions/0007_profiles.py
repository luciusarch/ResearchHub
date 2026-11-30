"""Opt-in recommendation profile structure."""

import sqlalchemy as sa
from alembic import op

revision = "0007_profiles"
down_revision = "0006_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recommendation_profiles",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("availability_hours", sa.Numeric(), nullable=True),
        sa.Column("interest_category", sa.Text(), nullable=True),
        sa.Column("experience_count", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('user_id', name="pk_recommendation_profiles"),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name="fk_recommendation_profiles_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "availability_hours >= 0 AND availability_hours < 'Infinity'::numeric",
            name="ck_recommendation_profiles_availability_hours",
        ),
        sa.CheckConstraint(
            'experience_count >= 0',
            name="ck_recommendation_profiles_experience_count",
        ),
    )


def downgrade() -> None:
    """Remove this revision’s tables and their data."""
    op.drop_table("recommendation_profiles")
