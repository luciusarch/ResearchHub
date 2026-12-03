import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { useSyncExternalStore } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, test, vi } from 'vitest'
import type { ApiSchemas } from '../../api/generated'
import { createQueryClient } from '../../app/queryClient'
import { Session } from '../../auth/session'
import type { Role } from '../../i18n/tr'
import { activeColumns, creationBody, historicColumns, localTimestamp, taskOptions, type TaskStatus } from './data'
import { taskFilters } from './Kanban'
import ProjectCenter from './ProjectCenter'

const id = '9007199254740993'
const candidate = '9223372036854775807'
const date = '2027-01-01T10:00:00Z'
const project: ApiSchemas['Project'] = {
  id, title: 'Kurgu su ölçümü', status: 'active', opportunity_id: null, summary: 'Kurgu çalışma',
  starts_at: date, target_end_at: null, created_at: date,
}
const detail = { ...project, progress_pct: null, remaining_amount: null, published_avg_score: null }
const task: ApiSchemas['Task'] = {
  id: '10', project_id: id, title: 'Kurgu ölçüm görevi', status: 'todo', priority: 'normal',
  assignee_id: '1', milestone_id: null, due_at: null, completed_at: null, updated_at: date,
}
const leader = { user_id: '1', display_name: 'Kurgu lider', joined_at: date, member_role: 'leader' }
const newMember = { user_id: candidate, display_name: null, joined_at: date, member_role: 'member' }
const credentials = { email: 'fixture@example.invalid', password: 'synthetic fixture' }
const page = <T,>(items: T[], next_offset: number | null = null) => ({ items, has_more: next_offset !== null, next_offset })
const taskPage = (items: ApiSchemas['Task'][], next_cursor: string | null = null) => ({ items, has_more: next_cursor !== null, next_cursor })
const reply = (value: unknown, status = 200) => Response.json(value, { status })
type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response> | undefined

async function mount(path = '/projects', handler?: Handler, role: Role = 'student') {
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false }, mutations: { retry: false } })
  const session = new Session(client)
  let actor = 0
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/auth/login')) return reply({ access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 })
    if (url.pathname.endsWith('/auth/me')) return reply({ id: ++actor, roles: [role], display_name: 'Kurgu hesap', is_active: true })
    const custom = handler?.(url, init)
    if (custom) return custom
    if (url.pathname === '/api/v1/projects') return reply(page([project]))
    if (url.pathname === `/api/v1/projects/${id}`) return reply(detail)
    if (url.pathname.endsWith('/progress')) return reply({ project_id: id, eligible_count: 8, done_count: 2, progress_pct: '25.00' })
    if (url.pathname.endsWith('/members')) return reply(page([leader]))
    if (url.pathname.endsWith('/milestones') || url.pathname.endsWith('/workload')) return reply(page([]))
    if (url.pathname.endsWith('/tasks')) return reply(taskPage(url.searchParams.get('status') === 'todo' ? [task] : []))
    if (url.pathname.endsWith('/tasks/10')) return reply(task)
    throw new Error('Unexpected project workspace request')
  })
  vi.stubGlobal('fetch', fetch)
  await session.login(credentials)
  function View() {
    const state = useSyncExternalStore(session.subscribe, session.snapshot)
    if (state.phase !== 'authenticated') return <p>Oturum kapalı</p>
    const auth = { session, identity: state.identity, generation: state.generation }
    return <Routes>
      <Route path="/projects" element={<ProjectCenter key={state.generation} {...auth} />} />
      <Route path="/projects/:projectId" element={<ProjectCenter key={state.generation} {...auth} />} />
    </Routes>
  }
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><View /></MemoryRouter></QueryClientProvider>)
  return { session, client, fetch, writes: () => fetch.mock.calls.filter(([, init]) => init?.method === 'PATCH'
    || (init?.method === 'POST' && !String(init.body).includes(credentials.email))) }
}

afterEach(() => vi.unstubAllGlobals())

function change(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

function click(name: string) {
  fireEvent.click(screen.getByRole('button', { name }))
}

async function createIntent() {
  click('Yeni proje')
  change('Proje adı', '  Kurgu proje  ')
  change('Proje özeti', 'Kurgu özeti')
  change('Bağımsız ekip kapasitesi', '3')
  change('Başlangıç tarihi ve saati', '2027-01-01T10:00')
  click('Oluşturmaya hazırlan')
  return screen.getByRole('button', { name: 'Projeyi oluştur' })
}

async function memberIntent(value = candidate) {
  const field = await screen.findByLabelText('Öğrenci kullanıcı kimliği')
  fireEvent.change(field, { target: { value } })
  click('Üyeliğe hazırlan')
}

async function openTask() {
  click('Kanban')
  fireEvent.click(await screen.findByRole('button', { name: task.title }))
  await screen.findByRole('heading', { name: task.title })
}

const statusControl = () => screen.getByLabelText('Yeni görev durumu') as HTMLSelectElement

test('passes title and status through the API and resets its returned offset on search', async () => {
  const requests: URL[] = []
  await mount('/projects', (url) => {
    if (!url.pathname.endsWith('/projects')) return
    requests.push(url)
    if (url.searchParams.has('q')) return reply(page([]))
    return reply(page([project], url.searchParams.get('offset') === '0' ? 27 : null))
  })
  expect((await screen.findByRole('link', { name: project.title })).getAttribute('href')).toBe(`/projects/${id}`)
  click('Sonraki')
  await waitFor(() => expect(requests.at(-1)?.searchParams.get('offset')).toBe('27'))
  change('Proje başlığı', '  Kurgu su  ')
  change('Proje durumu', 'active')
  click('Ara')
  await screen.findByText('Bu filtrelere uyan proje bulunamadı.')
  expect(Object.fromEntries(requests.at(-1)!.searchParams)).toEqual({ limit: '12', offset: '0', q: 'Kurgu su', status: 'active' })
})

test.each(['/projects/01', '/projects/%31', '/projects/9223372036854775808'])('does not request a noncanonical project route %s', async (path) => {
  const { fetch } = await mount(path)
  expect(screen.getByRole('link', { name: 'Başlangıca dön' }).getAttribute('href')).toBe('/projects')
  expect(fetch.mock.calls.filter(([url]) => url.includes('/api/v1/projects'))).toHaveLength(0)
})

test.each([['student', true], ['coordinator', true], ['advisor', false], ['admin', false]] as const)('creation control for %s is %s', async (role, visible) => {
  await mount('/projects', undefined, role)
  await screen.findByRole('link', { name: project.title })
  expect(!!screen.queryByRole('button', { name: 'Yeni proje' })).toBe(visible)
})

test('converts a local timestamp without inventing a time and sends exactly one capacity source', () => {
  const form = new FormData()
  const start = '2027-01-01T10:15'
  const zoned = new Date(start).toISOString()
  for (const [key, value] of Object.entries({ title: ' Kurgu ', summary: ' Özet ', kind: 'independent', capacity: '3', starts: start })) form.set(key, value)
  expect(creationBody(form)).toEqual({ title: 'Kurgu', summary: 'Özet', starts_at: zoned, independent_team_limit: 3 })
  expect(localTimestamp('2027-02-30T10:15')).toBeUndefined()
  expect(localTimestamp('2027-01-01T10:15Z')).toBeUndefined()
  for (const invalid of ['0', '-1', '1.5', '2147483648']) {
    form.set('capacity', invalid)
    expect(creationBody(form)).toBeUndefined()
  }
  form.set('kind', 'linked')
  expect(creationBody(form, '01')).toBeUndefined()
  expect(creationBody(form, candidate)).toEqual({ title: 'Kurgu', summary: 'Özet', starts_at: zoned, opportunity_id: candidate })
  form.set('target', '2027-01-01T10:14')
  expect(creationBody(form, candidate)).toBeUndefined()
  form.set('target', start)
  expect(creationBody(form, candidate)?.target_end_at).toBe(zoned)
})

test('sends one typed project POST and retains the committed ID when leadership cannot be read back', async () => {
  const { writes } = await mount('/projects', (url, init) => {
    if (init?.method === 'POST') return reply({ project_id: id }, 201)
    if (url.pathname === `/api/v1/projects/${id}`) return reply({ ...detail, status: 'planning' })
    if (url.pathname.endsWith('/members')) return reply(page([{ ...leader, member_role: 'member' }]))
  })
  const confirm = await createIntent()
  expect(writes()).toHaveLength(0)
  act(() => { confirm.click(); confirm.click() })
  await screen.findByText(/ayrıntılar ve liderlik/i)
  expect(writes()).toHaveLength(1)
  expect(JSON.parse(String(writes()[0][1]?.body))).toEqual({
    title: 'Kurgu proje', summary: 'Kurgu özeti', starts_at: new Date('2027-01-01T10:00').toISOString(), independent_team_limit: 3,
  })
  expect(screen.getByRole('link', { name: 'Projeyi görüntüle' }).getAttribute('href')).toBe(`/projects/${id}`)
  expect(screen.queryByRole('button', { name: 'Projeyi oluştur' })).toBeNull()
})

test('an unknown project outcome offers a list read without repeating a POST', async () => {
  const { writes } = await mount('/projects', (_url, init) =>
    init?.method === 'POST' ? Promise.reject(new TypeError('missing response')) : undefined)
  fireEvent.click(await createIntent())
  await screen.findByText(/aynı adla birden fazla/i)
  click('Proje listesini yenile')
  click('Yeni gönderime hazırlan')
  expect(writes()).toHaveLength(1)
  expect(screen.getByRole('button', { name: 'Oluşturmaya hazırlan' })).toBeTruthy()
})

test('an old create response after account switch cannot populate the next session', async () => {
  let resolve!: (value: Response) => void
  const pending = new Promise<Response>((done) => { resolve = done })
  const { session, writes, fetch } = await mount('/projects', (_url, init) => init?.method === 'POST' ? pending : undefined)
  fireEvent.click(await createIntent())
  await waitFor(() => expect(writes()).toHaveLength(1))
  await act(async () => { session.logout(); await session.login(credentials); resolve(reply({ project_id: id }, 201)) })
  await screen.findByRole('heading', { name: 'Projelerim' })
  expect(screen.queryByText(/proje oluşturuldu/i)).toBeNull()
  expect(fetch.mock.calls.some(([url]) => url.endsWith(`/projects/${id}`))).toBe(false)
})

test.each(['planning', 'active'] as const)('visible %s projects without active leadership do not expose member controls', async (status) => {
  await mount(`/projects/${id}`, (url) => {
    if (url.pathname.endsWith('/members')) return reply(page(status === 'active' ? [{ ...leader, user_id: '9' }] : [leader]))
    if (url.pathname.endsWith(id)) return reply({ ...detail, status })
  })
  await screen.findByRole('heading', { name: project.title })
  click('Ekip')
  await screen.findByText(/doğrulanmış etkin liderlik/i)
  expect(screen.queryByLabelText('Öğrenci kullanıcı kimliği')).toBeNull()
})

test('validates exact member IDs and reconciles the returned member through project-scoped pages', async () => {
  let written = false
  const { writes, fetch } = await mount(`/projects/${id}`, (url, init) => {
    if (init?.method === 'POST') { written = true; return reply({ member_user_id: candidate }) }
    if (written && url.pathname.endsWith('/members')) return reply(url.searchParams.get('offset') === '10' ? page([newMember]) : page([leader], 10))
  })
  await screen.findByRole('heading', { name: project.title })
  click('Ekip')
  await memberIntent('01')
  await screen.findByText(/geçerli bir öğrenci/i)
  await memberIntent(candidate + '0')
  expect(screen.getByLabelText<HTMLInputElement>('Öğrenci kullanıcı kimliği').value).toBe(candidate + '0')
  expect(screen.queryByRole('button', { name: 'Üyeyi ekle' })).toBeNull()
  await memberIntent('1')
  await screen.findByText(/zaten etkin ekip üyesi/i)
  await memberIntent()
  expect(writes()).toHaveLength(0)
  click('Üyeyi ekle')
  await screen.findByText(/işlemi kaydedildi.*Katılım/i)
  expect(writes()).toHaveLength(1)
  expect(writes()[0][0]).toBe(`/api/v1/projects/${id}/members`)
  expect(JSON.parse(String(writes()[0][1]?.body))).toEqual({ candidate_id: candidate })
  expect(fetch.mock.calls.some(([url]) => url.includes('/members?') && url.includes('offset=10'))).toBe(true)
  expect(fetch.mock.calls.some(([url]) => /student|profile|directory/.test(url))).toBe(false)
})

test.each([[404, 'Aday bu işlem için kullanılamıyor.'], [409, 'Üye mevcut proje veya ekip durumu nedeniyle eklenemedi.']] as const)(
  'normalizes membership error %s without disclosing an ineligible account or capacity', async (status, message) => {
    const { writes } = await mount(`/projects/${id}`, (_url, init) => init?.method === 'POST'
      ? reply({ code: status === 404 ? 'not_found' : 'conflict', message: 'private detail' }, status) : undefined)
    await screen.findByRole('heading', { name: project.title })
    click('Ekip')
    await memberIntent()
    click('Üyeyi ekle')
    await screen.findByText(message)
    expect(screen.queryByText('private detail')).toBeNull()
    expect(writes()).toHaveLength(1)
  })

test('a lost member response reads back the active row without attributing it to a particular request', async () => {
  let committed = false
  const { writes } = await mount(`/projects/${id}`, (url, init) => {
    if (init?.method === 'POST') { committed = true; return Promise.reject(new TypeError('missing response')) }
    if (committed && url.pathname.endsWith('/members')) return reply(page([leader, newMember]))
  })
  await screen.findByRole('heading', { name: project.title })
  click('Ekip')
  await memberIntent()
  click('Üyeyi ekle')
  await screen.findByText(/üyelik işleminin sonucu doğrulanamadı/i)
  click('Üyelik kaydını kontrol et')
  await screen.findByText(/etkin üyelik yetkili okumada bulundu/i)
  expect(writes()).toHaveLength(1)
})

test('maps every advisory status transition and provides controls only for the correct active membership', () => {
  const expected: Record<TaskStatus, TaskStatus[]> = {
    todo: ['in_progress', 'review', 'done', 'cancelled', 'archived'],
    in_progress: ['todo', 'review', 'done', 'cancelled', 'archived'],
    review: ['todo', 'in_progress', 'done', 'cancelled', 'archived'],
    done: ['todo', 'in_progress', 'review', 'archived'], cancelled: ['archived'], archived: [],
  }
  for (const status of [...activeColumns, ...historicColumns]) {
    const row = { ...task, status }
    expect(taskOptions('active', row, '1', 'leader')).toEqual(expected[status])
    expect(taskOptions('active', row, '1', 'member')).toEqual(expected[status].filter((next) => next !== 'cancelled' && next !== 'archived'))
    expect(taskOptions('active', row, '2', 'member')).toEqual([])
    expect(taskOptions('active', { ...row, assignee_id: null }, '1', 'member')).toEqual([])
    expect(taskOptions('active', row, '1')).toEqual([])
    expect(taskOptions('planning', row, '1', 'leader')).toEqual([])
  }
})

test('keeps the cursor opaque, deduplicates cards, resets filters and displays canonical progress separately', async () => {
  const requests: URL[] = []
  const token = 'srv+token/=opaque'
  await mount(`/projects/${id}`, (url) => {
    if (!url.pathname.endsWith('/tasks') || url.searchParams.get('status') !== 'todo') return
    requests.push(url)
    if (url.searchParams.has('priority')) return reply(taskPage([]))
    if (url.searchParams.has('cursor')) return reply(taskPage([task, { ...task, id: '11', title: 'Kurgu ikinci' }]))
    return reply(taskPage([task], token))
  })
  await screen.findByText(/2 \/ 8 uygun görev/)
  click('Kanban')
  const todo = screen.getByRole('region', { name: 'Yapılacak' })
  await within(todo).findByText('1 görev gösteriliyor')
  click('Yapılacak daha fazla görev')
  await within(todo).findByText('2 görev gösteriliyor')
  expect(requests.at(-1)?.searchParams.get('cursor')).toBe(token)
  expect(within(todo).getAllByRole('button', { name: task.title })).toHaveLength(1)
  change('Öncelik', 'high')
  click('Görevleri filtrele')
  await screen.findByRole('region', { name: 'Yapılacak' })
  await waitFor(() => expect(requests.at(-1)?.searchParams.get('priority')).toBe('high'))
  expect(requests.at(-1)?.searchParams.has('cursor')).toBe(false)
  expect(screen.getByText(/2 \/ 8 uygun görev/)).toBeTruthy()
  const dates = new FormData()
  dates.set('from', '2027-01-01T08:00'); dates.set('to', '2027-01-01T08:00')
  expect(taskFilters(dates)).toBeUndefined()
})

test.each([409, 'lost', 200] as const)('one exact native task write with outcome %s is followed by canonical read-back', async (result) => {
  let written = false
  const moved = { ...task, status: result === 409 ? 'in_progress' : 'done' }
  const todoQueries: URL[] = []
  const { writes } = await mount(`/projects/${id}`, (url, init) => {
    if (init?.method === 'PATCH') {
      written = true
      if (result === 'lost') return Promise.reject(new TypeError('missing response'))
      return result === 409 ? reply({ code: 'conflict' }, 409) : reply({ applied_status: 'done' })
    }
    if (url.pathname.endsWith('/tasks/10') && written) return reply(moved)
    if (url.pathname.endsWith('/tasks') && url.searchParams.get('status') === 'todo') {
      todoQueries.push(url)
      return reply(written ? taskPage([]) : taskPage([task], 'first-window'))
    }
  })
  await screen.findByRole('heading', { name: project.title })
  await openTask()
  expect((screen.getByRole('button', { name: 'Değişikliğe hazırlan' }) as HTMLButtonElement).disabled).toBe(true)
  expect(Array.from(statusControl().options).map(({ value }) => value)).not.toContain('todo')
  change('Yeni görev durumu', 'done')
  click('Değişikliğe hazırlan')
  const confirm = screen.getByRole('button', { name: 'Durumu değiştir' })
  act(() => { confirm.click(); confirm.click() })
  await screen.findByText(result === 409 ? /mevcut durum nedeniyle değiştirilemedi.*Güncel durum: Devam ediyor/
    : result === 'lost' ? /Güncel durum: Tamamlandı.*kesinleştirilemedi/ : /durumu kaydedildi/i)
  await waitFor(() => expect(writes()).toHaveLength(1))
  expect(writes()[0][0]).toBe('/api/v1/tasks/10/status')
  expect(JSON.parse(String(writes()[0][1]?.body))).toEqual({ expected_status: 'todo', new_status: 'done' })
  await waitFor(() => expect(todoQueries.length).toBeGreaterThan(1))
  expect(todoQueries.at(-1)?.searchParams.has('cursor')).toBe(false)
  await within(screen.getByRole('region', { name: 'Yapılacak' })).findByText('0 görev gösteriliyor')
  await waitFor(() => expect((screen.getByRole('button', { name: 'Görevi kapat' }) as HTMLButtonElement).disabled).toBe(false))
  click('Görevi kapat')
  await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('heading', { name: 'Kanban' })))
})

test('logout discards a delayed task write result and removes private query data', async () => {
  let resolve!: (value: Response) => void
  const pending = new Promise<Response>((done) => { resolve = done })
  const { session, client, writes } = await mount(`/projects/${id}`, (_url, init) => init?.method === 'PATCH' ? pending : undefined)
  await screen.findByRole('heading', { name: project.title })
  await openTask()
  change('Yeni görev durumu', 'done')
  click('Değişikliğe hazırlan')
  click('Durumu değiştir')
  await waitFor(() => expect(writes()).toHaveLength(1))
  await act(async () => { session.logout(); resolve(reply({ applied_status: 'done' })) })
  await screen.findByText('Oturum kapalı')
  expect(screen.queryByText(task.title)).toBeNull()
  expect(client.getQueryCache().getAll().some((query) => query.queryKey[0] === 'private')).toBe(false)
})

test('keeps milestone server status and renders only authorized project workload counts', async () => {
  await mount(`/projects/${id}`, (url) => {
    if (url.pathname.endsWith('/milestones')) return reply(page([{ id: '13', title: 'Kurgu taş', due_at: date, status: 'cancelled' }]))
    if (url.pathname.endsWith('/workload')) return reply(page([
      { project_id: id, user_id: '1', open_count: 9, done_count: 5 },
      { project_id: '14', user_id: '15', open_count: 19, done_count: 25 },
    ]))
  })
  await screen.findByRole('heading', { name: project.title })
  click('Kilometre Taşları')
  const milestone = await screen.findByText('Kurgu taş')
  expect(milestone.closest('li')?.textContent).toContain('İptal edildi')
  click('İş Yükü')
  const row = await screen.findByRole('row', { name: /Kurgu lider 9 5/ })
  expect(within(row).getAllByRole('cell')).toHaveLength(2)
  expect(screen.queryByText('Üye #15')).toBeNull()
})
