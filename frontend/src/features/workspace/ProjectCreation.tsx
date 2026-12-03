import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ApiSchemas } from '../../api/generated'
import { privateOperation } from '../../api/operations'
import { invalidateWorkspace, privateMutation } from '../../api/queries'
import { Button, FormField, Input, buttonClass } from '../../components/ui/controls'
import { Alert, Card, DataState } from '../../components/ui/surfaces'
import { formatDate } from '../../utils/format'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, searchValue, workflowRead, type WorkflowSession } from '../opportunities/data'
import { creationBody, TEAM_PAGE, useWriteGuard, writeFailure } from './data'

function OpportunityChoice({ auth, selected, choose, disabled }: {
  auth: WorkflowSession; selected?: ApiSchemas['Opportunity']; choose: (item?: ApiSchemas['Opportunity']) => void; disabled: boolean
}) {
  const [q, setQ] = useState<string>()
  const [issue, setIssue] = useState(false)
  const coordinator = auth.identity.roles.includes('coordinator')
  const student = auth.identity.roles.includes('student')
  const [scope, setScope] = useState<'published' | 'owned'>(student ? 'published' : 'owned')
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_opportunities', { query: { limit: PAGE_SIZE, offset: paging.offset, q, scope } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const choices = page?.items.filter((o) => scope === 'published' || o.status === 'open') ?? []

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = searchValue(String(new FormData(event.currentTarget).get('q') ?? ''), 120)
    setIssue(value === null)
    if (value !== null) { setQ(value); paging.reset(); choose() }
  }

  return <div className="workspace-section">
    <form className="workflow-actions" onSubmit={search} aria-label="Bağlanacak fırsatı ara">
      <FormField id="create-opportunity-query" label="Fırsat başlığı veya düzenleyen"><Input id="create-opportunity-query" name="q" maxLength={120} disabled={disabled} /></FormField>
      {student && coordinator && <FormField id="create-opportunity-scope" label="Fırsat kapsamı">
        <select className="input" id="create-opportunity-scope" disabled={disabled} value={scope} onChange={(e) => {
          setScope(e.target.value === 'owned' ? 'owned' : 'published'); paging.reset(); choose()
        }}><option value="published">Yayımlanan</option><option value="owned">Sorumlu olduğum</option></select>
      </FormField>}
      <Button type="submit" variant="outline" disabled={disabled}>Fırsatları ara</Button>
    </form>
    {issue && <Alert>Arama alanını kontrol edin.</Alert>}
    {page ? <>
      {choices.length ? <FormField id="create-opportunity" label="Bağlanacak fırsat">
        <select className="input workflow-select" id="create-opportunity" value={selected?.opportunity_id ?? ''} disabled={disabled || query.isFetching}
          onChange={(e) => choose(choices.find((o) => o.opportunity_id === e.target.value))}>
          <option value="">Fırsat seçin</option>
          {selected && !choices.some((o) => o.opportunity_id === selected.opportunity_id) &&
            <option value={selected.opportunity_id}>{selected.title}</option>}
          {choices.map((o) => <option key={o.opportunity_id} value={o.opportunity_id}>{o.title} · {o.max_team_size} kişi</option>)}
        </select>
      </FormField> : <DataState state="empty" message="Bu sayfada seçilebilir fırsat yok." />}
      {selected && <p>Ekip kapasitesi: {selected.max_team_size} kişi. Güncel başvuru penceresini veritabanı denetler.</p>}
      <Pagination count={choices.length} noun="fırsat" hasMore={page.has_more} next={pageNext(page, paging.offset)}
        paging={paging} disabled={disabled} />
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind} missing="Fırsatlar bu kapsamda kullanılamıyor." retry={() => void query.refetch()} />}
  </div>
}

export function ProjectCreation({ auth, cancel, refreshList }: { auth: WorkflowSession; cancel: () => void; refreshList: () => void }) {
  const navigate = useNavigate()
  const client = useQueryClient()
  const guard = useWriteGuard(auth)
  const mutation = useMutation(privateMutation(auth.session, auth.generation, 'create_project'))
  const [kind, setKind] = useState<'independent' | 'linked'>('independent')
  const [opportunity, choose] = useState<ApiSchemas['Opportunity']>()
  const [confirm, setConfirm] = useState<ApiSchemas['CreateProject']>()
  const [issue, setIssue] = useState<string>()
  const [uncertain, setUncertain] = useState(false)
  const [committed, setCommitted] = useState<string>()
  const heading = useRef<HTMLHeadingElement>(null)
  const prepare = useRef<HTMLButtonElement>(null)
  const restore = useRef(false)
  const locked = !!confirm || guard.busy || uncertain || !!committed

  useEffect(() => { heading.current?.focus() }, [])
  useEffect(() => {
    if (confirm) document.getElementById('create-project-confirm')?.focus()
    else if (restore.current) { restore.current = false; prepare.current?.focus() }
  }, [confirm])

  function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = creationBody(new FormData(event.currentTarget), opportunity?.opportunity_id)
    if (!body) { setIssue('Proje alanlarını, tarih sırasını ve ekip kapasitesini kontrol edin.'); return }
    setIssue(undefined)
    setConfirm(body)
  }
  async function verifyCreated(id: string, current: () => boolean) {
    const path = { project_id: id }
    const actor = String(auth.identity.id)
    const [project, members] = await Promise.allSettled([
      privateOperation(auth.session, auth.generation, 'get_project', { path }),
      privateOperation(auth.session, auth.generation, 'list_project_members', { path, query: { limit: TEAM_PAGE, offset: 0 } }),
    ])
    if (!current()) return
    if (project.status === 'fulfilled' && project.value.id === id && project.value.status === 'planning'
      && members.status === 'fulfilled' && members.value.items.some((row) => row.user_id === actor && row.member_role === 'leader')) {
      navigate(`/projects/${id}`, { state: { createdProject: id } })
    } else setIssue('Proje kaydedildi. Ayrıntılar ve liderlik şu anda doğrulanamadı.')
  }
  function create() {
    if (!confirm) return
    const body = confirm
    void guard.run(async (current) => {
      let id: string
      try { id = (await mutation.mutateAsync({ body })).project_id } catch (error) {
        if (!current()) return
        const failure = writeFailure(error)
        setConfirm(undefined)
        setUncertain(failure === 'uncertain')
        setIssue({ conflict: 'Proje mevcut durum nedeniyle oluşturulamadı. Fırsat ve giriş bilgilerini yenileyin.',
          denied: 'Bu kapsamda proje oluşturulamıyor.', validation: 'Proje alanlarını kontrol edip yeniden onaylayın.',
          uncertain: 'Proje oluşturmanın sonucu doğrulanamadı. Proje listenizi kontrol edin. Aynı adla birden fazla kayıt olabilir.' }[failure])
        return
      }
      if (!current()) return
      setCommitted(id)
      setConfirm(undefined)
      void invalidateWorkspace(client, auth.generation, 'create', id)
      await verifyCreated(id, current)
    })
  }

  return <Card className="workflow-card">
    <div className="workspace-between"><h2 ref={heading} tabIndex={-1}>Yeni proje</h2>
      <Button variant="ghost" onClick={cancel} disabled={guard.busy}>Formu kapat</Button></div>
    {issue && <Alert>{issue}</Alert>}
    {committed ? <>
      <Alert tone="info">Proje oluşturuldu. Proje #{committed}</Alert>
      <div className="workflow-actions"><Link className={buttonClass('outline')} to={`/projects/${committed}`}>Projeyi görüntüle</Link>
        <Button variant="outline" pending={guard.busy} onClick={() => void guard.run((current) => verifyCreated(committed, current))}>Ayrıntıları tekrar oku</Button></div>
    </> : <>
      <form id="project-create-fields" className="workspace-section" onSubmit={review}>
        <fieldset className="workspace-section" disabled={locked}>
          <FormField id="create-title" label="Proje adı"><Input name="title" id="create-title" maxLength={256} required /></FormField>
          <FormField id="create-summary" label="Proje özeti">
            <textarea className="input workspace-summary" name="summary" id="create-summary" maxLength={4000} required rows={3} />
          </FormField>
          <div className="workspace-fields">
            <FormField id="create-kind" label="Proje türü"><select id="create-kind" name="kind" className="input" value={kind}
              onChange={(e) => { setKind(e.target.value === 'linked' ? 'linked' : 'independent'); choose(undefined) }}>
              <option value="independent">Bağımsız proje</option><option value="linked">Araştırma fırsatına bağlı proje</option>
            </select></FormField>
            {kind === 'independent' && <FormField id="create-capacity" label="Bağımsız ekip kapasitesi">
              <Input id="create-capacity" name="capacity" type="number" min={1} max={2147483647} step={1} required />
            </FormField>}
            <FormField id="create-starts" label="Başlangıç tarihi ve saati"><Input id="create-starts" name="starts" type="datetime-local" required /></FormField>
            <FormField id="create-target" label="Hedef bitiş tarihi ve saati (isteğe bağlı)"><Input id="create-target" name="target" type="datetime-local" /></FormField>
          </div>
        </fieldset>
      </form>
      {kind === 'linked' && <OpportunityChoice auth={auth} selected={opportunity} choose={choose} disabled={locked} />}
      {uncertain ? <div className="workflow-actions">
        <Button variant="outline" onClick={refreshList}>Proje listesini yenile</Button>
        <Button variant="outline" onClick={() => { setUncertain(false); setIssue(undefined) }}>Yeni gönderime hazırlan</Button>
      </div> : !confirm && <div><Button ref={prepare} disabled={guard.busy} type="submit" form="project-create-fields">Oluşturmaya hazırlan</Button></div>}
      {confirm && <section className="workflow-confirm" aria-labelledby="create-project-confirm">
        <h3 id="create-project-confirm" tabIndex={-1}>Proje oluşturmayı onayla</h3>
        <p><strong>{confirm.title}</strong> · {formatDate(confirm.starts_at, true)}</p>
        <p>{confirm.opportunity_id ? opportunity?.title : `Bağımsız proje, ekip kapasitesi ${confirm.independent_team_limit}`}</p>
        <p>Proje planlama durumunda açılır. Veritabanı güncel izin ve kapasiteyi denetler.</p>
        <div className="workflow-actions"><Button onClick={create} pending={guard.busy}>Projeyi oluştur</Button>
          <Button variant="outline" disabled={guard.busy} onClick={() => { restore.current = true; setConfirm(undefined) }}>Vazgeç</Button></div>
      </section>}
    </>}
  </Card>
}
