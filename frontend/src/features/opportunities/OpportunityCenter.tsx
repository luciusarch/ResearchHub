import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, Search } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import type { ApiSchemas } from '../../api/generated'
import { Button, FormField, Input, buttonClass } from '../../components/ui/controls'
import { Alert, Badge, Card, DataState, PageHeader } from '../../components/ui/surfaces'
import { NotFound } from '../../pages/Foundation'
import { formatDate } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from './controls'
import { PAGE_SIZE, pageNext, searchValue, workflowRead, type WorkflowSession } from './data'
import { ApplicationSubmission } from '../applications/ApplicationSubmission'
import './workflow.css'

const scopeNames = { published: 'Yayımlanan fırsatlar', owned: 'Sorumlu olduğum fırsatlar' }
type Scope = keyof typeof scopeNames
const storedStatuses = { draft: 'Taslak', open: 'Açık durumunda', closed: 'Kapalı' }

function OpportunityBadge({ item, scope }: { item: ApiSchemas['Opportunity']; scope: Scope }) {
  if (scope === 'published') return <Badge tone="good">Yayında</Badge>
  return item.status ? <Badge>{storedStatuses[item.status]}</Badge> : <Badge>Sorumlu kapsamı</Badge>
}

function OpportunityList({ auth, scope }: { auth: WorkflowSession; scope: Scope }) {
  const [filters, setFilters] = useState<{ q?: string; category?: string }>({})
  const [issue, setIssue] = useState(false)
  const paging = useOffsets()
  const list = useQuery(workflowRead(auth, 'list_opportunities', {
    query: { limit: PAGE_SIZE, offset: paging.offset, ...filters, scope },
  }))
  const result = !list.isError && list.data?.kind === 'ready' ? list.data.value : undefined

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const q = searchValue(String(fields.get('q') ?? ''), 120)
    const category = searchValue(String(fields.get('category') ?? ''), 100)
    setIssue(q === null || category === null)
    if (q === null || category === null) return
    paging.reset()
    setFilters({ q, category })
  }

  return <>
    <Card className="workflow-card">
      <form className="workflow-filters" role="search" aria-label="Fırsat arama" onSubmit={apply}>
        <FormField id="opportunity-q" label="Başlık veya düzenleyen"><Input id="opportunity-q" name="q" type="search" maxLength={120} /></FormField>
        <FormField id="opportunity-category" label="Kategori (tam eşleşme)"><Input id="opportunity-category" name="category" maxLength={100} /></FormField>
        <Button type="submit"><Search size={16} aria-hidden="true" /> Ara</Button>
        <Button variant="outline" disabled={list.isFetching} onClick={() => void list.refetch()}>Yenile</Button>
      </form>
      {issue && <Alert>Arama alanlarının uzunluğunu ve karakterlerini kontrol edin.</Alert>}
    </Card>
    {result ? <>
      {result.items.length ? <ul className="workflow-grid">
        {result.items.map((item) => <li key={item.opportunity_id}>
          <Card className="workflow-card workflow-opportunity">
            <div className="workflow-actions"><Badge>{item.category}</Badge><OpportunityBadge item={item} scope={scope} /></div>
            <h2><Link to={`/opportunities/${item.opportunity_id}${scope === 'owned' ? '?scope=owned' : ''}`}>{item.title} <ArrowRight size={15} aria-hidden="true" /></Link></h2>
            <p>{item.organizer}</p>
            <dl className="workflow-meta">
              <div><dt>Son başvuru</dt><dd><time dateTime={item.closes_at}>{formatDate(item.closes_at, true)}</time></dd></div>
              <div><dt>Ekip kapasitesi</dt><dd>{item.max_team_size} kişi</dd></div>
            </dl>
          </Card>
        </li>)}
      </ul> : <Card><DataState state="empty" message={filters.q || filters.category ? 'Bu filtrelere uyan fırsat bulunamadı.' : scope === 'owned' ? 'Sorumluluğunuzda görülebilir fırsat yok.' : 'Şu anda yayımlanan fırsat bulunmuyor.'} /></Card>}
      <Pagination count={result.items.length} noun="fırsat" hasMore={result.has_more} next={pageNext(result, paging.offset)} paging={paging} />
    </> : <Card><ReadState kind={list.isError ? 'error' : list.data?.kind} missing="Fırsatlar bu kapsamda kullanılamıyor." retry={() => void list.refetch()} /></Card>}
  </>
}

function OpportunityDetail({ auth, id, scope }: { auth: WorkflowSession; id: string; scope: Scope }) {
  const query = useQuery(workflowRead(auth, 'get_opportunity', { path: { opportunity_id: id }, query: { scope } }))
  const item = !query.isError && query.data?.kind === 'ready' && query.data.value.opportunity_id === id ? query.data.value : undefined
  const refresh = () => { void query.refetch() }
  return <>
    <div className="workflow-actions">
      <Link className={buttonClass('ghost')} to={scope === 'owned' ? '/opportunities?scope=owned' : '/opportunities'}><ArrowLeft size={16} aria-hidden="true" /> Fırsatlara dön</Link>
      <Button variant="outline" disabled={query.isFetching} onClick={refresh}>Fırsatı yenile</Button>
    </div>
    {item ? <>
      <PageHeader title={item.title} description={item.organizer} />
      <Card className="workflow-card">
        <div className="workflow-actions"><Badge>{item.category}</Badge><OpportunityBadge item={item} scope={scope} /></div>
        <dl className="workflow-meta">
          <div><dt>Son başvuru</dt><dd><time dateTime={item.closes_at}>{formatDate(item.closes_at, true)}</time></dd></div>
          <div><dt>Ekip kapasitesi</dt><dd>{item.max_team_size} kişi</dd></div>
          <div><dt>Açılış</dt><dd>{scope === 'owned' && item.opens_at ? <time dateTime={item.opens_at}>{formatDate(item.opens_at, true)}</time> : 'Bu kapsamda sunulmuyor.'}</dd></div>
        </dl>
        <div><h2>Uygunluk koşulları</h2><p>{scope === 'owned' && item.eligibility_text ? item.eligibility_text : 'Bu kapsamda uygunluk koşullarının ayrıntısı sunulmuyor.'}</p></div>
      </Card>
    </> : <><PageHeader title="Fırsat ayrıntısı" /><Card><ReadState kind={query.isError ? 'error' : query.data?.kind} missing="Fırsat bu kapsamda kullanılamıyor." retry={refresh} /></Card></>}
    {scope === 'published' &&
      <ApplicationSubmission key={id} auth={auth} opportunity={item} available={!!item && !query.isFetching} refreshOpportunity={refresh} />}
  </>
}

export default function OpportunityCenter(auth: WorkflowSession) {
  const [search] = useSearchParams()
  const { opportunityId } = useParams()
  const { pathname } = useLocation()
  const canOwn = auth.identity.roles.includes('coordinator')
  const scope: Scope = canOwn && search.get('scope') === 'owned' ? 'owned' : 'published'
  const id = parseId(opportunityId)
  if (opportunityId !== undefined && (!id || pathname !== `/opportunities/${id}`)) return <NotFound href="/opportunities" />
  return <div className="workflow">
    {id ? <OpportunityDetail key={`${id}:${scope}`} auth={auth} id={id} scope={scope} /> : <>
      <PageHeader title="Fırsat Merkezi" description="Araştırma çağrılarını inceleyin ve bağlı projenizle başvuru yapın." />
      {canOwn && <nav className="workflow-actions" aria-label="Fırsat kapsamı">
        {(['published', 'owned'] as const).map((value) => <Link key={value}
          className={buttonClass(scope === value ? 'primary' : 'outline')}
          aria-current={scope === value ? 'page' : undefined}
          to={value === 'owned' ? '/opportunities?scope=owned' : '/opportunities'}>{scopeNames[value]}</Link>)}
      </nav>}
      <OpportunityList key={scope} auth={auth} scope={scope} />
    </>}
  </div>
}
