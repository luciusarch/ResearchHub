import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { Button, FormField, Input, buttonClass } from '../../components/ui/controls'
import { Badge, Card, DataState, PageHeader } from '../../components/ui/surfaces'
import { NotFound } from '../../pages/Foundation'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { pageNext, searchValue, workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels } from '../workspace/data'
import { BudgetDetail } from './BudgetDetail'
import '../opportunities/workflow.css'
import './budget.css'

function BudgetProjects(auth: WorkflowSession) {
  const paging = useOffsets()
  const [search, setSearch] = useState<string>()
  const [invalid, setInvalid] = useState(false)
  const query = useQuery(workflowRead(auth, 'list_projects', { query: { limit: 12, offset: paging.offset, q: search } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  return <>
    <PageHeader title="Bütçe Yönetimi" description="Kanonik bütçe raporunu ve yetkili gider kayıtlarını açmak için bir proje seçin." />
    <Card className="workflow-card">
      <form className="budget-search" aria-label="Bütçe projesi ara" onSubmit={(event) => {
        event.preventDefault()
        const value = searchValue(String(new FormData(event.currentTarget).get('q') ?? ''), 120)
        setInvalid(value === null)
        if (value !== null) { setSearch(value); paging.reset() }
      }}>
        <FormField id="budget-search" label="Proje başlığı"><Input id="budget-search" name="q" type="search" maxLength={120} /></FormField>
        <Button type="submit">Ara</Button><Button type="button" variant="outline" onClick={() => void query.refetch()} disabled={query.isFetching}>Yenile</Button>
      </form>
      {invalid && <p role="alert">Proje başlığı aramasını kontrol edin.</p>}
    </Card>
    {page ? <>
      {page.items.length ? <ul className="workflow-grid">{page.items.map((project) => <li key={project.id}>
        <Card className="workflow-card workflow-opportunity">
          <div><Badge>{projectLabels[project.status]}</Badge></div>
          <h2><Link to={`/budgets/${project.id}`}>{project.title} <ArrowRight size={15} aria-hidden="true" /></Link></h2>
        </Card>
      </li>)}</ul> : <Card><DataState state="empty" message="Bu sayfada erişilebilir proje bulunmuyor." /></Card>}
      <Pagination count={page.items.length} noun="proje" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />
    </> : <Card><ReadState kind={query.isError ? 'error' : query.data?.kind}
      missing="Projeler bu kapsamda kullanılamıyor." retry={() => void query.refetch()} /></Card>}
  </>
}

export default function BudgetCenter(auth: WorkflowSession) {
  const { projectId } = useParams()
  const { pathname } = useLocation()
  const id = parseId(projectId)
  if (projectId !== undefined && (!id || pathname !== `/budgets/${id}`)) return <NotFound href="/budgets" />
  return <div className="workflow budget-center">
    {id ? <>
      <div><Link className={buttonClass('ghost')} to="/budgets"><ArrowLeft size={16} aria-hidden="true" /> Bütçe projelerine dön</Link></div>
      <BudgetDetail key={id} auth={auth} id={id} />
    </> : <BudgetProjects {...auth} />}
  </div>
}
