import { queryOptions } from '@tanstack/react-query'
import { ApiError } from '../../api/http'
import type { ApiSchemas } from '../../api/generated'
import type { OperationInput, OperationResult } from '../../api/operations'
import { privateQuery } from '../../api/queries'
import type { Session } from '../../auth/session'

export type Dashboard = ApiSchemas['Dashboard']
export type Finance = ApiSchemas['DeskFinance']
export type ProjectStatus = keyof Dashboard['visible_projects_by_status']
type DashboardOperation = 'get_dashboard_summary' | 'list_opportunities' | 'get_project'

export type ReadSnapshot<T> = { kind: 'ready'; value: T } | { kind: 'denied' | 'invalid' }

export function minorUnits(value: string) {
  return /^\d+\.\d{2}$/.test(value) ? BigInt(value.replace('.', '')) : undefined
}

export function verifySummary(summary: Dashboard) {
  const counts = [summary.visible_active_project_count, summary.visible_open_task_count, summary.open_opportunity_count]
  const currencies = new Set(summary.budgets_by_currency.map((budget) => budget.currency))
  if (counts.some((count) => count < 0)
    || summary.visible_active_project_count !== (summary.visible_projects_by_status.active ?? 0)
    || summary.upcoming_tasks.length > 5 || summary.project_progress.length > 5
    || summary.project_progress.some((entry) => {
      const percent = minorUnits(entry.progress_pct)
      return entry.done_count < 0 || entry.eligible_count < entry.done_count || percent === undefined || percent > 10_000n
    })
    || currencies.size !== summary.budgets_by_currency.length
    || summary.budgets_by_currency.some((budget) => !/^[A-Z]{3}$/.test(budget.currency)
      || [budget.allocated_amount, budget.approved_amount, budget.pending_amount, budget.remaining_amount]
        .some((amount) => minorUnits(amount) === undefined))) throw new ApiError('invalid_response')
  return summary
}

export function dashboardRead<K extends DashboardOperation>(
  session: Session, generation: number, operation: K, input: OperationInput<K>,
  verify?: (value: OperationResult<K>) => unknown,
) {
  const base = privateQuery(session, generation, operation, input)
  return queryOptions({
    // Isolate the wrapped result shape while retaining native operation invalidation prefixes.
    queryKey: [...base.queryKey, 'dashboard'] as const,
    queryFn: async (context): Promise<ReadSnapshot<OperationResult<K>>> => {
      try {
        const value = await base.queryFn(context)
        verify?.(value)
        return { kind: 'ready', value }
      } catch (error) {
        if (error instanceof ApiError) {
          if (error.kind === 'forbidden' || error.kind === 'missing') return { kind: 'denied' }
          if (error.kind === 'invalid_response') return { kind: 'invalid' }
        }
        throw error
      }
    },
  })
}

export function selectBudget(budgets: Finance[], currency: string) {
  return budgets.find((budget) => budget.currency === currency) ?? budgets[0]
}

export function projectLabelIds(summary: Dashboard | undefined) {
  if (!summary) return []
  return [...new Set([
    ...summary.project_progress.slice(0, 5).map((row) => row.project_id),
    ...summary.upcoming_tasks.slice(0, 5).map((row) => row.project_id),
  ])]
}
