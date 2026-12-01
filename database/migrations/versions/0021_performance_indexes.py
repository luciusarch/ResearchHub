"""Retain the measured task and expense access paths from RH-011."""

from alembic import op

revision = "0021_performance_indexes"
down_revision = "0020_audit_enforcement"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_rh011_tasks_project_updated", "tasks", "project_id, updated_at DESC, id DESC"),
    ("ix_rh011_tasks_member_state", "tasks", "project_id, assignee_id, status"),
    ("ix_rh011_tasks_kanban", "tasks", "project_id, status, due_at, id"),
    ("ix_rh011_expense_budget_state", "expenses", "budget_id, status"),
)


def upgrade() -> None:
    for name, table, keys in INDEXES:
        op.execute(f"CREATE INDEX {name} ON public.{table} ({keys})")


def downgrade() -> None:
    for name, _, _ in reversed(INDEXES):
        op.execute(f"DROP INDEX public.{name}")
