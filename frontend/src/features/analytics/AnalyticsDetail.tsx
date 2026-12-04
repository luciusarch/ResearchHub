import { useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { privateScope } from '../../app/queryClient'
import { Button } from '../../components/ui/controls'
import { Alert, Card, PageHeader } from '../../components/ui/surfaces'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import { ProjectValues, type ProjectReport, unavailable } from './values'
import { available, Stale } from './readState'

export function AnalyticsDetail({ auth, id }: { auth: WorkflowSession; id: string }) {
  const path = { project_id: id }
  const query = useQuery(workflowRead(auth, 'get_project', { path }))
  const project = available(query)
  const client = useQueryClient()
  const kind = query.data?.kind
  useEffect(() => {
    if (kind !== 'denied' && kind !== 'missing' && kind !== 'unavailable') return
    for (const operation of ['get_project_progress', 'get_project_success', 'get_project_budget',
      'list_project_workload', 'list_project_members']) {
      client.removeQueries({ queryKey: [...privateScope, auth.generation, operation, { path: { project_id: id } }] })
    }
  }, [kind, client, auth.generation, id])
  return <>
    <PageHeader title="Proje analitiği" />
    <Link to="/analytics">Analitik özetine dön</Link>
    {project?.id === id ? <>
      <Stale query={query} />
      <Card className="workflow-card">
        <h2>{project.title}</h2>
        <div className="workflow-actions">
          <Link to={'/projects/' + id}>Proje çalışma alanı</Link>
          <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>Proje kapsamını yenile</Button>
        </div>
      </Card>
      <ProjectReports auth={auth} project={project} />
      <TeamWorkload auth={auth} id={id} />
    </> : <Card><ReadState kind={query.isError || project ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind}
      missing="Proje raporu görüntülenemiyor." retry={() => void query.refetch()} /></Card>}
  </>
}

function ProjectReports({ auth, project }: { auth: WorkflowSession; project: Pick<ProjectReport, 'id' | 'status' | 'title'> }) {
  const path = { project_id: project.id }
  const [progress, success, budget] = useQueries({ queries: [
    workflowRead(auth, 'get_project_progress', { path }),
    workflowRead(auth, 'get_project_success', { path }),
    workflowRead(auth, 'get_project_budget', { path }),
  ] })
  const tasks = available(progress)
  const applications = available(success)
  const finance = available(budget)
  const report: ProjectReport = {
    ...project, progress_pct: null, eligible_count: null, done_count: null,
    application_count: null, accepted_count: null, published_avg_score: null, currency: null,
    allocated_amount: null, approved_amount: null, pending_amount: null, remaining_amount: null, utilization_pct: null,
    ...(tasks?.project_id === project.id ? tasks : {}),
    ...(applications?.project_id === project.id ? applications : {}),
    ...(finance?.project_id === project.id ? finance : {}),
  }
  return <Card className="workflow-card analytics-detail">
    <h3>Proje raporları</h3>
    <Button variant="outline" disabled={progress.isFetching || success.isFetching || budget.isFetching}
      onClick={() => void Promise.all([progress.refetch(), success.refetch(), budget.refetch()])}>Raporları yenile</Button>
    {(progress.isPending || success.isPending || budget.isPending) && <p role="status">Raporlar yükleniyor…</p>}
    {([['İlerleme', progress], ['Başarı', success], ['Finans', budget]] as const).map(([name, report]) => (
      <div key={name}>
        <Stale query={report} />
        {report.data?.kind === 'denied' && <p>{name} raporu için yetkiniz yok.</p>}
        {(report.data?.kind === 'unavailable' || (report.isError && !available(report))) &&
          <Alert>{name} raporu şu anda kullanılamıyor.</Alert>}
      </div>
    ))}
    <ProjectValues report={report} />
    {report.currency !== null && <Link to={'/budgets/' + project.id}>Proje bütçesi</Link>}
  </Card>
}

function TeamWorkload({ auth, id }: { auth: WorkflowSession; id: string }) {
  const paging = useOffsets()
  const input = { path: { project_id: id }, query: { limit: PAGE_SIZE, offset: paging.offset } }
  const report = useQuery(workflowRead(auth, 'list_project_workload', input))
  const members = useQuery(workflowRead(auth, 'list_project_members', input))
  const page = available(report)
  const names = new Map(available(members)?.items.map((member) => [member.user_id, member.display_name]))
  return <Card className="workflow-card analytics-team">
    <h3>Ekip iş yükü</h3>
    <Button variant="outline" disabled={report.isFetching} onClick={() => void Promise.all([report.refetch(), members.refetch()])}>Ekip iş yükünü yenile</Button>
    {page ? <>
      <Stale query={report} /><Stale query={members} />
      {page.items.length ? <table className="analytics-table">
        <caption>Aktif proje üyelerinin görevleri</caption>
        <thead><tr><th scope="col">Üye</th><th scope="col">Açık</th><th scope="col">Tamamlanan</th></tr></thead>
        <tbody>{page.items.filter((row) => row.project_id === id).map((row) => <tr key={row.user_id}>
          <th scope="row">{names.get(row.user_id) || 'Üye #' + row.user_id}</th>
          <td>{row.open_count}</td><td>{row.done_count}</td>
        </tr>)}</tbody>
      </table> : <p>Veri yok</p>}
      <Pagination count={page.items.length} noun="üye" paging={paging} disabled={report.isFetching}
        hasMore={page.has_more} next={pageNext(page, paging.offset)} />
    </> : <ReadState kind={report.isError ? 'error' : report.data?.kind === 'ready' ? undefined : report.data?.kind}
      missing={unavailable} retry={() => void report.refetch()} />}
  </Card>
}

export function MentorWorkload({ auth }: { auth: WorkflowSession }) {
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_mentor_workload', { query: { limit: PAGE_SIZE, offset: paging.offset } }))
  const page = available(query)
  return <Card className="workflow-card analytics-mentors">
    <h2>Yetkili danışman iş yükü</h2>
    <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>Danışman iş yükünü yenile</Button>
    {page ? <>
      <Stale query={query} />
      {page.items.length ? <table className="analytics-table">
        <caption>Bu sayfadaki danışmanlar</caption>
        <thead><tr><th scope="col">Danışman</th><th scope="col">Aktif atamalar</th><th scope="col">Yaklaşan görüşmeler</th></tr></thead>
        <tbody>{page.items.map((row) => <tr key={row.advisor_id}>
          <th scope="row">Danışman #{row.advisor_id}</th>
          <td>{row.active_project_count}</td><td>{row.upcoming_session_count}</td>
        </tr>)}</tbody>
      </table> : <p>Veri yok</p>}
      <Pagination count={page.items.length} noun="danışman" paging={paging} disabled={query.isFetching}
        hasMore={page.has_more} next={pageNext(page, paging.offset)} />
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind}
      missing={unavailable} retry={() => void query.refetch()} />}
  </Card>
}
