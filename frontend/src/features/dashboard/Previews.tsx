import { ArrowRight, CalendarDays } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { ApiSchemas } from '../../api/generated'
import { Button } from '../../components/ui/controls'
import { Alert, Badge, Card, DataState } from '../../components/ui/surfaces'
import { navigation } from '../../routes/navigation'
import { formatCount, formatDate, formatPercent } from '../../utils/format'
import type { Dashboard } from './data'

export type Titles = ReadonlyMap<string, string>

function ProjectLabel({ id, titles }: { id: string; titles: Titles }) {
  const title = titles.get(id)
  return title ? <Link className="dashboard-project-link" to={`/projects/${id}`}>{title}</Link>
    : <span>Proje #{id}</span>
}

export function ProjectProgress({ rows, titles }: { rows: Dashboard['project_progress']; titles: Titles }) {
  return <Card className="dashboard-panel">
    <h2>Proje ilerlemesi</h2>
    <p className="dashboard-detail">En çok 5 yetkili proje, proje kimliğine göre.</p>
    {rows.length ? <ul className="dashboard-rows">
      {rows.map((row) => <li key={row.project_id} data-testid={`progress-${row.project_id}`}>
        <div className="dashboard-progress-title">
          <strong><ProjectLabel id={row.project_id} titles={titles} /></strong>
          <span>{formatPercent(row.progress_pct)}</span>
        </div>
        <progress className="dashboard-progress" max={100} value={Number(row.progress_pct)}
          aria-label={`Proje #${row.project_id} ilerlemesi`} aria-valuetext={formatPercent(row.progress_pct)} />
        <p className="dashboard-detail">{formatCount(row.done_count)} / {formatCount(row.eligible_count)} uygun görev tamamlandı</p>
      </li>)}
    </ul> : <DataState state="empty" message="Görüntülenebilir ilerleme kaydı yok." />}
  </Card>
}

const priorities = { low: 'Düşük', normal: 'Normal', high: 'Yüksek' } as const
const taskStatus = {
  todo: 'Yapılacak', in_progress: 'Devam ediyor', review: 'İncelemede', done: 'Tamamlandı',
  cancelled: 'İptal edildi', archived: 'Arşivlendi',
} as const

export function UpcomingTasks({ tasks, titles }: { tasks: Dashboard['upcoming_tasks']; titles: Titles }) {
  return <Card className="dashboard-panel">
    <h2>Yaklaşan görevler</h2>
    <p className="dashboard-detail">Tarihi yaklaşan, görebildiğiniz en çok 5 açık görev.</p>
    {tasks.length ? <ul className="dashboard-rows">
      {tasks.map((task) => <li key={task.id} className="dashboard-task">
        <div className="dashboard-task-main">
          <strong>{task.title}</strong>
          <p className="dashboard-detail"><ProjectLabel id={task.project_id} titles={titles} /></p>
          <span className="dashboard-task-date">
            <CalendarDays size={14} aria-hidden="true" />
            {task.due_at ? <time dateTime={task.due_at}>{formatDate(task.due_at, true)}</time> : 'Tarih belirtilmedi'}
          </span>
        </div>
        <div className="dashboard-task-state">
          <Badge tone={task.priority === 'high' ? 'planned' : 'neutral'}>{priorities[task.priority]} öncelik</Badge>
          <span>{taskStatus[task.status]}</span>
        </div>
      </li>)}
    </ul> : <DataState state="empty" message="Yaklaşan görünür görev yok." />}
  </Card>
}

export function OpportunityPreview({ rows, issue, refreshing, retry }: {
  rows: ApiSchemas['Opportunity'][] | undefined
  issue?: 'denied' | 'invalid' | 'unavailable'
  refreshing: boolean
  retry: () => void
}) {
  return <Card className="dashboard-panel">
    <div className="dashboard-section-heading">
      <div><h2>Fırsat önizlemesi</h2>
        <p className="dashboard-detail">Başvuru penceresi açık, son tarihe göre en çok 3 fırsat.</p></div>
      <Link to={navigation.opportunities.path} className="dashboard-panel-link">Fırsat Merkezi <ArrowRight size={15} aria-hidden="true" /></Link>
    </div>
    {rows && issue === 'unavailable' && <Alert>Fırsatlar güncellenemedi. Önceki liste gösteriliyor.</Alert>}
    {rows ? rows.length > 0 ? <ul className="dashboard-opportunities">
      {rows.map((row) => <li key={row.opportunity_id}>
        <Badge>{row.category}</Badge>
        <h3>{row.title}</h3>
        <p>{row.organizer}</p>
        <div className="dashboard-opportunity-meta">
          <time dateTime={row.closes_at}>{formatDate(row.closes_at)}</time>
          <span>{formatCount(row.max_team_size)} kişilik ekip</span>
        </div>
      </li>)}
    </ul> : <DataState state="empty" message="Başvuruya açık fırsat bulunmuyor." />
      : issue === 'denied' ? <DataState state="denied" />
        : issue ? <DataState state="error" message={issue === 'invalid' ? 'Fırsat yanıtı doğrulanamadı.' : 'Fırsat önizlemesi alınamadı.'} retry={retry} />
          : <DataState state="loading" />}
    {rows && issue === 'unavailable' && <Button variant="outline" aria-disabled={refreshing} onClick={retry}>Tekrar dene</Button>}
  </Card>
}
