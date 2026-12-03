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
import { ApprovalConfirmation, ApprovalOutcome, useExpenseApproval } from './Approval'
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
  const opportunityId = project?.opportunity_id
  const mayCoordinate = auth.identity.roles.includes('coordinator')
  const owned = useQuery({
    ...workflowRead(auth, 'get_opportunity', { path: { opportunity_id: opportunityId ?? '' }, query: { scope: 'owned' } }),
    enabled: !!report && mayCoordinate && !!opportunityId,
  })
  const canApprove = mayCoordinate && !!opportunityId && !owned.isError && owned.data?.kind === 'ready'
    && owned.data.value.opportunity_id === opportunityId
  const expenses = useQuery({
    ...workflowRead(auth, 'list_project_expenses', { path, query: { limit: expensePageSize, offset: paging.offset, status } }),
    enabled: !!report,
    select: (result) => result.kind === 'ready' && report ? { kind: 'ready' as const, value: verifiedExpenses(result.value, report.budget, status) } : result,
  })
  const page = report && !expenses.isError && expenses.data?.kind === 'ready' ? expenses.data.value : undefined
  async function reload() {
    const next = await budgetQuery.refetch({ cancelRefetch: false })
    if (next.isError || !next.data || !('budget' in next.data)) return
    const result = await expenses.refetch({ cancelRefetch: false })
    if (result.data?.kind === 'denied' || result.data?.kind === 'missing') return
    const rows = !result.isError && result.data?.kind === 'ready'
      ? verifiedExpenses(result.data.value, next.data.budget, status).items : undefined
    return { budget: next.data.budget, rows }
  }
  const flow = useExpenseApproval(auth, id, async () => reload().catch(() => undefined), async () => {
    if (!mayCoordinate || !opportunityId) return false
    const result = await owned.refetch({ cancelRefetch: false })
    return !result.isError && result.data?.kind === 'ready' && result.data.value.opportunity_id === opportunityId
  })
  const expensesDenied = expenses.data?.kind === 'missing' || expenses.data?.kind === 'denied'
  const hideFinance = flow.notice?.kind === 'denied' || expensesDenied
  const hasFinance = report && !hideFinance
  function refresh() {
    if (!project) { void projectQuery.refetch(); return }
    void flow.guard.run(async (current) => {
      const fresh = await reload().catch(() => undefined)
      if (fresh && current()) flow.clearDenied()
    })
  }
  const state = project
    ? readKind(budgetQuery.error) ?? (budgetQuery.data && 'kind' in budgetQuery.data ? budgetQuery.data.kind : undefined)
    : readKind(projectQuery.error) ?? (projectQuery.data?.kind === 'ready' ? 'error' : projectQuery.data?.kind)
  return <>
    <PageHeader title={project?.title ?? 'Proje bütçesi'} />
    <div className="workflow-actions">
      {project && <Link className={buttonClass('outline')} to={`/projects/${id}`}>Proje çalışma alanı</Link>}
      <Button variant="outline" onClick={refresh} disabled={flow.guard.busy || !!flow.intent || projectQuery.isFetching || budgetQuery.isFetching || expenses.isFetching}>Bütçeyi yenile</Button>
    </div>
    <ApprovalOutcome flow={flow} budget={hasFinance ? report.budget : undefined} />
    {hasFinance ? <>
      <BudgetSummary report={report} />
      {flow.intent && project && <ApprovalConfirmation intent={flow.intent} title={project.title} busy={flow.guard.busy}
        valid={canApprove && !owned.isFetching} submit={flow.submit} cancel={flow.cancel} />}
      <Card className="workflow-card">
        <div className="budget-row"><div><h2 ref={flow.recordsHeading} tabIndex={-1}>Gider kayıtları</h2><p>Yalnızca yetkili gider satırları gösterilir.</p></div>
          <FormField label="Gider durumu" id="budget-status">
            <select className="input" id="budget-status" disabled={flow.guard.busy || !!flow.intent} value={status ?? ''} onChange={(event) => {
              const value = event.currentTarget.value as ExpenseStatus
              setStatus(Object.hasOwn(expenseLabels, value) ? value : undefined)
              paging.reset()
            }}><option value="">Tüm durumlar</option>
              {Object.entries(expenseLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </FormField>
        </div>
        {page ? <>
          <ExpenseRecords rows={page.items} action={canApprove ? (expense) => expense.status === 'pending' &&
            <Button variant="outline" disabled={flow.guard.busy || !!flow.intent || flow.notice?.kind === 'uncertain'
              || budgetQuery.isFetching || owned.isFetching || expenses.isFetching}
              onClick={(event) => flow.prepare(expense, event.currentTarget)}>
              {expense.category} giderini onaya hazırla
            </Button> : undefined} />
          <Pagination count={page.items.length} noun="gider" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} disabled={flow.guard.busy || !!flow.intent} />
        </> : <ReadState kind={readKind(expenses.error) ?? expenses.data?.kind}
          missing="Bu proje için erişilebilir gider kaydı bulunmuyor." retry={() => void expenses.refetch()} />}
      </Card>
    </> : <Card><ReadState kind={hideFinance || state === 'denied' ? 'missing' : state} missing={unavailableBudget} retry={refresh} /></Card>}
  </>
}
