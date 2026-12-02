import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { ApiSchemas } from '../../api/generated'
import { ApiError } from '../../api/http'
import { privateOperation } from '../../api/operations'
import { invalidateApplication, privateMutation } from '../../api/queries'
import { Button, buttonClass } from '../../components/ui/controls'
import { Alert, Badge, Card } from '../../components/ui/surfaces'
import { workflowRead, type WorkflowSession } from '../opportunities/data'
import { matchesOpportunity, ProjectPicker } from './ProjectPicker'

type Application = ApiSchemas['Application']
type Target = { projectId: string; opportunityId: string }
type Outcome =
  | { kind: 'uncertain' | 'conflict' | 'unconfirmed' | 'denied' | 'read-error' | 'changed' }
  | { kind: 'committed'; id: string; record?: Application }
  | { kind: 'existing'; record: Application }

const sameTarget = (application: Application, target: Target) =>
  application.project_id === target.projectId && application.opportunity_id === target.opportunityId

function applicationQuery(auth: WorkflowSession, projectId: string) {
  return workflowRead(auth, 'list_applications', { query: { limit: 12, project_id: projectId } })
}

function OutcomePanel({ outcome, reconcile, retryRead, reset, busy }: {
  outcome: Outcome; reconcile: () => void; retryRead: () => void; reset: () => void; busy: boolean
}) {
  if (outcome.kind === 'committed' || outcome.kind === 'existing') {
    const isNew = outcome.kind === 'committed'
    const id = isNew ? outcome.id : outcome.record.id
    return <div className="workflow-confirm">
      <Alert tone="info">{isNew ? 'Başvurunuz gönderildi.' : 'Bu proje için gönderilmiş başvuru bulundu.'} Başvuru #{id}</Alert>
      {isNew && !outcome.record && <Alert>Gönderim kaydedildi. Başvurunun ayrıntıları henüz okunamadı.</Alert>}
      <div className="workflow-actions">
        <Link className={buttonClass('outline')} to={`/applications/${id}`}>Başvuruyu görüntüle</Link>
        {isNew && !outcome.record && <Button variant="outline" pending={busy} onClick={retryRead}>Ayrıntıları tekrar oku</Button>}
      </div>
    </div>
  }
  const message = {
    uncertain: 'Başvurunun sonucu doğrulanamadı. Tekrar göndermeden önce başvuru kayıtlarınızı kontrol edin.',
    conflict: 'Başvuru mevcut durum nedeniyle oluşturulamadı. Fırsat ve başvuru bilgilerini kontrol edin.',
    unconfirmed: 'Son yetkili okumada bu proje için başvuru görülmedi. Önceki isteğin sonradan tamamlanması mümkündür.',
    denied: 'Bu kapsamda işlem veya doğrulama tamamlanamadı.',
    'read-error': 'Başvuru kayıtları şu anda doğrulanamadı.',
    changed: 'Proje ve liderlik bilgileri yeniden doğrulanamadı. Güncel bilgileri kontrol edin.',
  }[outcome.kind]
  return <div className="workflow-confirm">
    <Alert>{message}</Alert>
    <div className="workflow-actions">
      {['uncertain', 'conflict', 'unconfirmed', 'read-error'].includes(outcome.kind) &&
        <Button variant="outline" pending={busy} onClick={reconcile}>Başvuru kayıtlarını kontrol et</Button>}
      {['unconfirmed', 'changed', 'denied'].includes(outcome.kind) &&
        <Button variant="outline" disabled={busy} onClick={reset}>Yeni gönderime hazırlan</Button>}
    </div>
  </div>
}

export function ApplicationSubmission({ auth, opportunity, available, refreshOpportunity }: {
  auth: WorkflowSession; opportunity?: ApiSchemas['Opportunity']; available: boolean; refreshOpportunity: () => void
}) {
  const [selected, select] = useState<string>()
  const [confirming, setConfirming] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>()
  const [busy, setBusy] = useState(false)
  const activeTarget = useRef<Target | undefined>(undefined)
  const pending = useRef(false)
  const mounted = useRef(false)
  const confirmHeading = useRef<HTMLHeadingElement>(null)
  const prepare = useRef<HTMLButtonElement>(null)
  const returnFocus = useRef(false)
  const client = useQueryClient()
  const mutation = useMutation(privateMutation(auth.session, auth.generation, 'submit_application'))
  const project = useQuery({ ...workflowRead(auth, 'get_project', { path: { project_id: selected ?? '' } }), enabled: !!selected && !!opportunity })
  const members = useQuery({ ...workflowRead(auth, 'list_project_members', { path: { project_id: selected ?? '' }, query: { limit: 25 } }), enabled: !!selected && !!opportunity })
  const applications = useQuery({ ...applicationQuery(auth, selected ?? ''), enabled: !!selected && !!opportunity })
  const actor = String(auth.identity.id)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  useEffect(() => {
    if (confirming) confirmHeading.current?.focus()
    else if (returnFocus.current) {
      returnFocus.current = false
      prepare.current?.focus()
    }
  }, [confirming])

  const current = () => {
    const state = auth.session.snapshot()
    return mounted.current && state.phase === 'authenticated' && state.generation === auth.generation
  }
  const selectedProject = !project.isError && project.data?.kind === 'ready' && project.data.value.id === selected ? project.data.value : undefined
  const membership = !!selectedProject && !members.isError && members.data?.kind === 'ready' ? members.data.value.items.find((item) => item.user_id === actor) : undefined
  const visibleApplications = !applications.isError && applications.data?.kind === 'ready' ? applications.data.value : undefined
  const existing = opportunity && selected && visibleApplications
    ? visibleApplications.items.find((record) => sameTarget(record, { projectId: selected, opportunityId: opportunity.opportunity_id })) : undefined
  const checking = !!selected && [project, members, applications].some((read) => read.isPending || read.isFetching)
  const ready = available && !!opportunity && !!selectedProject && matchesOpportunity(selectedProject, opportunity.opportunity_id)
    && (membership || undefined)?.member_role === 'leader' && !!visibleApplications && !visibleApplications.has_more && !existing && !checking

  async function readCommitted(id: string, target: Target) {
    const record = await privateOperation(auth.session, auth.generation, 'get_application', { path: { application_id: id } }).catch(() => undefined)
    if (current()) setOutcome({ kind: 'committed', id, record: record?.id === id && sameTarget(record, target) ? record : undefined })
  }

  async function reconcile(target: Target, fromConflict = false) {
    try {
      const result = await privateOperation(auth.session, auth.generation, 'list_applications', { query: { project_id: target.projectId, limit: 12 } })
      if (!current()) return
      const found = result.items.find((row) => sameTarget(row, target))
      if (found) {
        setOutcome({ kind: 'existing', record: found })
        void invalidateApplication(client, auth.generation, target.projectId, found.id)
      } else if (!fromConflict) setOutcome({ kind: result.has_more ? 'read-error' : 'unconfirmed' })
    } catch (error) {
      if (!current() || fromConflict) return
      setOutcome({ kind: error instanceof ApiError && ['forbidden', 'missing'].includes(error.kind) ? 'denied' : 'read-error' })
    }
  }

  async function run(action: () => Promise<void>) {
    if (pending.current || !current()) return
    pending.current = true
    setBusy(true)
    try { await action() } finally {
      pending.current = false
      if (current()) setBusy(false)
    }
  }

  function submit() {
    if (!ready || !selected || !opportunity) return
    const target = { projectId: selected, opportunityId: opportunity.opportunity_id }
    void run(async () => {
      const [p, m, a] = await Promise.all([project.refetch(), members.refetch(), applications.refetch()])
      if (!current()) return
      const projectResult = p.data?.kind === 'ready' ? p.data.value : undefined
      if (p.isError || m.isError || a.isError || projectResult?.id !== target.projectId
        || !matchesOpportunity(projectResult, target.opportunityId)
        || m.data?.kind !== 'ready' || !m.data.value.items.some((row) => row.user_id === actor && row.member_role === 'leader')
        || a.data?.kind !== 'ready' || a.data.value.has_more) {
        setConfirming(false)
        setOutcome({ kind: 'changed' })
        return
      }

      activeTarget.current = target
      setConfirming(false)
      const prior = a.data.value.items.find((row) => sameTarget(row, target))
      if (prior) { setOutcome({ kind: 'existing', record: prior }); return }
      let id: string
      try {
        const response = await mutation.mutateAsync({ path: { project_id: target.projectId }, body: {} })
        if (!current()) return
        id = response.application_id
      } catch (error) {
        if (!current()) return
        if (error instanceof ApiError && error.kind === 'conflict') {
          setOutcome({ kind: 'conflict' })
          refreshOpportunity()
          void project.refetch()
          await reconcile(target, true)
        } else if (error instanceof ApiError && ['forbidden', 'missing', 'validation', 'throttled'].includes(error.kind)) {
          setOutcome({ kind: 'denied' })
          refreshOpportunity()
          void project.refetch()
        } else setOutcome({ kind: 'uncertain' })
        return
      }
      setOutcome({ kind: 'committed', id })
      void invalidateApplication(client, auth.generation, target.projectId, id)
      await readCommitted(id, target)
    })
  }

  if (!opportunity && !outcome && !busy) return null
  return <Card className="workflow-card">
    <h2>Projeyle başvur</h2>
    {busy && <p role="status">Başvuru işlemi sürüyor.</p>}
    {outcome ? <OutcomePanel outcome={outcome} busy={busy}
      reset={() => { setOutcome(undefined); setConfirming(false); select(undefined); activeTarget.current = undefined; refreshOpportunity() }}
      reconcile={() => { const target = activeTarget.current; if (target) void run(() => reconcile(target)) }}
      retryRead={() => { const target = activeTarget.current; if (target && outcome.kind === 'committed') void run(() => readCommitted(outcome.id, target)) }} />
    : opportunity && <>
      <p>Etkin lideri olduğunuz, bu fırsata bağlı planlanan veya aktif bir proje seçin.</p>
      {!busy && <ProjectPicker auth={auth} opportunityId={opportunity.opportunity_id} selected={selected} choose={(id) => { select(id); setConfirming(false) }} />}
      {selected && (checking ? <p role="status">Proje, üyelik ve başvuru kayıtları denetleniyor.</p> : <>
        <div className="workflow-actions">
          {selectedProject && matchesOpportunity(selectedProject, opportunity.opportunity_id) && <Badge>Bağlı proje</Badge>}
          {(membership || undefined)?.member_role === 'leader' ? <Badge tone="good">Aktif liderlik doğrulandı</Badge>
            : <Badge>{membership ? 'Aktif lider değilsiniz' : 'Aktif liderlik doğrulanamadı'}</Badge>}
        </div>
        {existing ? <Alert tone="info">Bu proje için mevcut başvuru var. <Link to={`/applications/${existing.id}`}>Başvuru #{existing.id}</Link></Alert>
          : !ready && <p>Gönderime hazırlık güncel yetkili okumalarla doğrulanamadı.</p>}
      </>)}
      {confirming && ready && !outcome && <section className="workflow-confirm" aria-labelledby="confirm-application">
        <h3 id="confirm-application" ref={confirmHeading} tabIndex={-1}>Gönderimi onayla</h3>
        <p><strong>{selectedProject?.title}</strong> projesiyle <strong>{opportunity.title}</strong> fırsatına başvuracaksınız.</p>
        <p>Veritabanı güncel liderlik, kapasite ve başvuru penceresini denetler.</p>
        <div className="workflow-actions">
          <Button pending={busy} onClick={submit}>Başvuruyu gönder</Button>
          <Button variant="outline" disabled={busy} onClick={() => { returnFocus.current = true; setConfirming(false) }}>Vazgeç</Button>
        </div>
      </section>}
      {!confirming && ready && <div><Button ref={prepare} disabled={busy} onClick={() => setConfirming(true)}>Başvuruya hazırlan</Button></div>}
    </>}
  </Card>
}
