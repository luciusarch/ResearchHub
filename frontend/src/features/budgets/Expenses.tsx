import type { ReactNode } from 'react'
import { Badge, DataState } from '../../components/ui/surfaces'
import { formatDate, formatMoney } from '../../utils/format'
import { expenseLabels, type Expense } from './data'

export function ExpenseRecords({ rows, action }: { rows: Expense[]; action?: (expense: Expense) => ReactNode }) {
  if (!rows.length) return <DataState state="empty" message="Bu sayfada görüntülenebilir gider bulunmuyor." />
  return <ul className="budget-expenses">{rows.map((expense) => <li key={expense.id}>
    <div className="budget-row">
      <h3>{expense.category}</h3>
      <Badge tone={expense.status === 'approved' ? 'good' : 'neutral'}>{expenseLabels[expense.status]}</Badge>
    </div>
    <p className="budget-expense-amount">{formatMoney(expense.amount, expense.currency)}</p>
    <dl className="workflow-meta">
      <div><dt>Gider kimliği</dt><dd>#{expense.id}</dd></div>
      <div><dt>Gönderim</dt><dd><time dateTime={expense.submitted_at}>{formatDate(expense.submitted_at, true)}</time></dd></div>
      <div><dt>Karar zamanı</dt><dd>{expense.decided_at ? <time dateTime={expense.decided_at}>{formatDate(expense.decided_at, true)}</time> : 'Belirtilmemiş'}</dd></div>
    </dl>
    {action?.(expense)}
  </li>)}</ul>
}
