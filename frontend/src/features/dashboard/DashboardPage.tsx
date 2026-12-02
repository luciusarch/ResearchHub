import { Clock3, Radio, RefreshCw, Settings } from 'lucide-react'
import { useState } from 'react'
import { useQueries, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api/http'
import type { Session } from '../../auth/session'
import { Button } from '../../components/ui/controls'
import { Alert, Card, DataState } from '../../components/ui/surfaces'
import { navigation } from '../../routes/navigation'
import { formatDate } from '../../utils/format'
import { dashboardRead, projectLabelIds, selectBudget, verifySummary } from './data'
import { Kpis } from './Kpis'
import { OpportunityPreview, ProjectProgress, UpcomingTasks } from './Previews'
import { BudgetReport, ProjectStatusReport } from './Reports'
import './dashboard.css'

export default function DashboardPage({ session, generation, name }: { session: Session; generation: number; name: string }) {
  const [currency, setCurrency] = useState('')
  const summary = useQuery(dashboardRead(session, generation, 'get_dashboard_summary', {}, verifySummary))
  const snapshot = summary.data
  const data = snapshot?.kind === 'ready' ? snapshot.value : undefined
  const budget = data && selectBudget(data.budgets_by_currency, currency)
  const updated = data ? new Date(summary.dataUpdatedAt).toISOString() : undefined
  const opportunities = useQuery(dashboardRead(session, generation, 'list_opportunities', { query: { limit: 3, scope: 'published' } }))
  const preview = opportunities.data
  const labels = useQueries({
    queries: projectLabelIds(data).map((id) => dashboardRead(session, generation, 'get_project',
      { path: { project_id: id } }, (project) => { if (project.id !== id) throw new ApiError('invalid_response') })),
  })
  const titles = new Map(labels.flatMap((label) => label.data?.kind === 'ready' && !label.isError
    ? [[label.data.value.id, label.data.value.title] as const] : []))
  const refreshPreview = () => { if (!opportunities.isFetching) void opportunities.refetch() }
  const refresh = () => {
    if (summary.isFetching) return
    void summary.refetch()
    refreshPreview()
    for (const label of labels) if (!label.isFetching) void label.refetch()
  }

  return <div className="dashboard">
    <header className="dashboard-heading">
      <div>
        <h1>Ana Panel</h1>
        <h2>Hoş geldiniz, {name}</h2>
      </div>
      <div className="dashboard-heading-actions">
        {updated && <span className="dashboard-timestamp"><Clock3 size={15} aria-hidden="true" />
          <span>Son güncelleme <time dateTime={updated}>{formatDate(updated, true)}</time></span>
        </span>}
        <Button variant="outline" aria-disabled={summary.isFetching} onClick={refresh}>
          <RefreshCw size={16} aria-hidden="true" className={summary.isFetching ? 'spinner' : undefined} />
          Yenile
        </Button>
      </div>
    </header>

    {summary.isFetching && <span className="sr-only" role="status">{data ? 'Panel güncelleniyor.' : 'Panel yükleniyor.'}</span>}
    {snapshot?.kind === 'denied' && <Card><DataState state="denied" /></Card>}
    {snapshot?.kind === 'invalid' && <Card><DataState state="error" message="Panel yanıtı doğrulanamadı." retry={refresh} /></Card>}
    {!snapshot && <Card><DataState state={summary.isError ? 'error' : 'loading'}
      message={summary.isError ? 'Panel bağlantısını denetleyip yeniden deneyin.' : undefined}
      retry={summary.isError ? refresh : undefined} /></Card>}
    {data && <>
      {summary.isError && <Alert>Güncelleme başarısız. Son başarılı veriler gösteriliyor.</Alert>}
      <Kpis data={data} budget={budget} />
      <div className="dashboard-panels dashboard-panels--reports">
        <ProjectStatusReport counts={data.visible_projects_by_status} />
        <BudgetReport budgets={data.budgets_by_currency} selected={budget} choose={setCurrency} />
      </div>
      <div className="dashboard-panels">
        <UpcomingTasks tasks={data.upcoming_tasks} titles={titles} />
        <ProjectProgress rows={data.project_progress} titles={titles} />
      </div>
    </>}
    {snapshot?.kind !== 'denied' && <OpportunityPreview
      rows={preview?.kind === 'ready' ? preview.value.items.slice(0, 3) : undefined}
      issue={preview?.kind === 'denied' || preview?.kind === 'invalid' ? preview.kind
        : opportunities.isError ? 'unavailable' : undefined}
      refreshing={opportunities.isFetching} retry={refreshPreview} />}

    <footer className="dashboard-links">
      <Link to={navigation.settings.path}><Settings size={15} aria-hidden="true" /> Hesap bilgileri</Link>
      <Link to={navigation.health.path}><Radio size={15} aria-hidden="true" /> Sistem durumu</Link>
    </footer>
  </div>
}
