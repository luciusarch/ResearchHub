"""Opportunities and projects."""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Opportunity(Base):
    __tablename__ = "opportunities"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    coordinator_id: Mapped[int] = mapped_column(sa.BigInteger())
    title: Mapped[str] = mapped_column(sa.Text())
    organizer: Mapped[str] = mapped_column(sa.Text())
    category: Mapped[str] = mapped_column(sa.Text())
    eligibility_text: Mapped[str] = mapped_column(sa.Text())
    opens_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    closes_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    status: Mapped[str] = mapped_column(sa.Text())
    max_team_size: Mapped[int] = mapped_column(sa.Integer())

    __table_args__ = (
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

class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    opportunity_id: Mapped[int | None] = mapped_column(sa.BigInteger())
    created_by: Mapped[int] = mapped_column(sa.BigInteger())
    title: Mapped[str] = mapped_column(sa.Text())
    summary: Mapped[str] = mapped_column(sa.Text())
    starts_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    target_end_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    status: Mapped[str] = mapped_column(sa.Text())
    independent_team_limit: Mapped[int | None] = mapped_column(sa.Integer())
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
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
