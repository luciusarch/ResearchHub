import { ApiError } from '../../api/http'
import type { ApiSchemas } from '../../api/generated'
import { formatDate, minorUnits } from '../../utils/format'

export type Budget = ApiSchemas['Budget']
export type Expense = ApiSchemas['Expense']
export type ExpensePage = ApiSchemas['Page_Expense_']
export type ExpenseStatus = Expense['status']
export const expensePageSize = 12
export const unavailableBudget = 'Bu proje için erişilebilir bütçe bilgisi bulunmuyor.'
export const expenseLabels = {
  pending: 'Bekliyor', approved: 'Onaylandı', rejected: 'Reddedildi', cancelled: 'İptal edildi',
} as const satisfies Record<ExpenseStatus, string>

export function verifiedBudget(budget: Budget, id: string) {
  const allocated = minorUnits(budget.allocated_amount)
  const approved = minorUnits(budget.approved_amount)
  const remaining = minorUnits(budget.remaining_amount)
  const pending = minorUnits(budget.pending_amount)
  const percent = minorUnits(budget.utilization_pct)
  if (budget.project_id !== id || !/^[A-Z]{3}$/.test(budget.currency)
    || allocated === undefined || approved === undefined || remaining === undefined || pending === undefined
    || allocated !== approved + remaining) throw new ApiError('invalid_response')
  const ratio = allocated === 0n ? 0n : (approved * 10_000n + allocated / 2n) / allocated
  if (percent !== ratio) throw new ApiError('invalid_response')
  return { budget, ratio }
}

export function verifiedExpenses(page: ExpensePage, budget: Budget, status?: ExpenseStatus) {
  if (new Set(page.items.map(({ id }) => id)).size !== page.items.length
    || page.items.some((expense) => expense.currency !== budget.currency || (status && expense.status !== status)
      || (minorUnits(expense.amount) ?? 0n) === 0n || formatDate(expense.submitted_at, true) === '—'
      || (expense.decided_at !== null && formatDate(expense.decided_at, true) === '—')
      || (expense.status === 'pending' && expense.decided_at !== null)
      || ((expense.status === 'approved' || expense.status === 'rejected') && expense.decided_at === null))) {
    throw new ApiError('invalid_response')
  }
  return page
}

export function decimalFromMinorUnits(value: bigint): string {
  const positive = value < 0n ? -value : value
  return `${value < 0n ? '-' : ''}${positive / 100n}.${(positive % 100n).toString().padStart(2, '0')}`
}
