import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api/http'
import { Button, FormField, buttonClass } from '../../components/ui/controls'
import { Card, PageHeader } from '../../components/ui/surfaces'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import { BudgetSummary } from './BudgetSummary'
import { ExpenseRecords } from './Expenses'
import { expenseLabels, expensePageSize, unavailableBudget, verifiedBudget, verifiedExpenses, type ExpenseStatus } from './data'

function readKind(error: unknown) {
  if (error instanceof ApiError && ['missing', 'forbidden'].includes(error.kind)) return 'missing'
  return error ? 'error' : undefined
}

export function BudgetDetail({ auth, id }: { auth: WorkflowSession; id: string }) {
  const paging = useOffsets()
  const [status, setStatus] = useState<ExpenseStatus>()
  const path = { project_id: id }
  const projectQuery = useQuery(workflowRead(auth, 'get_project', { path }))
  const project = !projectQuery.isError && projectQuery.data?.kind === 'ready' && projectQuery.data.value.id === id
    ? projectQuery.data.value : undefined
  const budgetQuery = useQuery({
    ...workflowRead(auth, 'get_project_budget', { path }),
    enabled: !!project,
    select: (data) => data.kind === 'ready' ? verifiedBudget(data.value, id) : data,
  })
  const report = project && !budgetQuery.isError && budgetQuery.data && 'budget' in budgetQuery.data ? budgetQuery.data : undefined
  const expenses = useQuery({
    ...workflowRead(auth, 'list_project_expenses', { path, query: { limit: expensePageSize, offset: paging.offset, status } }),
    enabled: !!report,
    select: (result) => result.kind === 'ready' && report ? { kind: 'ready' as const, value: verifiedExpenses(result.value, report.budget, status) } : result,
  })
  const page = report && !expenses.isError && expenses.data?.kind === 'ready' ? expenses.data.value : undefined
  function refresh() {
    void (project ? budgetQuery.refetch().then((result) => { if (result.data && "budget" in result.data) void expenses.refetch() }) : projectQuery.refetch())
  }
  const state = project
    ? readKind(budgetQuery.error) ?? (budgetQuery.data && 'kind' in budgetQuery.data ? budgetQuery.data.kind : undefined)
    : readKind(projectQuery.error) ?? (projectQuery.data?.kind === 'ready' ? 'error' : projectQuery.data?.kind)
  return <>
    <PageHeader title={project?.title ?? 'Proje bütçesi'} />
    <div className="workflow-actions">
      {project && <Link className={buttonClass('outline')} to={`/projects/${id}`}>Proje çalışma alanı</Link>}
      <Button variant="outline" onClick={refresh} disabled={projectQuery.isFetching || budgetQuery.isFetching || expenses.isFetching}>Bütçeyi yenile</Button>
    </div>
    {report ? <>
      <BudgetSummary report={report} />
      <Card className="workflow-card">
        <div className="budget-row"><div><h2>Gider kayıtları</h2><p>Yalnızca yetkili gider satırları gösterilir.</p></div>
          <FormField label="Gider durumu" id="budget-status">
            <select className="input" id="budget-status" value={status ?? ''} onChange={(event) => {
              const value = event.currentTarget.value as ExpenseStatus
              setStatus(Object.hasOwn(expenseLabels, value) ? value : undefined)
              paging.reset()
            }}><option value="">Tüm durumlar</option>
              {Object.entries(expenseLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </FormField>
        </div>
        {page ? <>
          <ExpenseRecords rows={page.items} />
          <Pagination count={page.items.length} noun="gider" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />
        </> : <ReadState kind={readKind(expenses.error) ?? expenses.data?.kind}
          missing="Bu proje için erişilebilir gider kaydı bulunmuyor." retry={() => void expenses.refetch()} />}
      </Card>
    </> : <Card><ReadState kind={state === 'denied' ? 'missing' : state} missing={unavailableBudget} retry={refresh} /></Card>}
  </>
}
