import { useQuery } from '@tanstack/react-query'
import { ArrowRight, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert, Badge, Card, DataState, PageHeader } from '../../components/ui/surfaces'
import { NotFound } from '../../pages/Foundation'
import { formatDate } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, searchValue, workflowRead, type WorkflowSession } from '../opportunities/data'
import { ProjectCreation } from './ProjectCreation'
import { ProjectWorkspace } from './ProjectWorkspace'
import { projectLabels, type Project } from './data'
import '../opportunities/workflow.css'
import './workspace.css'

function ProjectList(auth: WorkflowSession) {
  const mayCreate = auth.identity.roles.some((role) => role === 'student' || role === 'coordinator')
  const [creating, setCreating] = useState(false)
  const [filters, setFilters] = useState<{ q?: string; status?: Project['status'] }>({})
  const [issue, setIssue] = useState(false)
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_projects', { query: { limit: PAGE_SIZE, offset: paging.offset, ...filters } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const refresh = () => { void query.refetch() }

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const q = searchValue(String(form.get('q') ?? ''), 120)
    const status = String(form.get('status') ?? '')
    setIssue(q === null)
    if (q === null) return
    paging.reset()
    setFilters({ q, status: Object.hasOwn(projectLabels, status) ? status as Project['status'] : undefined })
  }

  return <>
    <div className="workspace-between">
      <PageHeader title="Projelerim" description="Yetkili olduğunuz araştırma projelerini inceleyin." />
      {mayCreate && !creating && <Button onClick={() => setCreating(true)}><Plus size={16} aria-hidden="true" /> Yeni proje</Button>}
    </div>
    {mayCreate && creating && <ProjectCreation auth={auth} cancel={() => setCreating(false)} refreshList={refresh} />}
    <Card className="workflow-card">
      <form className="workflow-filters" aria-label="Proje arama" onSubmit={filter}>
        <FormField id="projects-query" label="Proje başlığı"><Input id="projects-query" name="q" type="search" maxLength={120} /></FormField>
        <FormField id="projects-status" label="Proje durumu"><select id="projects-status" name="status" className="input">
          <option value="">Tüm durumlar</option>
          {Object.entries(projectLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></FormField>
        <Button type="submit">Ara</Button>
        <Button variant="outline" disabled={query.isFetching} onClick={refresh}>Yenile</Button>
      </form>
      {issue && <Alert>Proje başlığı aramasını kontrol edin.</Alert>}
    </Card>
    {page ? <>
      {page.items.length ? <ul className="workflow-grid">{page.items.map((item) => <li key={item.id}>
        <Card className="workflow-card workflow-opportunity">
          <div className="workflow-actions"><Badge tone={item.status === 'active' ? 'good' : 'neutral'}>{projectLabels[item.status]}</Badge>
            {item.opportunity_id && <Badge>Fırsata bağlı</Badge>}</div>
          <h2><Link to={`/projects/${item.id}`}>{item.title} <ArrowRight size={15} aria-hidden="true" /></Link></h2>
          <p className="workspace-preview">{item.summary}</p>
          <dl className="workflow-meta"><div><dt>Başlangıç</dt><dd>{formatDate(item.starts_at, true)}</dd></div>
            <div><dt>Hedef bitiş</dt><dd>{item.target_end_at ? formatDate(item.target_end_at, true) : 'Belirtilmemiş'}</dd></div></dl>
        </Card>
      </li>)}</ul> : <Card><DataState state="empty" message={filters.q || filters.status ? 'Bu filtrelere uyan proje bulunamadı.' : 'Görüntüleyebildiğiniz proje bulunmuyor.'} /></Card>}
      <Pagination count={page.items.length} noun="proje" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />
    </> : <Card><ReadState kind={query.isError ? 'error' : query.data?.kind} missing="Projeler bu kapsamda kullanılamıyor." retry={refresh} /></Card>}
  </>
}

export default function ProjectCenter(auth: WorkflowSession) {
  const { projectId } = useParams()
  const { pathname } = useLocation()
  const id = parseId(projectId)
  if (projectId !== undefined && (!id || pathname !== `/projects/${id}`)) return <NotFound href="/projects" />
  return <div className="workflow workspace">{id ? <ProjectWorkspace key={id} auth={auth} id={id} /> : <ProjectList {...auth} />}</div>
}
