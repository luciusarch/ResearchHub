"""Independent, read-only PostgreSQL checks for synthetic datasets."""

from functools import lru_cache

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from app.db import models as _models  # noqa: F401 - register ORM tables
from app.db.session import Base

from .dataset import PASSWORD_PLACEHOLDER

_EMAIL = r"^seed-(student|advisor|coordinator|evaluator|admin|auditor)-[0-9]+@researchhub\.example$"
_URL = r"^https://researchhub\.example/resources/[0-9]+-[0-9]+$"
_DOI = r"^10\.0000/researchhub-[0-9]+$"
_FREE_TEXT_PATTERN = (
    r"https?://|[[:alnum:]._%+-]+@[[:alnum:].-]+\.[[:alpha:]]{2,}"
    r"|(^|[^[:alnum:]])[0-9]{11}([^[:alnum:]]|$)"
    r"|github_pat_[[:alnum:]_]+|gh[pousr]_[[:alnum:]]{20,}"
)

# Cross-row checks are evaluated from stored rows without invoking trigger helpers.
_CROSS_ROW_QUERIES = {
    "active_leaders": """
        SELECT count(*) FROM (
            SELECT p.id FROM public.projects AS p
            LEFT JOIN public.project_members AS m
              ON m.project_id = p.id AND m.ended_at IS NULL AND m.member_role = 'leader'
            GROUP BY p.id, p.status
            HAVING count(m.user_id) > 1
                OR (p.status <> 'archived' AND count(m.user_id) <> 1)
        ) AS invalid
    """,
    "team_capacity": """
        SELECT count(*) FROM (
            SELECT p.id FROM public.projects AS p
            LEFT JOIN public.opportunities AS o ON o.id = p.opportunity_id
            LEFT JOIN public.project_members AS m ON m.project_id = p.id AND m.ended_at IS NULL
            GROUP BY p.id, p.independent_team_limit, o.max_team_size
            HAVING count(m.user_id) > COALESCE(o.max_team_size, p.independent_team_limit)
        ) AS invalid
    """,
    "active_task_assignees": """
        SELECT count(*) FROM public.tasks AS t
        LEFT JOIN public.project_members AS m
          ON (m.project_id, m.user_id) = (t.project_id, t.assignee_id)
        WHERE t.status IN ('todo', 'in_progress', 'review') AND t.assignee_id IS NOT NULL
          AND (m.user_id IS NULL OR m.ended_at IS NOT NULL)
    """,
    "active_mentor_advisors": """
        SELECT count(*) FROM public.mentor_sessions AS s
        LEFT JOIN public.project_advisors AS a
          ON (a.project_id, a.advisor_id) = (s.project_id, s.advisor_id)
        WHERE s.status = 'scheduled' AND (a.advisor_id IS NULL OR a.ended_at IS NOT NULL)
    """,
    "task_project_dates": """
        SELECT count(*) FROM public.tasks AS t
        JOIN public.projects AS p ON p.id = t.project_id
        WHERE t.due_at < p.starts_at
    """,
    "milestone_project_dates": """
        SELECT count(*) FROM public.milestones AS m
        JOIN public.projects AS p ON p.id = m.project_id
        WHERE m.due_at < p.starts_at
    """,
    "approved_expense_totals": """
        SELECT count(*) FROM (
            SELECT b.id FROM public.budgets AS b
            LEFT JOIN public.expenses AS e ON e.budget_id = b.id AND e.status = 'approved'
            GROUP BY b.id, b.allocated_amount
            HAVING COALESCE(sum(e.amount), 0) > b.allocated_amount
        ) AS invalid
    """,
    "application_submission_dates": """
        SELECT count(*) FROM public.applications AS a
        JOIN public.opportunities AS o ON o.id = a.opportunity_id
        WHERE a.submitted_at < o.opens_at OR a.submitted_at >= o.closes_at
           OR a.submitted_at > clock_timestamp()
    """,
    "normalized_email_duplicates": """
        SELECT count(*) FROM (
            SELECT lower(btrim(email)) FROM public.users
            GROUP BY lower(btrim(email)) HAVING count(*) > 1
        ) AS duplicate_keys
    """,
    "normalized_doi_duplicates": """
        SELECT count(*) FROM (
            SELECT project_id, lower(btrim(doi)) FROM public.research_resources
            WHERE doi IS NOT NULL
            GROUP BY project_id, lower(btrim(doi)) HAVING count(*) > 1
        ) AS duplicate_keys
    """,
    "privacy_users": """
        SELECT count(*) FROM public.users
        WHERE phone IS NOT NULL OR email !~ :email_pattern
           OR password_hash <> :password_placeholder OR display_name NOT LIKE :name_pattern
    """,
    "privacy_resources": """
        SELECT count(*) FROM public.research_resources
        WHERE (url IS NOT NULL AND url !~ :url_pattern)
           OR (doi IS NOT NULL AND doi !~ :doi_pattern)
    """,
    "privacy_opportunities": """
        SELECT count(*) FROM public.opportunities WHERE title NOT LIKE :opportunity_pattern
    """,
    "privacy_audit_logs": "SELECT count(*) FROM public.audit_logs",
    "privacy_recommendation_profiles": "SELECT count(*) FROM public.recommendation_profiles",
}

_DISTRIBUTION_QUERIES = {
    "roles": """
        SELECT r.code, count(ur.user_id) FROM public.roles AS r
        LEFT JOIN public.user_roles AS ur ON ur.role_id = r.id
        GROUP BY r.code ORDER BY r.code
    """,
    "projects": "SELECT status, count(*) FROM public.projects GROUP BY status ORDER BY status",
    "tasks": "SELECT status, count(*) FROM public.tasks GROUP BY status ORDER BY status",
    "applications": "SELECT status, count(*) FROM public.applications GROUP BY status ORDER BY status",
    "expenses": "SELECT status, count(*) FROM public.expenses GROUP BY status ORDER BY status",
    "currencies": "SELECT currency, count(*) FROM public.budgets GROUP BY currency ORDER BY currency",
}


@lru_cache(maxsize=1)
def _public_metadata() -> sa.MetaData:
    schema = sa.MetaData()
    for table in Base.metadata.sorted_tables:
        table.to_metadata(schema, schema="public")
    return schema


@lru_cache(maxsize=2)
def _declared_constraint_query(historical_schema: bool):
    """Check each mapped FK and CHECK, including composite and nullable FKs."""
    queries = []
    for table in _public_metadata().sorted_tables:
        for constraint in sorted(table.constraints, key=lambda item: item.name or ""):
            if historical_schema and constraint.name == "ck_recommendation_profiles_consent_state":
                continue
            if isinstance(constraint, sa.ForeignKeyConstraint):
                parent = constraint.referred_table.alias("referenced_row")
                pairs = [(element.parent, parent.c[element.column.name]) for element in constraint.elements]
                # MATCH SIMPLE accepts a row when any FK component is NULL.
                all_present = sa.and_(*(source.is_not(None) for source, _ in pairs))
                parent_exists = sa.select(1).select_from(parent).where(
                    *(source == target for source, target in pairs)
                ).correlate(table).exists()
                violation = all_present & ~parent_exists
            elif isinstance(constraint, sa.CheckConstraint):
                # CHECK passes on UNKNOWN as well as on TRUE.
                violation = ~sa.literal_column(f"({constraint.sqltext})", type_=sa.Boolean())
            else:
                continue
            queries.append(
                sa.select(sa.literal(constraint.name), sa.func.count())
                .select_from(table)
                .where(violation)
            )
    return sa.union_all(*queries)


@lru_cache(maxsize=1)
def _free_text_query():
    """Flag rows containing obvious contact or credential strings in other text fields."""
    # The dedicated checks enforce stricter conventions for these columns.
    separately_checked = {"email", "phone", "password_hash", "url", "doi"}
    queries = []
    pattern = sa.bindparam("free_text_pattern")
    for table in _public_metadata().sorted_tables:
        columns = [
            column for column in table.columns
            if isinstance(column.type, sa.Text) and column.name not in separately_checked
        ]
        if columns:
            queries.append(
                sa.select(sa.func.count()).select_from(table).where(
                    sa.or_(*(column.bool_op("~*")(pattern) for column in columns))
                )
            )
    return sa.select(sa.func.sum(sa.union_all(*queries).subquery().c[0]))


def validate_invariants(connection: Connection, *, historical_schema: bool = False) -> dict[str, int]:
    """Report counts of invalid rows or duplicate keys, never their payloads."""
    counts = dict(connection.execute(_declared_constraint_query(historical_schema)).tuples().all())
    parameters = {
        "email_pattern": _EMAIL,
        "password_placeholder": PASSWORD_PLACEHOLDER,
        "name_pattern": "% (Kurgu)",
        "url_pattern": _URL,
        "doi_pattern": _DOI,
        "opportunity_pattern": "%[Kurgu]%",
    }
    for name, query in _CROSS_ROW_QUERIES.items():
        counts[name] = connection.execute(sa.text(query), parameters).scalar_one()
    counts["privacy_free_text"] = int(connection.execute(
        _free_text_query(), {"free_text_pattern": _FREE_TEXT_PATTERN}
    ).scalar_one())
    return dict(sorted(counts.items()))


def distributions(connection: Connection) -> dict[str, dict[str, int]]:
    """Count role memberships and the requested state or currency groups."""
    return {
        name: dict(connection.execute(sa.text(query)).tuples().all())
        for name, query in _DISTRIBUTION_QUERIES.items()
    }
