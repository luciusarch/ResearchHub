"""Authoritative report totals and independently scoped expense detail rows."""

from typing import Annotated, Literal

from fastapi import Body, Query
from pydantic import AwareDatetime

from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, Money, Page, PageQuery, Projection, ResourcePath
from .query import COMMAND_ERRORS, command, offset_page, one, product_router


router = product_router("finance")
ExpenseStatus = Literal["pending", "approved", "rejected", "cancelled"]


class Budget(Projection):
    project_id: ID
    currency: str
    allocated_amount: Money
    approved_amount: Money
    pending_amount: Money
    remaining_amount: Money
    utilization_pct: Money


class Expense(Projection):
    id: ID
    category: str
    amount: Money
    currency: str
    status: ExpenseStatus
    submitted_at: AwareDatetime
    decided_at: AwareDatetime | None


class ExpenseFilter(PageQuery):
    status: ExpenseStatus | None = None


class ExpenseApproved(Projection):
    expense_status: Literal["approved"]
    remaining_amount: Money


class BudgetReference(Projection):
    id: ID
    currency: str


@router.get("/projects/{project_id}/budget", operation_id="get_project_budget")
def get_budget(work: AuthenticatedWork, project_id: ResourcePath) -> Budget:
    return one(work, Budget, """
        SELECT project_id,currency,allocated_amount,approved_amount,pending_amount,remaining_amount,utilization_pct
        FROM public.v_project_budget_summary WHERE project_id=:id
    """, id=int(project_id))


@router.get("/projects/{project_id}/expenses", operation_id="list_project_expenses")
def list_expenses(work: AuthenticatedWork, project_id: ResourcePath, query: Annotated[ExpenseFilter, Query()]) -> Page[Expense]:
    budget = one(work, BudgetReference, "SELECT id,currency FROM public.budgets WHERE project_id=:id", id=int(project_id))
    return offset_page(work, Expense, """
        SELECT e.id,e.category,e.amount,b.currency,e.status,e.submitted_at,e.decided_at
        FROM public.expenses AS e JOIN public.budgets AS b ON b.id=e.budget_id
        WHERE b.id=:budget AND (CAST(:status AS text) IS NULL OR e.status=:status)
        ORDER BY e.submitted_at DESC,e.id DESC
    """, query, budget=budget.id, status=query.status)


@router.post("/expenses/{expense_id}/approve", operation_id="approve_expense", responses=COMMAND_ERRORS)
def approve_expense(work: AuthenticatedWork, expense_id: ResourcePath, payload: Input = Body(default=Input())) -> ExpenseApproved:
    return command(
        work, ExpenseApproved, "CALL public.sp_approve_expense(CAST(:id AS bigint), NULL, NULL)", id=int(expense_id),
    )
