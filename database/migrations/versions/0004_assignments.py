"""Project memberships and assignments."""

import sqlalchemy as sa
from alembic import op

revision = "0004_assignments"
down_revision = "0003_projects"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_members",
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("member_role", sa.Text(), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('project_id', 'user_id', name="pk_project_members"),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            name="fk_project_members_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name="fk_project_members_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "member_role IN ('leader', 'member')",
            name="ck_project_members_member_role",
        ),
    )
    op.create_table(
        "project_skills",
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("skill_id", sa.BigInteger(), nullable=False),
        sa.Column("required_level", sa.Integer(), nullable=False),
        sa.Column("required_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('project_id', 'skill_id', name="pk_project_skills"),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            name="fk_project_skills_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['skill_id'],
            ['skills.id'],
            name="fk_project_skills_skill_id_skills",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            'required_level BETWEEN 1 AND 5',
            name="ck_project_skills_required_level",
        ),
        sa.CheckConstraint(
            'required_count > 0',
            name="ck_project_skills_required_count",
        ),
    )
    op.create_table(
        "project_advisors",
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("advisor_id", sa.BigInteger(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('project_id', 'advisor_id', name="pk_project_advisors"),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            name="fk_project_advisors_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['advisor_id'],
            ['users.id'],
            name="fk_project_advisors_advisor_id_users",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    """Remove this revision’s tables and their data."""
    op.drop_table("project_advisors")
    op.drop_table("project_skills")
    op.drop_table("project_members")
