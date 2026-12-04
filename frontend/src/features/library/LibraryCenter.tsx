import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { Button, FormField, Input, buttonClass } from '../../components/ui/controls'
import { Alert, Badge, Card, DataState, PageHeader } from '../../components/ui/surfaces'
import { tr } from '../../i18n/tr'
import { NotFound } from '../../pages/Foundation'
import { navigation } from '../../routes/navigation'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, searchValue, workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels } from '../workspace/data'
import { libraryRead, type Resource } from './data'
import '../opportunities/workflow.css'
import './library.css'

function LibrarySearch({ id, label, apply, refresh, fetching }: {
  id: string; label: string; apply: (q?: string) => void; refresh: () => void; fetching: boolean
}) {
  const [invalid, setInvalid] = useState(false)
  return <Card className="workflow-card">
    <form className="library-search" aria-label={label} onSubmit={(event) => {
      event.preventDefault()
      const value = searchValue(String(new FormData(event.currentTarget).get('q') ?? ''), 120)
      setInvalid(value === null)
      if (value !== null) apply(value)
    }}>
      <FormField id={id} label={label}><Input id={id} type="search" name="q" maxLength={120} /></FormField>
      <Button type="submit">Ara</Button>
      <Button variant="outline" disabled={fetching} onClick={refresh}>Yenile</Button>
    </form>
    {invalid && <Alert>Arama metnini kontrol edin.</Alert>}
  </Card>
}

function LibraryProjects(auth: WorkflowSession) {
  const paging = useOffsets()
  const [q, setSearch] = useState<string>()
  const query = useQuery(workflowRead(auth, 'list_projects', { query: { limit: PAGE_SIZE, offset: paging.offset, q } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const refresh = () => { void query.refetch() }
  return <>
    <PageHeader title={tr.nav.library} description="Kaynaklarını incelemek için erişebildiğiniz bir projeyi seçin." />
    <LibrarySearch id="library-project-search" label="Proje başlığı" apply={(value) => { setSearch(value); paging.reset() }}
      refresh={refresh} fetching={query.isFetching} />
    {page ? <>
      {page.items.length ? <ul className="workflow-grid">{page.items.map((project) => <li key={project.id}>
        <Card className="workflow-card workflow-opportunity">
          <div><Badge tone={project.status === 'active' ? 'good' : 'neutral'}>{projectLabels[project.status]}</Badge></div>
          <h2><Link to={navigation.library.path + '/' + project.id}>{project.title} <ArrowRight size={15} aria-hidden="true" /></Link></h2>
        </Card>
      </li>)}</ul> : <Card><DataState state="empty" message="Görüntüleyebildiğiniz proje bulunamadı." /></Card>}
      <Pagination count={page.items.length} noun="proje" hasMore={page.has_more} next={pageNext(page, paging.offset)}
        paging={paging} disabled={query.isFetching} />
    </> : <Card><ReadState kind={query.isError ? 'error' : query.data?.kind}
      missing="Projeler bu kapsamda kullanılamıyor." retry={refresh} /></Card>}
  </>
}

function LibrarySummary({ items }: { items: Resource[] }) {
  return <Card className="workflow-card">
    <h2>Bu sayfanın özeti</h2>
    <dl className="library-summary">
      <div><dt>Gösterilen kaynaklar</dt><dd>{items.length}</dd></div>
      <div><dt>DOI içeren kaynaklar</dt><dd>{items.filter((item) => !!item.doi?.trim()).length}</dd></div>
      <div><dt>Yalnızca bağlantı içeren kaynaklar</dt><dd>{items.filter((item) => !item.doi?.trim() && !!item.url?.trim()).length}</dd></div>
    </dl>
  </Card>
}

function ResourceCard({ resource }: { resource: Resource }) {
  const { title, doi, url, notes } = resource
  return <Card className="workflow-card workflow-opportunity">
    <h2>{title}</h2>
    <dl className="library-fields">
      {doi && <div><dt>DOI</dt><dd>{doi}</dd></div>}
      {url && <div><dt>Kaynak bağlantısı</dt><dd>{url}</dd></div>}
    </dl>
    {notes && <p className="library-notes">{notes.length > 160 ? notes.slice(0, 160) + '…' : notes}</p>}
    <details className="library-detail"><summary>Ayrıntılar<span className="sr-only">: {title}</span></summary>
      <dl className="library-fields">
        <div><dt>Kaynak kimliği</dt><dd>{resource.id}</dd></div>
        <div><dt>Düzenleme sürümü</dt><dd>{resource.edit_version}</dd></div>
        <div><dt>Notlar</dt><dd className="library-notes">{notes || 'Not eklenmemiş.'}</dd></div>
      </dl>
    </details>
  </Card>
}

function ProjectLibrary({ auth, id }: { auth: WorkflowSession; id: string }) {
  const paging = useOffsets()
  const [q, setSearch] = useState<string>()
  const path = { project_id: id }
  const context = useQuery(workflowRead(auth, 'get_project', { path }))
  const project = !context.isError && context.data?.kind === 'ready' && context.data.value.id === id ? context.data.value : undefined
  const query = useQuery({ ...libraryRead(auth, id, paging.offset, q), enabled: !!project })
  const page = project && !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const refresh = () => { void (project ? query.refetch() : context.refetch()) }

  return <>
    <div><Link className={buttonClass('ghost')} to={navigation.library.path}>
      <ArrowLeft size={16} aria-hidden="true" /> Kütüphane projelerine dön
    </Link></div>
    <PageHeader title={tr.nav.library} />
    {project ? <>
      <Card className="workflow-card">
        <div className="library-heading"><h2>{project.title}</h2><Badge>{projectLabels[project.status]}</Badge></div>
        <p>{project.summary}</p>
      </Card>
      <LibrarySearch id="library-resource-search" label="Başlık veya DOI ara" apply={(value) => { setSearch(value); paging.reset() }}
        refresh={refresh} fetching={query.isFetching} />
      {page ? <>
        <LibrarySummary items={page.items} />
        {page.items.length ? <ul className="workflow-grid" aria-label="Kaynaklar">
          {page.items.map((resource) => <li key={resource.id}><ResourceCard resource={resource} /></li>)}
        </ul> : <Card><DataState state="empty"
          message={q ? 'Aramanıza uyan kaynak bulunamadı.' : 'Bu sayfada kaynak bulunamadı.'} /></Card>}
        <Pagination count={page.items.length} noun="kaynak" hasMore={page.has_more} next={pageNext(page, paging.offset)}
          paging={paging} disabled={query.isFetching} />
      </> : <Card><ReadState kind={query.isError ? 'error' : query.data?.kind}
        missing="Bu projenin kaynakları görüntülenemiyor." retry={refresh} /></Card>}
    </> : <Card><ReadState kind={context.isError || context.data?.kind === 'ready' ? 'error' : context.data?.kind}
      missing="Bu proje görüntülenemiyor." retry={refresh} /></Card>}
  </>
}

export default function LibraryCenter(auth: WorkflowSession) {
  const { projectId } = useParams()
  const { pathname } = useLocation()
  const id = parseId(projectId)
  if (projectId !== undefined && (!id || pathname !== navigation.library.path + '/' + id)) {
    return <NotFound href={navigation.library.path} />
  }
  return <div className="workflow library-center">
    {id ? <ProjectLibrary key={id} auth={auth} id={id} /> : <LibraryProjects {...auth} />}
  </div>
}
