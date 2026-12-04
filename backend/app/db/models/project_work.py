"""Project work and research."""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Milestone(Base):
    __tablename__ = "milestones"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    project_id: Mapped[int] = mapped_column(sa.BigInteger())
    title: Mapped[str] = mapped_column(sa.Text())
    due_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    status: Mapped[str] = mapped_column(sa.Text())

    __table_args__ = (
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

class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    project_id: Mapped[int] = mapped_column(sa.BigInteger())
    milestone_id: Mapped[int | None] = mapped_column(sa.BigInteger())
    assignee_id: Mapped[int | None] = mapped_column(sa.BigInteger())
    title: Mapped[str] = mapped_column(sa.Text())
    priority: Mapped[str] = mapped_column(sa.Text())
    status: Mapped[str] = mapped_column(sa.Text())
    due_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.Index("ix_rh011_tasks_project_updated", "project_id", sa.text("updated_at DESC"), sa.text("id DESC")),
        sa.Index("ix_rh011_tasks_member_state", "project_id", "assignee_id", "status"),
        sa.Index("ix_rh011_tasks_kanban", "project_id", "status", "due_at", "id"),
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
        sa.CheckConstraint(
            "(status = 'done' AND completed_at IS NOT NULL) "
            "OR (status NOT IN ('done', 'archived') AND completed_at IS NULL) "
            "OR status = 'archived'",
            name="ck_tasks_completion",
        ),
    )

class ResearchResource(Base):
    __tablename__ = "research_resources"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    project_id: Mapped[int] = mapped_column(sa.BigInteger())
    title: Mapped[str] = mapped_column(sa.Text())
    doi: Mapped[str | None] = mapped_column(sa.Text())
    url: Mapped[str | None] = mapped_column(sa.Text())
    notes: Mapped[str | None] = mapped_column(sa.Text())
    created_by: Mapped[int] = mapped_column(sa.BigInteger())
    edit_version: Mapped[int] = mapped_column(
        sa.BigInteger(), server_default=sa.text("1"), comment="RH-020 required runtime read",
    )

    __table_args__ = (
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
        sa.Index("ux_research_resources_project_doi_normalized", 'project_id', sa.text('lower(btrim(doi))'), unique=True),
    )

class MentorSession(Base):
    __tablename__ = "mentor_sessions"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    project_id: Mapped[int] = mapped_column(sa.BigInteger())
    advisor_id: Mapped[int] = mapped_column(sa.BigInteger())
    scheduled_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    status: Mapped[str] = mapped_column(sa.Text())
    feedback: Mapped[str | None] = mapped_column(sa.Text())
    session_version: Mapped[int] = mapped_column(sa.BigInteger(), server_default=sa.text("1"))
    changed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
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
