import { Bar, BarChart, CartesianGrid, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import { Link } from 'react-router-dom'
import { Badge, Card, DataState } from '../../components/ui/surfaces'
import { formatCount, formatMoney, minorUnits } from '../../utils/format'
import type { Dashboard, Finance, ProjectStatus } from './data'

const statuses: readonly { code: ProjectStatus; label: string }[] = [
  { code: 'planning', label: 'Planlanıyor' },
  { code: 'active', label: 'Aktif' },
  { code: 'completed', label: 'Tamamlandı' },
  { code: 'archived', label: 'Arşivlendi' },
]

export function ProjectStatusReport({ counts }: { counts: Dashboard['visible_projects_by_status'] }) {
  const series = statuses.map(({ code, label }) => ({ label, count: counts[code] ?? 0 }))
  const hasProjects = series.some(({ count }) => count > 0)
  return <Card className="dashboard-panel">
    <h2>Proje durumları</h2>
    <p className="dashboard-detail">Erişiminiz kapsamındaki proje dağılımı.</p>
    {hasProjects ? <>
      <div className="dashboard-status-chart" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 300, height: 154 }}>
          <BarChart data={series} layout="vertical" margin={{ right: 16, top: 4 }} accessibilityLayer={false}>
            <CartesianGrid horizontal={false} stroke="#d8e2ee" />
            <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false}
              tick={{ fill: '#526580', fontSize: 11 }} tickFormatter={formatCount} />
            <YAxis type="category" dataKey="label" width={90} tickLine={false} axisLine={false}
              tick={{ fill: '#162841', fontSize: 12 }} />
            <Bar dataKey="count" barSize={16} fill="#2563eb" radius={[0, 4, 4, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table className="dashboard-table dashboard-table--status">
        <caption className="sr-only">Proje durum grafiğinin sayısal karşılığı</caption>
        <thead><tr><th scope="col">Durum</th><th scope="col">Proje</th></tr></thead>
        <tbody>{series.map(({ label, count }) => <tr key={label}><th scope="row">{label}</th><td>{formatCount(count)}</td></tr>)}</tbody>
      </table>
    </> : <DataState state="empty" message="Görüntülenebilir proje yok." />}
  </Card>
}

export function budgetUtilization(budget: Finance) {
  const allocated = minorUnits(budget.allocated_amount)
  const approved = minorUnits(budget.approved_amount)
  if (!allocated || approved === undefined) return 0
  const capped = approved > allocated ? allocated : approved
  return Number((capped * 10_000n + allocated / 2n) / allocated) / 100
}

const ledger = [
  ['allocated_amount', 'Toplam tahsis'],
  ['approved_amount', 'Onaylı giderler'],
  ['pending_amount', 'Bekleyen giderler'],
  ['remaining_amount', 'Kalan bütçe'],
] as const

export function BudgetReport({ budgets, selected, choose }: {
  budgets: Finance[]; selected: Finance | undefined; choose: (currency: string) => void
}) {
  const utilized = selected && budgetUtilization(selected)
  return <Card className="dashboard-panel dashboard-budget">
    <div className="dashboard-section-heading">
      <div><h2>Bütçe özeti</h2><p className="dashboard-detail">Yetkili bütçeler, para birimine göre.</p></div>
      {selected && (budgets.length > 1
        ? <label className="dashboard-currency"><span>Para birimi</span>
          <select value={selected.currency} onChange={(event) => choose(event.currentTarget.value)}>
            {budgets.map(({ currency }) => <option key={currency} value={currency}>{currency}</option>)}
          </select></label>
        : <Badge>{selected.currency}</Badge>)}
    </div>
    {selected && utilized !== undefined ? <>
      {selected.allocated_amount === '0.00' ? <p className="dashboard-detail dashboard-no-allocation">Tahsis edilen tutar sıfır.</p> :
        <figure className="dashboard-budget-figure">
          <figcaption>Tahsis kullanımı <strong>%{utilized.toLocaleString('tr-TR', { maximumFractionDigits: 2 })}</strong></figcaption>
          <div className="dashboard-finance-chart" aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 300, height: 30 }}>
              <BarChart layout="vertical" data={[{ approved: utilized, available: 100 - utilized }]} accessibilityLayer={false}>
                <XAxis hide type="number" domain={[0, 100]} />
                <YAxis hide type="category" />
                <Bar dataKey="approved" stackId="usage" fill="#0b6b62" barSize={18} isAnimationActive={false} />
                <Bar dataKey="available" stackId="usage" fill="#cee8e2" barSize={18} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="dashboard-detail">Onaylı pay ve kullanılabilir tahsis</p>
        </figure>}
      <table className="dashboard-table">
        <caption className="sr-only">{selected.currency} bütçe grafiğinin kesin tutarları</caption>
        <tbody>{ledger.map(([key, label]) => <tr key={key} className={key === 'remaining_amount' ? 'dashboard-balance' : undefined}>
          <th scope="row">{label}</th>
          <td>{formatMoney(selected[key], selected.currency)}</td>
        </tr>)}</tbody>
      </table>
      <p className="dashboard-detail dashboard-budget-note">Bekleyen giderler ayrı gösterilir.</p>
      <Link to="/budgets">Bütçe Yönetimine git</Link>
    </> : <DataState state="empty" message="Görüntülenebilir bütçe yok." />}
  </Card>
}
