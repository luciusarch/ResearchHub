import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { privateScope } from '../../app/queryClient'
import { Button, buttonClass } from '../../components/ui/controls'
import { Badge, Card, DataState, PageHeader } from '../../components/ui/surfaces'
import { NotFound } from '../../pages/Foundation'
import { formatCount } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels } from '../workspace/data'
import { AdvisorActivity } from './AdvisorActivity'
import { formatMentorTime, MENTOR_ZONE } from './data'
import '../opportunities/workflow.css'
import './mentor.css'

function MentorWorkload({ auth }: { auth: WorkflowSession }) {
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_mentor_workload', { query: { limit: PAGE_SIZE, offset: paging.offset } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const coordinator = auth.identity.roles.includes('coordinator')
  const rows = page?.items.filter((row) => coordinator || row.advisor_id === String(auth.identity.id)) ?? []
  const refresh = () => { void query.refetch() }
  return <>
    <Card className="workflow-card">
      <div className="mentor-heading">
        <h2>Danışman iş yükü</h2>
        <Button variant="outline" onClick={refresh} disabled={query.isFetching}>İş yükünü yenile</Button>
      </div>
      {page ? <>
        {rows.length ? <ul className="mentor-rows">
          {rows.map((row) => <li key={row.advisor_id}>
            <h3>{row.advisor_id === String(auth.identity.id) ? 'Kendi iş yüküm' : 'Danışman #' + row.advisor_id}</h3>
            <dl className="mentor-counts">
              <div><dt>Aktif proje</dt><dd>{formatCount(row.active_project_count)}</dd></div>
              <div><dt>Yaklaşan görüşme</dt><dd>{formatCount(row.upcoming_session_count)}</dd></div>
            </dl>
          </li>)}
        </ul> : <DataState state="empty" message="Bu sayfada görüntülenebilen iş yükü bulunmuyor." />}
        <Pagination count={rows.length} noun="danışman" hasMore={page.has_more} next={pageNext(page, paging.offset)}
          paging={paging} disabled={query.isFetching} />
      </> : <ReadState kind={query.isError ? 'error' : query.data?.kind}
        missing="İş yükü bu kapsamda görüntülenemiyor." retry={refresh} />}
    </Card>
    {auth.identity.roles.includes('advisor') && <AdvisorActivity auth={auth} reloadWorkload={async () => {
      const fresh = await query.refetch()
      return !fresh.isError && fresh.data?.kind === 'ready'
    }} />}
  </>
}

function FeedbackProjects({ auth }: { auth: WorkflowSession }) {
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_projects', { query: { limit: PAGE_SIZE, offset: paging.offset } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const refresh = () => { void query.refetch() }
  return <Card className="workflow-card">
    <div className="mentor-heading">
      <h2>Tamamlanmış proje geri bildirimleri</h2>
      <Button variant="outline" onClick={refresh} disabled={query.isFetching}>Projeleri yenile</Button>
    </div>
    {page ? <>
      {page.items.length ? <ul className="mentor-rows">
        {page.items.map((project) => <li key={project.id}>
          <Link to={'/mentors/' + project.id}>{project.title} <ArrowRight size={15} aria-hidden="true" /></Link>
        </li>)}
      </ul> : <DataState state="empty" message="Bu sayfada erişilebilir proje bulunmuyor." />}
      <Pagination count={page.items.length} noun="proje" hasMore={page.has_more} next={pageNext(page, paging.offset)}
        paging={paging} disabled={query.isFetching} />
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind}
      missing="Projeler bu kapsamda görüntülenemiyor." retry={refresh} />}
  </Card>
}

function ProjectFeedback({ auth, id }: { auth: WorkflowSession; id: string }) {
  const client = useQueryClient()
  const paging = useOffsets()
  const path = { project_id: id }
  const projectQuery = useQuery(workflowRead(auth, 'get_project', { path }))
  const project = !projectQuery.isError && projectQuery.data?.kind === 'ready' && projectQuery.data.value.id === id
    ? projectQuery.data.value : undefined
  const feedback = useQuery({
    ...workflowRead(auth, 'list_completed_mentor_feedback', { path, query: { limit: PAGE_SIZE, offset: paging.offset } }),
    enabled: !!project,
    refetchInterval: 15_000,
  })
  const denied = feedback.data?.kind === 'denied' || feedback.data?.kind === 'missing'
    || projectQuery.data?.kind === 'denied' || projectQuery.data?.kind === 'missing'
  useEffect(() => {
    if (denied) client.removeQueries({
      queryKey: [...privateScope, auth.generation, 'list_completed_mentor_feedback', { path: { project_id: id } }],
      type: 'inactive',
    })
  }, [auth.generation, client, denied, id])
  const page = project && !feedback.isError && !feedback.isFetching && feedback.data?.kind === 'ready' ? feedback.data.value : undefined
  const refresh = () => { void (project ? feedback.refetch() : projectQuery.refetch()) }
  const state = project ? feedback.isFetching ? undefined : feedback.isError ? 'error' : feedback.data?.kind
    : projectQuery.isError || projectQuery.data?.kind === 'ready' ? 'error' : projectQuery.data?.kind
  return <>
    <div><Link className={buttonClass('ghost')} to="/mentors"><ArrowLeft size={16} aria-hidden="true" /> Mentor Merkezi’ne dön</Link></div>
    <PageHeader title="Tamamlanmış proje geri bildirimleri" />
    <Card className="workflow-card">
      {page && project ? <>
        <div className="mentor-heading">
          <div><h2>{project.title}</h2><p>Saat dilimi {MENTOR_ZONE}</p></div>
          <Button variant="outline" onClick={refresh}>Geri bildirimleri yenile</Button>
        </div>
        {page.items.length ? <ul className="mentor-rows">
          {page.items.map((item) => <li key={item.session_id}>
            <h3>Görüşme #{item.session_id}</h3>
            <time dateTime={item.scheduled_at}>{formatMentorTime(item.scheduled_at)}</time>
            <p className="mentor-feedback">{item.feedback ?? 'Geri bildirim eklenmemiş.'}</p>
          </li>)}
        </ul> : <DataState state="empty" message="Bu sayfada tamamlanmış görüşme bulunmuyor." />}
        <Pagination count={page.items.length} noun="görüşme" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />
      </> : <ReadState kind={state} missing="Bu projenin geri bildirimleri görüntülenemiyor." retry={refresh} />}
    </Card>
  </>
}

export default function MentorCenter(auth: WorkflowSession) {
  const { projectId } = useParams()
  const { pathname } = useLocation()
  const id = parseId(projectId)
  if (projectId !== undefined && (!id || pathname !== '/mentors/' + id)) return <NotFound href="/mentors" />
  const advisor = auth.identity.roles.includes('advisor')
  return <div className="workflow mentor-center">
    {id ? <ProjectFeedback key={id} id={id} auth={auth} /> : <>
      <PageHeader title="Mentor Merkezi" />
      {(advisor || auth.identity.roles.includes('coordinator')) && <MentorWorkload auth={auth} />}
      <FeedbackProjects auth={auth} />
    </>}
  </div>
}
