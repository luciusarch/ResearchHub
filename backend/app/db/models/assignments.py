"""Project memberships and assignments."""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProjectMember(Base):
    __tablename__ = "project_members"
    project_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    user_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    member_role: Mapped[str] = mapped_column(sa.Text())
    joined_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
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
        sa.CheckConstraint(
            "ended_at >= joined_at",
            name="ck_project_members_interval",
        ),
        sa.Index(
            "ux_project_members_active_leader",
            "project_id",
            unique=True,
            postgresql_where=sa.text("ended_at IS NULL AND member_role = 'leader'"),
        ),
    )

class ProjectSkill(Base):
    __tablename__ = "project_skills"
    project_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    skill_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    required_level: Mapped[int] = mapped_column(sa.Integer())
    required_count: Mapped[int] = mapped_column(sa.Integer())

    __table_args__ = (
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

class ProjectAdvisor(Base):
    __tablename__ = "project_advisors"
    project_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    advisor_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    assigned_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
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
        sa.CheckConstraint(
            "ended_at IS NULL OR ended_at >= assigned_at",
            name="ck_project_advisors_interval",
        ),
    )
