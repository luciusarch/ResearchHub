import { useQueries, useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import type { ApiSchemas } from '../../api/generated'
import { Button, FormField, Input, buttonClass } from '../../components/ui/controls'
import { Alert, Badge, Card, DataState, PageHeader } from '../../components/ui/surfaces'
import { NotFound } from '../../pages/Foundation'
import { formatDate } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import '../opportunities/workflow.css'

const statuses = {
  submitted: 'Gönderildi', under_review: 'İncelemede', accepted: 'Kabul edildi', rejected: 'Reddedildi', withdrawn: 'Geri çekildi',
} satisfies Record<ApiSchemas['Application']['status'], string>

type Application = ApiSchemas['Application']

function Records({ auth, items, detail }: { auth: WorkflowSession; items: Application[]; detail?: boolean }) {
  const projectIds = [...new Set(items.map((item) => item.project_id))]
  const opportunityIds = [...new Set(items.map((item) => item.opportunity_id))]
  const projects = useQueries({ queries: projectIds.map((id) => workflowRead(auth, 'get_project', { path: { project_id: id } })) })
  const opportunities = useQueries({ queries: opportunityIds.map((id) => workflowRead(auth, 'get_opportunity', {
    path: { opportunity_id: id }, query: { scope: 'published' },
  })) })
  const projectTitles = new Map(projects.flatMap((result, i) => !result.isError && result.data?.kind === 'ready'
    && result.data.value.id === projectIds[i] ? [[projectIds[i], result.data.value.title] as const] : []))
  const opportunityTitles = new Map(opportunities.flatMap((result, i) => !result.isError && result.data?.kind === 'ready'
    && result.data.value.opportunity_id === opportunityIds[i] ? [[opportunityIds[i], result.data.value.title] as const] : []))
  return <ul className="workflow-grid">{items.map((item) => <li key={item.id}><Card className="workflow-card">
    <div className="workflow-actions"><Badge tone={item.status === 'accepted' ? 'good' : 'neutral'}>{statuses[item.status]}</Badge></div>
    {detail ? <h2>Başvuru bilgileri</h2> : <h2><Link to={`/applications/${item.id}`}>Başvuru #{item.id} <ArrowRight size={15} aria-hidden="true" /></Link></h2>}
    <dl className="workflow-meta">
      <div><dt>Proje</dt><dd>{projectTitles.has(item.project_id) ? <Link to={`/projects/${item.project_id}`}>{projectTitles.get(item.project_id)}</Link> : `Proje #${item.project_id}`}</dd></div>
      <div><dt>Fırsat</dt><dd>{opportunityTitles.get(item.opportunity_id) ?? `Fırsat #${item.opportunity_id}`}</dd></div>
      <div><dt>Gönderim</dt><dd><time dateTime={item.submitted_at}>{formatDate(item.submitted_at, true)}</time></dd></div>
    </dl>
  </Card></li>)}</ul>
}

function ApplicationList(auth: WorkflowSession) {
  const paging = useOffsets()
  const [filters, setFilters] = useState<{ status?: Application['status']; project_id?: string }>({})
  const [issue, setIssue] = useState(false)
  const query = useQuery(workflowRead(auth, 'list_applications', {
    query: { limit: PAGE_SIZE, offset: paging.offset, ...filters },
  }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const status = String(fields.get('status') ?? '')
    const project = String(fields.get('project') ?? '').trim()
    const id = parseId(project)
    setIssue(!!project && !id)
    if (project && !id) return
    setFilters({ status: Object.hasOwn(statuses, status) ? status as Application['status'] : undefined, project_id: id })
    paging.reset()
  }

  return <>
    <PageHeader title="Başvuru Merkezi" description="Yetkili olduğunuz başvuruları ve güncel durumlarını izleyin." />
    <Card className="workflow-card">
      <form className="workflow-filters" onSubmit={apply}>
        <FormField id="application-status" label="Başvuru durumu">
          <select className="input" id="application-status" name="status">
            <option value="">Tüm durumlar</option>
            {Object.entries(statuses).map(([status, title]) => <option key={status} value={status}>{title}</option>)}
          </select>
        </FormField>
        <FormField id="application-project" label="Proje kimliği (isteğe bağlı)">
          <Input id="application-project" name="project" inputMode="numeric" maxLength={19} />
        </FormField>
        <Button type="submit">Filtrele</Button>
        <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>Yenile</Button>
      </form>
      {issue && <Alert>Geçerli bir proje kimliği girin.</Alert>}
    </Card>
    {page ? <>
      {page.items.length ? <Records auth={auth} items={page.items} /> : <Card><DataState state="empty" message={filters.status || filters.project_id
        ? 'Bu filtrelere uyan başvuru bulunamadı.' : 'Görüntüleyebildiğiniz başvuru bulunmuyor.'} /></Card>}
      <Pagination count={page.items.length} noun="başvuru" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />
    </> : <Card><ReadState kind={query.isError ? 'error' : query.data?.kind} missing="Başvurular bu kapsamda kullanılamıyor." retry={() => void query.refetch()} /></Card>}
  </>
}

function ApplicationDetail({ auth, id }: { auth: WorkflowSession; id: string }) {
  const result = useQuery(workflowRead(auth, 'get_application', { path: { application_id: id } }))
  const item = !result.isError && result.data?.kind === 'ready' && result.data.value.id === id ? result.data.value : undefined
  return <>
    <div className="workflow-actions">
      <Link className={buttonClass('ghost')} to="/applications"><ArrowLeft size={16} aria-hidden="true" /> Başvurulara dön</Link>
      <Button variant="outline" disabled={result.isFetching} onClick={() => void result.refetch()}>Başvuruyu yenile</Button>
    </div>
    <PageHeader title={item ? `Başvuru #${id}` : 'Başvuru ayrıntısı'} />
    {item ? <Records auth={auth} items={[item]} detail /> : <Card><ReadState kind={result.isError ? 'error' : result.data?.kind}
      missing="Başvuru bu kapsamda kullanılamıyor." retry={() => void result.refetch()} /></Card>}
  </>
}

export default function ApplicationCenter(auth: WorkflowSession) {
  const { applicationId } = useParams()
  const { pathname } = useLocation()
  const id = parseId(applicationId)
  if (applicationId !== undefined && (!id || pathname !== `/applications/${id}`)) return <NotFound href="/applications" />
  return <div className="workflow">{id ? <ApplicationDetail key={id} auth={auth} id={id} /> : <ApplicationList {...auth} />}</div>
}
