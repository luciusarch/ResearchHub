"""Identity and skill catalogs."""

import sqlalchemy as sa
from alembic import op

revision = "0002_identity"
down_revision = "0001_bootstrap"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_roles"),
        sa.UniqueConstraint('code', name="uq_roles_code"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_users"),
        sa.CheckConstraint(
            "btrim(email) <> ''",
            name="ck_users_email_nonblank",
        ),
    )
    op.create_index(
        "ux_users_email_normalized",
        "users",
        [sa.text('lower(btrim(email))')],
        unique=True,
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("role_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'role_id', name="pk_user_roles"),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name="fk_user_roles_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['role_id'],
            ['roles.id'],
            name="fk_user_roles_role_id_roles",
            ondelete="RESTRICT",
        ),
    )
    op.create_table(
        "skills",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_skills"),
        sa.UniqueConstraint('code', name="uq_skills_code"),
    )
    op.create_table(
        "user_skills",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("skill_id", sa.BigInteger(), nullable=False),
        sa.Column("proficiency", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('user_id', 'skill_id', name="pk_user_skills"),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name="fk_user_skills_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['skill_id'],
            ['skills.id'],
            name="fk_user_skills_skill_id_skills",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            'proficiency BETWEEN 1 AND 5',
            name="ck_user_skills_proficiency",
        ),
    )


def downgrade() -> None:
    """Remove this revision’s tables and their data."""
    op.drop_table("user_skills")
    op.drop_table("skills")
    op.drop_table("user_roles")
    op.drop_table("users")
    op.drop_table("roles")
