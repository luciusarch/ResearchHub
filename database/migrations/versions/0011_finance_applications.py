"""Serialize financial writes and validate new applications at admission."""

from alembic import op

revision = "0011_finance_applications"
down_revision = "0010_work_integrity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "LOCK TABLE public.budgets, public.expenses, public.applications "
        "IN SHARE ROW EXCLUSIVE MODE"
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM public.budgets AS budget
                JOIN public.expenses AS expense
                    ON expense.budget_id = budget.id AND expense.status = 'approved'
                GROUP BY budget.id
                HAVING sum(expense.amount) > budget.allocated_amount
            ) THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_budget_limit',
                    MESSAGE = 'Existing approved expenses exceed an allocation';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM public.expenses
                WHERE status = 'approved' AND decided_by = requester_id
            ) THEN
                RAISE EXCEPTION USING
                    ERRCODE = '23514', CONSTRAINT = 'ck_expenses_no_self_approval',
                    MESSAGE = 'Existing expense approvals include self-approval';
            END IF;
        END;
        $$;
        """
    )
    op.create_check_constraint(
        "ck_expenses_no_self_approval",
        "expenses",
        "status <> 'approved' OR decided_by <> requester_id",
        schema="public",
    )
    op.execute(
        """
        CREATE FUNCTION public.rh004_assert_budget_limit(target_budget bigint, allocation numeric)
        RETURNS void LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $$
        BEGIN
            IF allocation < (
                SELECT coalesce(sum(expense.amount), 0)
                FROM public.expenses AS expense
                WHERE expense.budget_id = target_budget AND expense.status = 'approved'
            ) THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_budget_limit',
                    MESSAGE = 'Approved expenses exceed the budget allocation';
            END IF;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.rh004_guard_budget()
        RETURNS trigger LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $$
        BEGIN
            PERFORM public.rh004_require_read_committed();

            IF TG_OP = 'DELETE' THEN
                -- The existing RESTRICT foreign key protects recorded expenses.
                RETURN OLD;
            END IF;

            IF TG_OP = 'UPDATE' THEN
                IF ROW(NEW.id, NEW.project_id) IS DISTINCT FROM ROW(OLD.id, OLD.project_id) THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_budget_scope',
                        MESSAGE = 'Budget identity and project are immutable';
                END IF;

                -- UPDATE already holds an incompatible row lock against expense writes.
                IF NEW.currency IS DISTINCT FROM OLD.currency AND EXISTS (
                    SELECT 1 FROM public.expenses WHERE budget_id = OLD.id
                ) THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_budget_currency',
                        MESSAGE = 'Currency is fixed after expenses exist';
                END IF;

                IF NEW.allocated_amount IS DISTINCT FROM OLD.allocated_amount THEN
                    PERFORM public.rh004_assert_budget_limit(OLD.id, NEW.allocated_amount);
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.rh004_guard_expense()
        RETURNS trigger LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $$
        BEGIN
            PERFORM public.rh004_require_read_committed();

            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_expense_delete',
                    MESSAGE = 'Expenses retain their financial history';
            END IF;

            IF TG_OP = 'INSERT' THEN
                IF NEW.status <> 'pending' THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_expense_state',
                        MESSAGE = 'New expenses must be pending';
                END IF;
            ELSE
                IF ROW(NEW.id, NEW.budget_id, NEW.requester_id, NEW.submitted_at)
                    IS DISTINCT FROM ROW(OLD.id, OLD.budget_id, OLD.requester_id, OLD.submitted_at)
                THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_expense_history',
                        MESSAGE = 'Expense identity, scope and submission are immutable';
                END IF;

                IF (OLD.status = 'approved' OR NEW.status <> 'pending')
                    AND ROW(NEW.amount, NEW.category) IS DISTINCT FROM ROW(OLD.amount, OLD.category)
                THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_expense_history',
                        MESSAGE = 'Decisions must preserve the original request';
                END IF;

                IF OLD.status = 'approved' AND NEW.status = 'cancelled' THEN
                    IF ROW(NEW.decided_by, NEW.decided_at)
                        IS DISTINCT FROM ROW(OLD.decided_by, OLD.decided_at)
                    THEN
                        RAISE EXCEPTION USING
                            ERRCODE = 'P2001', CONSTRAINT = 'rh004_expense_history',
                            MESSAGE = 'Cancellation must preserve the original approval';
                    END IF;
                ELSIF OLD.status <> 'pending' THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_expense_state',
                        MESSAGE = 'The expense already has a decision';
                ELSIF NEW.status = 'cancelled'
                    AND (NEW.decided_by IS NOT NULL OR NEW.decided_at IS NOT NULL)
                THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_expense_history',
                        MESSAGE = 'Cancelling a pending expense must preserve empty decision fields';
                END IF;
            END IF;

            -- Serialize the write before the row changes. Aggregation uses a
            -- separate VOLATILE statement after the mutation, never this snapshot.
            PERFORM 1 FROM public.budgets WHERE id = NEW.budget_id FOR NO KEY UPDATE;
            IF NOT FOUND AND NEW.budget_id IS NOT NULL THEN
                RAISE EXCEPTION USING
                    ERRCODE = '23503', CONSTRAINT = 'fk_expenses_budget_id_budgets',
                    MESSAGE = 'Expenses require an existing budget';
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.rh004_verify_expense_total()
        RETURNS trigger LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $$
        DECLARE
            allocation numeric;
        BEGIN
            -- This AFTER UPDATE trigger sees the full statement's row changes.
            -- The BEFORE trigger holds the budget row for this transaction.
            IF OLD.status = 'approved' OR NEW.status = 'approved' THEN
                SELECT allocated_amount INTO allocation
                FROM public.budgets WHERE id = NEW.budget_id;
                PERFORM public.rh004_assert_budget_limit(NEW.budget_id, allocation);
            END IF;
            RETURN NULL;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE FUNCTION public.rh004_guard_application()
        RETURNS trigger LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $$
        DECLARE
            project_state text;
            opportunity_state text;
            window_start timestamptz;
            window_end timestamptz;
            admitted_at timestamptz;
        BEGIN
            PERFORM public.rh004_require_read_committed();

            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_application_delete',
                    MESSAGE = 'Applications retain their submission history';
            END IF;

            IF TG_OP = 'UPDATE' THEN
                IF ROW(NEW.id, NEW.project_id, NEW.opportunity_id, NEW.submitted_by, NEW.submitted_at)
                    IS DISTINCT FROM
                    ROW(OLD.id, OLD.project_id, OLD.opportunity_id, OLD.submitted_by, OLD.submitted_at)
                THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_application_history',
                        MESSAGE = 'Application identity, scope and submission are immutable';
                END IF;

                IF NEW.status IS DISTINCT FROM OLD.status AND NOT (
                    (OLD.status = 'submitted' AND NEW.status IN ('under_review', 'withdrawn'))
                    OR (OLD.status = 'under_review' AND NEW.status IN ('accepted', 'rejected', 'withdrawn'))
                ) THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P2001', CONSTRAINT = 'rh004_application_state',
                        MESSAGE = 'The application state transition is not allowed';
                END IF;

                RETURN NEW;
            END IF;

            IF NEW.status <> 'submitted' THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_application_state',
                    MESSAGE = 'New applications must start as submitted';
            END IF;

            IF NEW.project_id IS NULL OR NEW.opportunity_id IS NULL THEN
                -- Let the table diagnose missing required columns.
                RETURN NEW;
            END IF;
            PERFORM public.rh004_lock_team(NEW.project_id);
            SELECT project.status, opportunity.status, opportunity.opens_at, opportunity.closes_at
                INTO project_state, opportunity_state, window_start, window_end
            FROM public.projects AS project
            JOIN public.opportunities AS opportunity ON opportunity.id = project.opportunity_id
            WHERE project.id = NEW.project_id AND opportunity.id = NEW.opportunity_id;
            IF NOT FOUND THEN
                -- Preserve the native diagnostic for an invalid composite scope.
                RETURN NEW;
            END IF;

            admitted_at := clock_timestamp();
            IF opportunity_state <> 'open'
                OR admitted_at < window_start OR admitted_at >= window_end
                OR NEW.submitted_at < window_start OR NEW.submitted_at >= window_end
                OR NEW.submitted_at > admitted_at
            THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_application_window',
                    MESSAGE = 'Application must be submitted within the open opportunity window';
            END IF;

            IF project_state NOT IN ('planning', 'active') THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_application_project_state',
                    MESSAGE = 'Applications require a planning or active project';
            END IF;

            PERFORM public.rh004_assert_active_leader(NEW.project_id);
            IF NOT EXISTS (
                SELECT 1
                FROM public.project_members
                WHERE project_id = NEW.project_id AND user_id = NEW.submitted_by
                    AND member_role = 'leader' AND ended_at IS NULL
            ) THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_application_submitter',
                    MESSAGE = 'The submitter must be the active project leader';
            END IF;
            PERFORM public.rh004_assert_team_capacity(NEW.project_id);

            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER rh004_budget_write
        BEFORE INSERT OR UPDATE OR DELETE ON public.budgets
        FOR EACH ROW EXECUTE FUNCTION public.rh004_guard_budget();
        """
    )
    op.execute(
        """
        CREATE TRIGGER rh004_expense_write
        BEFORE INSERT OR UPDATE OR DELETE ON public.expenses
        FOR EACH ROW EXECUTE FUNCTION public.rh004_guard_expense();
        """
    )
    op.execute(
        """
        CREATE TRIGGER rh004_expense_total
        AFTER UPDATE ON public.expenses
        FOR EACH ROW EXECUTE FUNCTION public.rh004_verify_expense_total();
        """
    )
    op.execute(
        """
        CREATE TRIGGER rh004_application_write
        BEFORE INSERT OR UPDATE OR DELETE ON public.applications
        FOR EACH ROW EXECUTE FUNCTION public.rh004_guard_application();
        """
    )
    for table in ("budgets", "expenses", "applications"):
        op.execute(
            f"CREATE TRIGGER rh004_{table}_truncate BEFORE TRUNCATE ON public.{table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION public.rh004_reject_truncate()"
        )

    op.execute("""
        REVOKE EXECUTE ON FUNCTION
            public.rh004_assert_budget_limit(bigint, numeric),
            public.rh004_guard_budget(),
            public.rh004_guard_expense(),
            public.rh004_verify_expense_total(),
            public.rh004_guard_application()
        FROM PUBLIC
    """)


def downgrade() -> None:
    for table in ("applications", "expenses", "budgets"):
        op.execute(f"DROP TRIGGER rh004_{table}_truncate ON public.{table}")
    op.execute("DROP TRIGGER rh004_application_write ON public.applications")
    op.execute("DROP TRIGGER rh004_expense_total ON public.expenses")
    op.execute("DROP TRIGGER rh004_expense_write ON public.expenses")
    op.execute("DROP TRIGGER rh004_budget_write ON public.budgets")
    op.execute("DROP FUNCTION public.rh004_guard_application()")
    op.execute("DROP FUNCTION public.rh004_verify_expense_total()")
    op.execute("DROP FUNCTION public.rh004_guard_expense()")
    op.execute("DROP FUNCTION public.rh004_guard_budget()")
    op.execute("DROP FUNCTION public.rh004_assert_budget_limit(bigint, numeric)")
    op.drop_constraint(
        "ck_expenses_no_self_approval", "expenses", type_="check", schema="public"
    )
