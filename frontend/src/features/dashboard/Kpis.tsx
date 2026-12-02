import { BellRing, FolderKanban, ListTodo, Wallet, type LucideIcon } from 'lucide-react'
import { Card } from '../../components/ui/surfaces'
import { formatCount, formatMoney } from '../../utils/format'
import type { Dashboard, Finance } from './data'

const metrics = [
  { field: 'visible_active_project_count', label: 'Aktif projeler', detail: 'Erişiminiz kapsamındaki projeler', icon: FolderKanban },
  { field: 'visible_open_task_count', label: 'Açık görevler', detail: 'Görüntüleyebildiğiniz açık görevler', icon: ListTodo },
  { field: 'open_opportunity_count', label: 'Açık araştırma fırsatları', detail: 'Başvuru penceresi açık fırsatlar', icon: BellRing },
] as const

function Metric({ label, value, detail, icon: Icon, financial = false }: {
  label: string; value: string; detail: string; icon: LucideIcon; financial?: boolean
}) {
  return <Card className={`dashboard-kpi${financial ? ' dashboard-kpi--financial' : ''}`}>
    <div className="dashboard-kpi-top">
      <h2>{label}</h2>
      <span className="dashboard-kpi-icon"><Icon size={17} aria-hidden="true" /></span>
    </div>
    <strong data-testid={label}>{value}</strong>
    <p>{detail}</p>
  </Card>
}

export function Kpis({ data, budget }: { data: Dashboard; budget: Finance | undefined }) {
  return <section aria-label="Özet göstergeler" className="dashboard-kpis">
    {metrics.map(({ field, label, detail, icon }) =>
      <Metric key={field} label={label} value={formatCount(data[field])} detail={detail} icon={icon} />,
    )}
    <Metric label="Kalan araştırma bütçesi"
      value={budget ? formatMoney(budget.remaining_amount, budget.currency) : '—'}
      detail={budget ? `${budget.currency} · Yetkili bütçe toplamı` : 'Görüntülenebilir bütçe yok'}
      icon={Wallet} financial />
  </section>
}
