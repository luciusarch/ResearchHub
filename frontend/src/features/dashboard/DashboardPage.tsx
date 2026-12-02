import { Clock3, Radio, RefreshCw, Settings } from 'lucide-react'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import type { Session } from '../../auth/session'
import { Button } from '../../components/ui/controls'
import { Alert, Card, DataState } from '../../components/ui/surfaces'
import { navigation } from '../../routes/navigation'
import { formatDate } from '../../utils/format'
import { dashboardRead, selectBudget, verifySummary } from './data'
import { Kpis } from './Kpis'
import './dashboard.css'

export default function DashboardPage({ session, generation, name }: { session: Session; generation: number; name: string }) {
  const [currency, setCurrency] = useState('')
  const summary = useQuery(dashboardRead(session, generation, 'get_dashboard_summary', {}, verifySummary))
  const snapshot = summary.data
  const data = snapshot?.kind === 'ready' ? snapshot.value : undefined
  const budget = data && selectBudget(data.budgets_by_currency, currency)
  const updated = data ? new Date(summary.dataUpdatedAt).toISOString() : undefined
  const refresh = () => { if (!summary.isFetching) void summary.refetch() }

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
      {data.budgets_by_currency.length > 1 && <label className="dashboard-currency">
        Para birimi
        <select value={budget?.currency ?? ''} onChange={(event) => setCurrency(event.currentTarget.value)}>
          {data.budgets_by_currency.map((item) => <option key={item.currency} value={item.currency}>{item.currency}</option>)}
        </select>
      </label>}
    </>}

    <footer className="dashboard-links">
      <Link to={navigation.settings.path}><Settings size={15} aria-hidden="true" /> Hesap bilgileri</Link>
      <Link to={navigation.health.path}><Radio size={15} aria-hidden="true" /> Sistem durumu</Link>
    </footer>
  </div>
}
