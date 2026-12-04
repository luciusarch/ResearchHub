"""Read analytics built from the existing scoped PostgreSQL reports."""

from typing import Annotated

from fastapi import Query

from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Money, Page, Projection, SearchPage
from .projects import ProjectStatus
from .query import offset_page, one, product_router
from .reports import DeskFinance

router = product_router("analytics")


class AnalyticsCurrency(DeskFinance):
    project_count: int


class AnalyticsSummary(Projection):
    project_count: int
    projects_by_status: dict[ProjectStatus, int]
    progress_project_count: int
    eligible_count: int
    done_count: int
    progress_pct: Money | None
    success_project_count: int
    application_count: int
    accepted_count: int
    acceptance_pct: Money | None
    finance_project_count: int
    finance_by_currency: list[AnalyticsCurrency]


class AnalyticsProject(Projection):
    id: ID
    title: str
    status: ProjectStatus
    eligible_count: int | None
    done_count: int | None
    progress_pct: Money | None
    application_count: int | None
    accepted_count: int | None
    published_avg_score: Money | None
    currency: str | None
    allocated_amount: Money | None
    approved_amount: Money | None
    pending_amount: Money | None
    remaining_amount: Money | None
    utilization_pct: Money | None


class AnalyticsFilter(SearchPage):
    status: ProjectStatus | None = None


SCOPED_REPORTS = """
    FROM public.projects AS p
    LEFT JOIN public.v_project_progress AS progress ON progress.project_id = p.id
    LEFT JOIN public.v_project_success_stats AS success ON success.project_id = p.id
    LEFT JOIN public.v_project_budget_summary AS finance ON finance.project_id = p.id
"""


@router.get("/analytics/summary", operation_id="get_analytics_summary")
def analytics_summary(work: AuthenticatedWork) -> AnalyticsSummary:
    # Each canonical view has at most one row per project.
    return one(work, AnalyticsSummary, """
        WITH projects AS (
            SELECT p.status, progress.project_id AS progress_id, eligible_count, done_count,
                   success.project_id AS success_id, application_count, accepted_count,
                   finance.project_id AS finance_id, currency, allocated_amount, approved_amount,
                   pending_amount, remaining_amount
    """ + SCOPED_REPORTS + """
        ), currencies AS (
            SELECT currency, count(*) AS project_count, sum(allocated_amount)::text AS allocated_amount,
                   sum(approved_amount)::text AS approved_amount, sum(pending_amount)::text AS pending_amount,
                   sum(remaining_amount)::text AS remaining_amount
            FROM projects WHERE finance_id IS NOT NULL GROUP BY currency
        )
        SELECT count(*) AS project_count,
               (SELECT coalesce(json_object_agg(status, n), '{}'::json)
                FROM (SELECT status, count(*) AS n FROM projects GROUP BY status) AS statuses) AS projects_by_status,
               count(progress_id) AS progress_project_count,
               coalesce(sum(eligible_count), 0) AS eligible_count, coalesce(sum(done_count), 0) AS done_count,
               round(100.00 * sum(done_count) / nullif(sum(eligible_count), 0), 2) AS progress_pct,
               count(success_id) AS success_project_count,
               coalesce(sum(application_count), 0) AS application_count,
               coalesce(sum(accepted_count), 0) AS accepted_count,
               round(100.00 * sum(accepted_count) / nullif(sum(application_count), 0), 2) AS acceptance_pct,
               count(finance_id) AS finance_project_count,
               (SELECT coalesce(json_agg(currencies ORDER BY currency), '[]'::json)
                FROM currencies) AS finance_by_currency
        FROM projects
    """)


@router.get("/analytics/projects", operation_id="list_analytics_projects")
def analytics_projects(work: AuthenticatedWork, query: Annotated[AnalyticsFilter, Query()]) -> Page[AnalyticsProject]:
    return offset_page(work, AnalyticsProject, """
        SELECT p.id, p.title, p.status, eligible_count, done_count, progress_pct,
               application_count, accepted_count, published_avg_score, currency, allocated_amount,
               approved_amount, pending_amount, remaining_amount, utilization_pct
    """ + SCOPED_REPORTS + """
        WHERE (CAST(:q AS text) IS NULL OR position(lower(:q) IN lower(p.title)) > 0)
          AND (CAST(:status AS text) IS NULL OR p.status = :status)
        ORDER BY p.id
    """, query, q=query.q, status=query.status)
