"""Project work and research."""

import sqlalchemy as sa
from alembic import op

revision = "0005_project_work"
down_revision = "0004_assignments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "milestones",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_milestones"),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            name="fk_milestones_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint('project_id', 'id', name="uq_milestones_project_id_id"),
        sa.CheckConstraint(
            "status IN ('open', 'done', 'cancelled')",
            name="ck_milestones_status",
        ),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("milestone_id", sa.BigInteger(), nullable=True),
        sa.Column("assignee_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("priority", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_tasks"),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            name="fk_tasks_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['project_id', 'milestone_id'],
            ['milestones.project_id', 'milestones.id'],
            name="fk_tasks_project_id_milestone_id_milestones",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['project_id', 'assignee_id'],
            ['project_members.project_id', 'project_members.user_id'],
            name="fk_tasks_project_id_assignee_id_project_members",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'normal', 'high')",
            name="ck_tasks_priority",
        ),
        sa.CheckConstraint(
            "status IN ('todo', 'in_progress', 'review', 'done', 'cancelled', 'archived')",
            name="ck_tasks_status",
        ),
    )
    op.create_table(
        "research_resources",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("doi", sa.Text(), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id', name="pk_research_resources"),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            name="fk_research_resources_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ['created_by'],
            ['users.id'],
            name="fk_research_resources_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "doi IS NULL OR btrim(doi) <> ''",
            name="ck_research_resources_doi_nonblank",
        ),
        sa.CheckConstraint(
            "doi IS NOT NULL OR NULLIF(btrim(url), '') IS NOT NULL",
            name="ck_research_resources_locator",
        ),
    )
    op.create_index(
        "ux_research_resources_project_doi_normalized",
        "research_resources",
        ['project_id', sa.text('lower(btrim(doi))')],
        unique=True,
    )
    op.create_table(
        "mentor_sessions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("advisor_id", sa.BigInteger(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id', name="pk_mentor_sessions"),
        sa.ForeignKeyConstraint(
            ['project_id', 'advisor_id'],
            ['project_advisors.project_id', 'project_advisors.advisor_id'],
            name="fk_mentor_sessions_project_id_advisor_id_project_advisors",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('scheduled', 'completed', 'cancelled')",
            name="ck_mentor_sessions_status",
        ),
    )


def downgrade() -> None:
    """Remove this revision’s tables and their data."""
    op.drop_table("mentor_sessions")
    op.drop_table("research_resources")
    op.drop_table("tasks")
    op.drop_table("milestones")
