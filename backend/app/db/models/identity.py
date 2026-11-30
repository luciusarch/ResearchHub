"""Identity and skill catalogs."""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(sa.Text())

    __table_args__ = (
        sa.UniqueConstraint('code', name="uq_roles_code"),
    )

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    email: Mapped[str] = mapped_column(sa.Text())
    phone: Mapped[str | None] = mapped_column(sa.Text())
    display_name: Mapped[str] = mapped_column(sa.Text())
    password_hash: Mapped[str] = mapped_column(sa.Text())
    is_active: Mapped[bool] = mapped_column(sa.Boolean())
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.CheckConstraint(
            "btrim(email) <> ''",
            name="ck_users_email_nonblank",
        ),
        sa.Index("ux_users_email_normalized", sa.text('lower(btrim(email))'), unique=True),
    )

class UserRole(Base):
    __tablename__ = "user_roles"
    user_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    role_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)

    __table_args__ = (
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

class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[int] = mapped_column(sa.BigInteger(), sa.Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(sa.Text())
    label: Mapped[str] = mapped_column(sa.Text())

    __table_args__ = (
        sa.UniqueConstraint('code', name="uq_skills_code"),
    )

class UserSkill(Base):
    __tablename__ = "user_skills"
    user_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    skill_id: Mapped[int] = mapped_column(sa.BigInteger(), primary_key=True)
    proficiency: Mapped[int] = mapped_column(sa.Integer())

    __table_args__ = (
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
