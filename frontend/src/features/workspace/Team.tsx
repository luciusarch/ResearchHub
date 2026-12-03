import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { privateOperation } from '../../api/operations'
import { invalidateWorkspace, privateMutation } from '../../api/queries'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert, Badge, Card } from '../../components/ui/surfaces'
import { formatDate } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { Pagination } from '../opportunities/controls'
import { pageNext, type WorkflowSession } from '../opportunities/data'
import { memberName, SectionRows, useProjectPage } from './Sections'
import { TEAM_PAGE, writeFailure, type Member, type Project, type WriteGuard } from './data'

export async function findMember(auth: WorkflowSession, projectId: string, candidate: string) {
  let offset = 0
  for (let i = 0; i < 3; i++) {
    const page = await privateOperation(auth.session, auth.generation, 'list_project_members',
      { path: { project_id: projectId }, query: { offset, limit: TEAM_PAGE } })
    const row = page.items.find((item) => item.user_id === candidate)
    if (row) return row
    const next = pageNext(page, offset)
    if (next === undefined) break
    offset = next
  }
}

type MemberOutcome =
  | { kind: 'committed' | 'found'; row?: Member }
  | { kind: 'uncertain' | 'conflict' | 'candidate' | 'denied' | 'validation' }

function MemberAddition({ auth, project, visible, available, guard }: {
  auth: WorkflowSession; project: Project; visible: readonly Member[]; available: boolean; guard: WriteGuard
}) {
  const client = useQueryClient()
  const mutation = useMutation(privateMutation(auth.session, auth.generation, 'add_project_member'))
  const [candidate, setCandidate] = useState('')
  const [confirm, setConfirm] = useState<string>()
  const [issue, setIssue] = useState<string>()
  const [outcome, setOutcome] = useState<MemberOutcome>()
  const field = useRef<HTMLInputElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const attempt = useRef<string | undefined>(undefined)
  useEffect(() => { if (confirm) heading.current?.focus() }, [confirm])

  function prepare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!available || guard.busy) return
    const id = parseId(candidate)
    if (!id) { setIssue('Geçerli bir öğrenci kullanıcı kimliği girin.'); return }
    if (visible.some((row) => row.user_id === id)) { setIssue('Öğrenci bu yetkili sayfada zaten etkin ekip üyesi.'); return }
    setIssue(undefined)
    setConfirm(id)
  }
  async function reconcile(id: string, current: () => boolean, knownCommit: boolean) {
    const row = await findMember(auth, project.id, id).catch(() => undefined)
    if (!current()) return
    if (row) setOutcome({ kind: knownCommit ? 'committed' : 'found', row })
    else setIssue('İncelenen yetkili üye sayfalarında kayıt doğrulanamadı.')
  }
  function add() {
    if (!confirm || !available) return
    const id = confirm
    void guard.run(async (current) => {
      attempt.current = id
      try {
        const result = await mutation.mutateAsync({ path: { project_id: project.id }, body: { candidate_id: id } })
        if (result.member_user_id !== id) {
          if (current()) { setConfirm(undefined); setOutcome({ kind: 'uncertain' }) }
          return
        }
      } catch (error) {
        if (!current()) return
        setConfirm(undefined)
        const failure = writeFailure(error)
        setOutcome({ kind: typeof error === 'object' && error && 'kind' in error && error.kind === 'missing' ? 'candidate' : failure })
        if (failure === 'denied' || failure === 'conflict') void invalidateWorkspace(client, auth.generation, 'member', project.id)
        return
      }
      if (!current()) return
      setConfirm(undefined)
      setOutcome({ kind: 'committed' })
      void invalidateWorkspace(client, auth.generation, 'member', project.id)
      await reconcile(id, current, true)
    })
  }

  return <div className="workspace-section">
    <h3>Üye ekle</h3>
    <p>Eklemek istediğiniz öğrencinin kullanıcı kimliğini girin. Uygunluk ve kapasite veritabanı tarafından kontrol edilir.</p>
    {issue && <Alert>{issue}</Alert>}
    {outcome ? <>
      {outcome.kind === 'committed' || outcome.kind === 'found'
        ? <Alert tone="info">{outcome.kind === 'committed' ? 'Üyelik işlemi kaydedildi.' : 'Etkin üyelik yetkili okumada bulundu.'}
          {outcome.row && <> {memberName(outcome.row.user_id, [outcome.row])} · Katılım {formatDate(outcome.row.joined_at, true)}</>}</Alert>
        : <Alert>{{
          uncertain: 'Üyelik işleminin sonucu doğrulanamadı. Önce yetkili kayıtları kontrol edin.',
          conflict: 'Üye mevcut proje veya ekip durumu nedeniyle eklenemedi.',
          candidate: 'Aday bu işlem için kullanılamıyor.',
          denied: 'Bu kapsamda üye ekleme yetkisi doğrulanamadı.',
          validation: 'Üye ekleme isteğini kontrol edin.',
        }[outcome.kind]}</Alert>}
      <div className="workflow-actions">
        {(['committed', 'uncertain', 'conflict'] as const).some((kind) => kind === outcome.kind) &&
          <Button variant="outline" pending={guard.busy} onClick={() => {
            const target = attempt.current
            if (target) { setIssue(undefined); void guard.run((current) => reconcile(target, current, outcome.kind === 'committed')) }
          }}>Üyelik kaydını kontrol et</Button>}
        <Button variant="outline" disabled={guard.busy} onClick={() => { setOutcome(undefined); setIssue(undefined); setCandidate('') }}>Yeni işlem</Button>
      </div>
    </> : <>
      <form className="workflow-actions" onSubmit={prepare}>
        <FormField id="candidate-id" label="Öğrenci kullanıcı kimliği">
          <Input id="candidate-id" ref={field} inputMode="numeric" maxLength={19} value={candidate}
            disabled={!!confirm || guard.busy} onChange={(e) => setCandidate(e.target.value)} required />
        </FormField>
        <Button type="submit" variant="outline" disabled={!!confirm || !available || guard.busy}>Üyeliğe hazırlan</Button>
      </form>
      {confirm && <section className="workflow-confirm" aria-labelledby="member-confirm-title">
        <h3 id="member-confirm-title" ref={heading} tabIndex={-1}>Üye eklemeyi onayla</h3>
        <p><strong>{project.title}</strong> · Öğrenci #{confirm}</p>
        <p>Ekip kapasitesi gönderim sırasında veritabanı tarafından kontrol edilir.</p>
        <div className="workflow-actions"><Button pending={guard.busy} disabled={!available} onClick={add}>Üyeyi ekle</Button>
          <Button variant="outline" disabled={guard.busy} onClick={() => { setConfirm(undefined); requestAnimationFrame(() => field.current?.focus()) }}>Vazgeç</Button></div>
      </section>}
    </>}
  </div>
}

export function Team({ auth, project, role, available, guard, capacity }: {
  auth: WorkflowSession; project: Project; role?: Member['member_role']; available: boolean; guard: WriteGuard; capacity?: number
}) {
  const { page, next, paging, state, retry } = useProjectPage(auth, project.id, 'list_project_members', TEAM_PAGE)
  return <Card className="workflow-card">
    <h2>Ekip</h2>
    {capacity !== undefined && <p>Bağlı fırsatın ekip kapasitesi: {capacity} kişi.</p>}
    <SectionRows hasItems={page && !!page.items.length} state={state} retry={retry} noun="etkin üye">
      <ul className="workspace-data">{page?.items.map((row) => <li key={row.user_id} className="workspace-row">
        <div className="workspace-between"><strong>{memberName(row.user_id, [row])}</strong>
          <Badge tone={row.member_role === 'leader' ? 'good' : 'neutral'}>{row.member_role === 'leader' ? 'Lider' : 'Üye'}</Badge></div>
        <p>Katılım <time dateTime={row.joined_at}>{formatDate(row.joined_at, true)}</time></p>
      </li>)}</ul>
    </SectionRows>
    {page && <Pagination count={page.items.length} noun="etkin üye" hasMore={page.has_more} next={next} paging={paging} />}
    {project.status === 'active' && role === 'leader'
      ? <MemberAddition auth={auth} project={project} visible={page?.items ?? []} available={available} guard={guard} />
      : <p>Üye ekleme için etkin proje ve doğrulanmış etkin liderlik gerekir.</p>}
  </Card>
}
