"""Separate published and coordinator-owned opportunity projections."""

from typing import Annotated, Literal

from fastapi import Query
from pydantic import AwareDatetime, Field

from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Page, Projection, ResourcePath, SearchPage
from .query import offset_page, one, product_router


router = product_router("opportunities")
OpportunityScope = Literal["published", "owned"]


class Opportunity(Projection):
    opportunity_id: ID
    title: str
    organizer: str
    category: str
    closes_at: AwareDatetime
    max_team_size: int
    eligibility_text: str | None = None
    opens_at: AwareDatetime | None = None
    status: Literal["draft", "open", "closed"] | None = None


class OpportunityFilter(SearchPage):
    category: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")
    scope: OpportunityScope = "published"


PUBLISHED = """
    SELECT opportunity_id, title, organizer, category, closes_at, max_team_size,
           NULL::text AS eligibility_text, NULL::timestamptz AS opens_at, NULL::text AS status
    FROM public.v_active_opportunities
"""
OWNED = """
    SELECT id AS opportunity_id, title, organizer, category, closes_at, max_team_size,
           eligibility_text, opens_at, status FROM public.opportunities
"""


@router.get("/opportunities", operation_id="list_opportunities")
def list_opportunities(work: AuthenticatedWork, query: Annotated[OpportunityFilter, Query()]) -> Page[Opportunity]:
    source = PUBLISHED if query.scope == "published" else OWNED
    return offset_page(work, Opportunity, f"""
        SELECT opportunity_id, title, organizer, category, closes_at, max_team_size,
               eligibility_text, opens_at, status
        FROM ({source}) AS o
        WHERE (CAST(:category AS text) IS NULL OR category=:category)
          AND (CAST(:q AS text) IS NULL OR position(lower(:q) in lower(title))>0
               OR position(lower(:q) in lower(organizer))>0)
        ORDER BY closes_at, opportunity_id
    """, query, q=query.q, category=query.category)


@router.get("/opportunities/{opportunity_id}", operation_id="get_opportunity")
def get_opportunity(
    work: AuthenticatedWork, opportunity_id: ResourcePath, scope: OpportunityScope = "published",
) -> Opportunity:
    if scope == "published":
        return one(work, Opportunity, PUBLISHED + " WHERE opportunity_id=:id", id=int(opportunity_id))
    return one(work, Opportunity, OWNED + " WHERE id=:id", id=int(opportunity_id))
