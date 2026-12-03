"""Opt-in recommendation profile structure."""

from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class RecommendationProfile(Base):
    __tablename__ = "recommendation_profiles"
    user_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    availability_hours: Mapped[Decimal | None] = mapped_column(sa.Numeric())
    interest_category: Mapped[str | None] = mapped_column(sa.Text())
    experience_count: Mapped[int | None] = mapped_column(sa.Integer())
    consent_granted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    consent_withdrawn_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    consent_version: Mapped[int | None] = mapped_column(sa.Integer())

    __table_args__ = (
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
        sa.CheckConstraint(
            """
            (consent_granted_at IS NULL AND consent_withdrawn_at IS NULL AND consent_version IS NULL)
            OR (consent_granted_at IS NOT NULL AND isfinite(consent_granted_at)
                AND consent_version IS NOT NULL AND consent_version > 0
                AND (consent_withdrawn_at IS NULL OR
                     (isfinite(consent_withdrawn_at) AND consent_withdrawn_at >= consent_granted_at)))
            """,
            name="ck_recommendation_profiles_consent_state",
        ),
    )
