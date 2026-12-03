import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { ApiSchemas } from '../../api/generated'
import { ApiError } from '../../api/http'
import { privateOperation, type OperationInput } from '../../api/operations'
import { invalidateWorkspace, privateMutation, privateQuery } from '../../api/queries'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert, Badge, Card } from '../../components/ui/surfaces'
import { formatDate } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { ReadState } from '../opportunities/controls'
import { workflowRead, type WorkflowSession } from '../opportunities/data'
import { memberName } from './Sections'
import { activeColumns, historicColumns, localTimestamp, priorityLabels, taskLabels, taskOptions, writeFailure,
  type Member, type Project, type Task, type TaskStatus, type WriteGuard } from './data'

type TaskQuery = NonNullable<OperationInput<'list_project_tasks'>['query']>
type Filters = Pick<TaskQuery, 'priority' | 'assignee_id' | 'milestone_id' | 'due_from' | 'due_to'>
const TASK_PAGE = 12
const MAX_BOARD_PAGES = 5

export function orderedTasks(pages: readonly ApiSchemas['Page_Task_'][]) {
  const seen = new Set<string>()
  return pages.flatMap((page) => page.items.filter((task) => {
    if (seen.has(task.id)) return false
    seen.add(task.id)
    return true
  }))
}

export function taskFilters(form: FormData): Filters | undefined {
  const priority = String(form.get('priority') ?? '')
  const assignee = String(form.get('assignee') ?? '')
  const milestone = String(form.get('milestone') ?? '')
  const first = String(form.get('from') ?? '')
  const last = String(form.get('to') ?? '')
  const from = localTimestamp(first)
  const to = localTimestamp(last)
  if ((priority && !Object.hasOwn(priorityLabels, priority)) || (assignee && !parseId(assignee))
    || (milestone && !parseId(milestone)) || (first && !from) || (last && !to) || (from && to && from >= to)) return undefined
  return { priority: priority ? priority as Task['priority'] : undefined, assignee_id: assignee || undefined,
    milestone_id: milestone || undefined, due_from: from, due_to: to }
}

function TaskColumn({ auth, projectId, status, filters, revision, open, locked }: {
  auth: WorkflowSession; projectId: string; status: TaskStatus; filters: Filters; revision: string;
  open: (task: Task, button: HTMLButtonElement) => void; locked: boolean
}) {
  const input = { path: { project_id: projectId }, query: { limit: TASK_PAGE, ...filters, status } }
  const base = privateQuery(auth.session, auth.generation, 'list_project_tasks', input)
  const tasks = useInfiniteQuery({
    queryKey: [...base.queryKey, 'workspace-cursor', revision],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ signal, pageParam }) => {
      const payload = await privateOperation(auth.session, auth.generation, 'list_project_tasks', {
        ...input, query: { ...input.query, cursor: pageParam },
      }, signal)
      if (payload.items.some((row) => row.project_id !== projectId || row.status !== status)) {
        throw new ApiError('invalid_response')
      }
      return payload
    },
    getNextPageParam(last, all, _lastToken, tokens) {
      return last.has_more && last.next_cursor && !tokens.includes(last.next_cursor) && all.length < MAX_BOARD_PAGES ? last.next_cursor : undefined
    },
    refetchOnMount: 'always',
  })
  const pages = tasks.isError ? undefined : tasks.data?.pages
  const rows = pages ? orderedTasks(pages) : []
  const kind = tasks.error instanceof ApiError ? tasks.error.kind : tasks.isError ? 'error' : undefined

  return <section className="workspace-column" aria-label={taskLabels[status]}>
    <h3>{taskLabels[status]}</h3>
    {pages ? <>
      <p role="status">{rows.length} görev gösteriliyor</p>
      {rows.length > 0 ? <ul className="workspace-data">{rows.map((row) => <li key={row.id} className="workspace-row workspace-task">
        <Badge tone={row.priority === 'high' ? 'planned' : 'neutral'}>{priorityLabels[row.priority]}</Badge>
        <Button variant="ghost" aria-disabled={locked} onClick={(event) => { if (!locked) open(row, event.currentTarget) }}>{row.title}</Button>
        <p>{row.due_at ? formatDate(row.due_at, true) : 'Son tarih yok'}</p>
      </li>)}</ul> : <p>Bu kapsamda görev yok.</p>}
      {tasks.hasNextPage && <Button variant="outline" pending={tasks.isFetchingNextPage} disabled={locked || tasks.isFetching}
        onClick={() => void tasks.fetchNextPage()} aria-label={`${taskLabels[status]} daha fazla görev`}>Daha fazla görev</Button>}
      {!tasks.hasNextPage && pages.at(-1)?.has_more && <p>Daha fazla sonuç var. Listeyi daraltmak için filtreleri kullanın.</p>}
    </> : <ReadState kind={kind === 'forbidden' ? 'denied' : kind} missing="Görevler bu kapsamda kullanılamıyor." retry={() => void tasks.refetch()} />}
  </section>
}

function Detail({ auth, project, id, members, milestones, role, writable, guard, close, refreshBoard }: {
  auth: WorkflowSession; project: Project; id: string; members: readonly Member[]; milestones: readonly ApiSchemas['Milestone'][];
  role?: Member['member_role']; writable: boolean; guard: WriteGuard; close: () => void; refreshBoard: () => void
}) {
  const client = useQueryClient()
  const mutation = useMutation(privateMutation(auth.session, auth.generation, 'update_task_status'))
  const read = useQuery(workflowRead(auth, 'get_task', { path: { task_id: id } }))
  const task = !read.isError && read.data?.kind === 'ready' && read.data.value.id === id && read.data.value.project_id === project.id
    ? read.data.value : undefined
  const [next, setNext] = useState<TaskStatus | ''>('')
  const [intent, setIntent] = useState<{ expected_status: TaskStatus; new_status: TaskStatus }>()
  const [notice, setNotice] = useState<{ text: string; success?: boolean }>()
  const focus = useRef<HTMLHeadingElement>(null)
  const actionFocus = useRef<HTMLButtonElement>(null)
  const options = task && writable ? taskOptions(project.status, task, String(auth.identity.id), role) : []
  const milestone = milestones.find((row) => row.id === task?.milestone_id)

  useEffect(() => { focus.current?.focus() }, [])
  useEffect(() => { if (intent) document.getElementById('task-confirm')?.focus() }, [intent])

  function submit() {
    if (!intent || !task || !writable) return
    const body = intent
    void guard.run(async (current) => {
      let outcome: ReturnType<typeof writeFailure> | 'success'
      try {
        const result = await mutation.mutateAsync({ path: { task_id: id }, body })
        outcome = result.applied_status === body.new_status ? 'success' : 'uncertain'
      } catch (error) { outcome = writeFailure(error) }
      if (!current()) return
      setIntent(undefined)
      setNext('')
      setNotice({ text: {
        success: 'Görev durumu kaydedildi.',
        conflict: 'Görev mevcut durum nedeniyle değiştirilemedi. Sunucudaki güncel kayıt yeniden okunuyor.',
        denied: 'Bu görev durumunu değiştirme yetkisi doğrulanamadı.',
        validation: 'Görev durum isteği doğrulanamadı.',
        uncertain: 'Durum değişikliğinin sonucu doğrulanamadı. Sunucudaki görev yeniden okunuyor.',
      }[outcome], success: outcome === 'success' })
      refreshBoard()
      if (outcome === 'denied') {
        void invalidateWorkspace(client, auth.generation, 'member', project.id)
      }
      const latest = await read.refetch()
      if (!current()) return
      const observed = !latest.isError && latest.data?.kind === 'ready' && latest.data.value.id === id && latest.data.value.project_id === project.id
        ? latest.data.value : undefined
      void invalidateWorkspace(client, auth.generation, 'task', project.id)
      if (outcome === 'success' && !observed) setNotice({ text: 'Görev durumu kaydedildi. Güncel ayrıntı henüz okunamadı.', success: true })
      if (outcome === 'conflict') setNotice({ text: `Görev mevcut durum nedeniyle değiştirilemedi. ${observed
        ? `Güncel durum: ${taskLabels[observed.status]}.` : 'Güncel görev okunamadı.'}` })
      if (outcome === 'uncertain') setNotice({ text: observed
        ? observed.status === body.new_status
          ? `Güncel durum: ${taskLabels[observed.status]}. Bu isteğin sonucu kesinleştirilemedi.`
          : `Son okumada durum: ${taskLabels[observed.status]}. Değişiklik doğrulanamadı.`
        : 'Durum değişikliğinin sonucu doğrulanamadı.' })
    })
  }

  return <Card className="workflow-card">
    <div className="workspace-between"><h2 ref={focus} tabIndex={-1}>Görev ayrıntısı</h2>
      <Button variant="ghost" disabled={guard.busy} onClick={close}>Görevi kapat</Button></div>
    {notice && <Alert tone={notice.success ? 'info' : 'danger'}>{notice.text}</Alert>}
    {task ? <div className="workspace-section">
      <h3>{task.title}</h3>
      <div className="workflow-actions"><Badge>{taskLabels[task.status]}</Badge><Badge>{priorityLabels[task.priority]}</Badge></div>
      <dl className="workflow-meta">
        <div><dt>Proje</dt><dd>{project.title}</dd></div>
        <div><dt>Atanan üye</dt><dd>{task.assignee_id ? memberName(task.assignee_id, members) : 'Atanmamış'}</dd></div>
        <div><dt>Kilometre taşı</dt><dd>{milestone?.title ?? (task.milestone_id ? `#${task.milestone_id}` : 'Bağlı değil')}</dd></div>
        <div><dt>Son tarih</dt><dd>{task.due_at ? formatDate(task.due_at, true) : 'Belirtilmemiş'}</dd></div>
        <div><dt>Tamamlanma</dt><dd>{task.completed_at ? formatDate(task.completed_at, true) : '—'}</dd></div>
        <div><dt>Son güncelleme</dt><dd>{formatDate(task.updated_at, true)}</dd></div>
      </dl>
      {options.length > 0 && <>
        {!intent ? <div className="workflow-actions"><FormField id="task-next-status" label="Yeni görev durumu">
          <select className="input" id="task-next-status" value={options.includes(next as TaskStatus) ? next : ''}
            onChange={(e) => setNext(e.target.value as TaskStatus | '')} disabled={guard.busy}>
            <option value="">Durum seçin</option>
            {options.map((option) => <option key={option} value={option}>{taskLabels[option]}</option>)}
          </select>
        </FormField><Button ref={actionFocus} disabled={!options.includes(next as TaskStatus) || guard.busy || read.isFetching}
          onClick={() => next && setIntent({ expected_status: task.status, new_status: next })}>Değişikliğe hazırlan</Button></div> :
          <section className="workflow-confirm" aria-labelledby="task-confirm">
            <h3 id="task-confirm" tabIndex={-1}>Görev durumunu onayla</h3>
            <p>{taskLabels[intent.expected_status]} → {taskLabels[intent.new_status]}</p>
            <p>Sunucu beklenen durumu ve güncel yetkiyi işlem sırasında denetler.</p>
            <div className="workflow-actions">
              <Button pending={guard.busy} onClick={submit}>Durumu değiştir</Button>
              <Button variant="outline" disabled={guard.busy} onClick={() => {
                setIntent(undefined)
                requestAnimationFrame(() => actionFocus.current?.focus())
              }}>Vazgeç</Button>
            </div>
          </section>}
      </>}
      {guard.busy && <p role="status">Görev işlemi sürüyor.</p>}
    </div> : <ReadState kind={read.isError ? 'error' : read.data?.kind}
      missing="Görev bu kapsamda kullanılamıyor." retry={() => void read.refetch()} />}
  </Card>
}

export function Kanban({ auth, project, members, role, writable, guard, revision, refreshBoard }: {
  auth: WorkflowSession; project: Project; members: readonly Member[]; role?: Member['member_role']; writable: boolean;
  guard: WriteGuard; revision: number; refreshBoard: () => void
}) {
  const [selected, select] = useState<string>()
  const [history, setHistory] = useState(false)
  const [filters, setFilters] = useState<Filters>({})
  const [filterVersion, bumpFilters] = useState(0)
  const [issue, setIssue] = useState(false)
  const source = useRef<HTMLButtonElement>(null)
  const boardHeading = useRef<HTMLHeadingElement>(null)
  const milestones = useQuery(workflowRead(auth, 'list_project_milestones', { path: { project_id: project.id }, query: { limit: 25, offset: 0 } }))
  const options = !milestones.isError && milestones.data?.kind === 'ready' ? milestones.data.value.items : []

  function close() {
    select(undefined)
    requestAnimationFrame(() => {
      if (source.current?.isConnected) source.current.focus()
      else boardHeading.current?.focus()
    })
  }
  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = taskFilters(new FormData(event.currentTarget))
    if (!value) { setIssue(true); return }
    setIssue(false)
    setFilters(value)
    bumpFilters((i) => i + 1)
    select(undefined)
  }

  return <>
    <Card className="workflow-card">
      <div className="workspace-between"><h2 ref={boardHeading} tabIndex={-1}>Kanban</h2><Button variant="outline" disabled={guard.busy} onClick={refreshBoard}>Görevleri yenile</Button></div>
      <form className="workspace-section" aria-label="Kanban filtreleri" onSubmit={filter}>
        <fieldset className="workspace-fields" disabled={guard.busy}>
          <FormField id="task-priority" label="Öncelik"><select id="task-priority" name="priority" className="input">
            <option value="">Tümü</option>{Object.entries(priorityLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></FormField>
          <FormField id="task-assignee" label="Atanan üye"><select id="task-assignee" name="assignee" className="input">
            <option value="">Tümü</option>{members.map((row) => <option key={row.user_id} value={row.user_id}>{memberName(row.user_id, [row])}</option>)}
          </select></FormField>
          <FormField id="task-milestone" label="Kilometre taşı filtresi"><select id="task-milestone" name="milestone" className="input">
            <option value="">Tümü</option>{options.map((row) => <option key={row.id} value={row.id}>{row.title}</option>)}
          </select></FormField>
          <FormField id="task-from" label="Teslim tarihi başlangıcı"><Input type="datetime-local" id="task-from" name="from" /></FormField>
          <FormField id="task-to" label="Teslim tarihi üst sınırı"><Input type="datetime-local" id="task-to" name="to" /></FormField>
        </fieldset>
        <div className="workflow-actions"><Button type="submit" disabled={guard.busy}>Görevleri filtrele</Button>
          <span>Üye ve kilometre taşı seçenekleri ilk yetkili sayfayla sınırlıdır.</span></div>
        {issue && <Alert>Görev filtrelerini ve teslim tarihi sırasını kontrol edin.</Alert>}
      </form>
      <div className="workflow-actions"><Button variant={history ? 'outline' : 'primary'} aria-pressed={!history} disabled={guard.busy}
        onClick={() => { setHistory(false); select(undefined) }}>Güncel görevler</Button>
        <Button variant={history ? 'primary' : 'outline'} aria-pressed={history} disabled={guard.busy}
          onClick={() => { setHistory(true); select(undefined) }}>Görev geçmişi</Button></div>
    </Card>
    {selected && <Detail key={selected} auth={auth} project={project} id={selected} members={members} milestones={options}
      role={role} writable={writable} guard={guard} close={close} refreshBoard={refreshBoard} />}
    <div className={`workspace-boards ${history ? '' : 'workspace-boards--active'}`} key={`${revision}:${filterVersion}`}>
      {(history ? historicColumns : activeColumns).map((status) => <TaskColumn key={status} auth={auth}
        projectId={project.id} status={status} filters={filters} revision={`${revision}:${filterVersion}`}
        locked={guard.busy} open={(row, button) => { source.current = button; select(row.id) }} />)}
    </div>
  </>
}
