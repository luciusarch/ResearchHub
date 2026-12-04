"""Read-only endpoints for active administrators using the existing runtime identity."""

from typing import Annotated

from fastapi import Depends, Path, Query, Response

from app.auth.errors import AuthError
from app.auth.unit_of_work import AuthenticatedWork, UnitOfWork
from .contracts import PageQuery, Projection
from .observatory_catalog import CatalogSnapshot, snapshot
from .observatory_evidence import (
    BenchPage, BenchPlan, Configuration, Distribution, Environment, Scale, Workload, read_archive,
)
from .query import hidden, product_router

router = product_router("observatory")


def admin_work(work: AuthenticatedWork, response: Response) -> UnitOfWork:
    if "admin" not in work.identity.roles:
        raise AuthError(403, "forbidden", "Operation not permitted.")
    response.headers["Cache-Control"] = "no-store"
    return work


AdminWork = Annotated[UnitOfWork, Depends(admin_work)]


class EmptyQuery(Projection):
    pass


class BenchQuery(PageQuery):
    environment: Environment = "cloud"
    scale: Scale | None = None
    distribution: Distribution | None = None
    workload: Workload | None = None
    configuration: Configuration | None = None


def archive():
    try:
        return read_archive()
    except (OSError, ValueError):
        raise AuthError(503, "evidence_unavailable", "Benchmark evidence unavailable.") from None


@router.get("/observatory/catalog", operation_id="get_observatory_catalog")
def catalog(work: AdminWork, _query: Annotated[EmptyQuery, Query()]) -> CatalogSnapshot:
    return snapshot(work)


@router.get("/observatory/benchmarks", operation_id="list_observatory_benchmarks")
def benchmarks(_work: AdminWork, query: Annotated[BenchQuery, Query()]) -> BenchPage:
    data = archive()
    filters = query.model_dump(exclude_none=True, exclude={"offset", "limit"})
    items = [row.case for row in data.cases
             if all(getattr(row.case, key) == value for key, value in filters.items())]
    end = query.offset + query.limit
    return BenchPage(experiment=next(row for row in data.experiments if row.environment == query.environment),
                     items=items[query.offset:end], next_offset=end if end < len(items) else None)


@router.get("/observatory/plans/{scenario_id}", operation_id="get_observatory_plan")
def plan(_work: AdminWork, scenario_id: Annotated[str, Path(
    min_length=16, max_length=64, pattern=r"^[a-z0-9_-]+$",
)], _query: Annotated[EmptyQuery, Query()]) -> BenchPlan:
    for row in archive().cases:
        if row.case.scenario_key == scenario_id:
            return row
    raise hidden()
