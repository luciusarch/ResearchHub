import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { StrictMode, useSyncExternalStore } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, test, vi } from 'vitest'
import type { ApiSchemas } from '../../api/generated'
import { createQueryClient } from '../../app/queryClient'
import { Session } from '../../auth/session'
import DashboardPage from './DashboardPage'
import { projectLabelIds, selectBudget, type Dashboard, type Finance } from './data'
import { budgetUtilization } from './Reports'

afterEach(() => vi.restoreAllMocks())

const token = { access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 }
const credentials = { email: 'fixture@example.invalid', password: 'synthetic fixture' }
const id = '9223372036854775807'
const due = '2026-12-04T08:00:00Z'
const empty: Dashboard = {
  visible_projects_by_status: {}, visible_active_project_count: 0, visible_open_task_count: 0,
  open_opportunity_count: 0, upcoming_tasks: [], project_progress: [], budgets_by_currency: [],
}
const budget: Finance = {
  currency: 'TRY', allocated_amount: '100.00', approved_amount: '57.75',
  remaining_amount: '42.25', pending_amount: '2000000000079.98',
}
const usd: Finance = {
  currency: 'USD', allocated_amount: '0.00', approved_amount: '0.00',
  remaining_amount: '0.00', pending_amount: '0.00',
}
const task: ApiSchemas['Task'] = {
  id: '3', project_id: id, title: 'Sentetik yaklaşan görev', status: 'review', priority: 'high',
  due_at: due, updated_at: due, completed_at: null, assignee_id: null, milestone_id: null,
}
const data: Dashboard = {
  ...empty,
  visible_projects_by_status: { active: 1, completed: 3 }, visible_active_project_count: 1, visible_open_task_count: 2,
  open_opportunity_count: 3, upcoming_tasks: [task], project_progress: [
    { project_id: id, done_count: 1, eligible_count: 4, progress_pct: '25.00' },
  ], budgets_by_currency: [budget, usd],
}
const title = 'Sentetik ve yetkili proje başlığı'
const project: ApiSchemas['ProjectDetail'] = {
  id, title, status: 'active', created_at: due, starts_at: due, target_end_at: null, opportunity_id: null,
  summary: 'Fixture', published_avg_score: null, remaining_amount: '42.25', progress_pct: '25.00',
}
const opportunity = {
  items: [{ opportunity_id: '18', title: 'Açık çağrı örneği', category: 'Araştırma', organizer: 'Sentetik kurum',
    max_team_size: 4, closes_at: due }],
  has_more: false, next_offset: null, next_cursor: null,
}

function reply(value: unknown, status = 200) {
  return Promise.resolve(Response.json(value, { status }))
}

async function mount(getSummary: () => Promise<Response>, options: {
  label?: () => Promise<Response>; opportunities?: () => Promise<Response>; strict?: boolean
} = {}) {
  const queries = createQueryClient()
  queries.setDefaultOptions({
    ...queries.getDefaultOptions(), queries: { ...queries.getDefaultOptions().queries, retry: false },
  })
  const session = new Session(queries)
  let actor = 0
  const requests = vi.fn((url: string) => {
    if (url.endsWith('/auth/login')) return reply(token)
    if (url.endsWith('/auth/me')) return reply({
      id: ++actor, display_name: `Sentetik ${actor}`, roles: ['student'], is_active: true,
    })
    if (url.endsWith('/dashboard/summary')) return getSummary()
    if (url.includes('/opportunities?')) return options.opportunities ? options.opportunities() : reply(opportunity)
    if (url.includes('/projects/')) return options.label ? options.label() : reply(project)
    throw new Error('Unexpected mock request')
  })
  vi.stubGlobal('fetch', requests)
  const viewport = HTMLElement.prototype.getBoundingClientRect
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('recharts-responsive-container') ? new DOMRect(0, 0, 304, 154) : viewport.call(this)
  })
  vi.stubGlobal('ResizeObserver', class {
    observe() {}
    unobserve() {}
    disconnect() {}
  })
  await session.login(credentials)
  function View() {
    const state = useSyncExternalStore(session.subscribe, session.snapshot)
    return state.phase === 'authenticated'
      ? <DashboardPage key={state.generation} session={session} generation={state.generation} name={state.identity.display_name} />
      : <p>Oturum kapalı</p>
  }
  const view = <QueryClientProvider client={queries}><MemoryRouter><View /></MemoryRouter></QueryClientProvider>
  render(options.strict ? <StrictMode>{view}</StrictMode> : view)
  return { session, requests }
}

test('keeps initial KPI values absent and displays actual zeros and empty panels', async () => {
  let resolve: (response: Response) => void = () => {}
  const pending = new Promise<Response>((done) => { resolve = done })
  await mount(() => pending)
  expect(screen.queryByTestId('Aktif projeler')).toBeNull()
  expect(screen.getByText('Panel yükleniyor.')).toBeTruthy()
  resolve(Response.json(empty))
  expect((await screen.findByTestId('Aktif projeler')).textContent).toBe('0')
  expect(screen.getByTestId('Açık görevler').textContent).toBe('0')
  expect(screen.getByTestId('Kalan araştırma bütçesi').textContent).toBe('—')
  expect(screen.getByText('Görüntülenebilir proje yok.')).toBeTruthy()
  expect(screen.getByText('Yaklaşan görünür görev yok.')).toBeTruthy()
})

test('shows authorized exact table values and switches currencies without summing', async () => {
  await mount(() => reply(data))
  const tryTable = await screen.findByRole('table', { name: 'TRY bütçe grafiğinin kesin tutarları' })
  expect(within(tryTable).getByText('₺2.000.000.000.079,98')).toBeTruthy()
  expect(screen.getByTestId('Kalan araştırma bütçesi').textContent).toBe('₺42,25')
  fireEvent.change(screen.getByRole('combobox', { name: 'Para birimi' }), { target: { value: 'USD' } })
  expect(screen.getByTestId('Kalan araştırma bütçesi').textContent).toBe('$0,00')
  expect(screen.getByText('Tahsis edilen tutar sıfır.')).toBeTruthy()
  expect(screen.queryByText('₺2.000.000.000.079,98')).toBeNull()
})

test('renders canonical progress, strict bigint links, visible task labels and chart table', async () => {
  const { requests } = await mount(() => reply(data))
  const report = await screen.findByTestId(`progress-${id}`)
  expect(within(report).getByText('%25,00')).toBeTruthy()
  expect(within(report).getByText('1 / 4 uygun görev tamamlandı')).toBeTruthy()
  expect((await within(report).findByRole('link', { name: title })).getAttribute('href')).toBe(`/projects/${id}`)
  expect(screen.getByText('Yüksek öncelik')).toBeTruthy()
  expect(screen.getByText('İncelemede')).toBeTruthy()
  expect(screen.getByTestId('Açık görevler').textContent).toBe('2')
  const statusTable = screen.getByRole('table', { name: 'Proje durum grafiğinin sayısal karşılığı' })
  expect(within(statusTable).getByRole('row', { name: 'Planlanıyor 0' })).toBeTruthy()
  expect(within(statusTable).getByRole('row', { name: 'Tamamlandı 3' })).toBeTruthy()
  const paths = requests.mock.calls.map(([path]) => path)
  expect(paths.filter((path) => path.includes('/projects/'))).toEqual([`/api/v1/projects/${id}`])
  expect(paths).toContain('/api/v1/opportunities?limit=3&scope=published')
})

test('keeps the summary visible when the independent opportunity query fails', async () => {
  await mount(() => reply(data), { opportunities: () => reply({}, 503) })
  expect(await screen.findByText('Fırsat önizlemesi alınamadı.')).toBeTruthy()
  expect(screen.getByTestId('Aktif projeler').textContent).toBe('1')
  expect(screen.queryByText('Açık çağrı örneği')).toBeNull()
})

test('shows a summary error without fake metrics when the initial request fails', async () => {
  await mount(() => Promise.reject(new TypeError('fixture failure')))
  expect(await screen.findByText('Panel bağlantısını denetleyip yeniden deneyin.')).toBeTruthy()
  expect(screen.queryByTestId('Aktif projeler')).toBeNull()
  expect(await screen.findByText('Açık çağrı örneği')).toBeTruthy()
})

test('refresh updates authoritative metrics and preserves the last successful timestamp on failure', async () => {
  const read = vi.fn().mockImplementationOnce(() => reply(data))
    .mockImplementationOnce(() => reply({ ...data, visible_open_task_count: 4 }))
    .mockRejectedValueOnce(new TypeError('fixture network failure'))
  await mount(read)
  expect((await screen.findByTestId('Açık görevler')).textContent).toBe('2')
  fireEvent.click(screen.getByRole('button', { name: 'Yenile' }))
  await waitFor(() => expect(screen.getByTestId('Açık görevler').textContent).toBe('4'))
  const time = document.querySelector('.dashboard-timestamp time')?.getAttribute('datetime')
  expect(time).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Yenile' }))
  expect(await screen.findByText('Güncelleme başarısız. Son başarılı veriler gösteriliyor.')).toBeTruthy()
  expect(screen.getByTestId('Açık görevler').textContent).toBe('4')
  expect(document.querySelector('.dashboard-timestamp time')?.getAttribute('datetime')).toBe(time)
})

test('drops private summary and labels after denial and does not restore them on a failed retry', async () => {
  const read = vi.fn().mockImplementationOnce(() => reply(data))
    .mockImplementationOnce(() => reply({}, 403)).mockImplementationOnce(() => reply({}, 503))
  await mount(read)
  await screen.findByTestId('Aktif projeler')
  fireEvent.click(screen.getByRole('button', { name: 'Yenile' }))
  await screen.findByText('Bu kaynağa erişim yetkiniz bulunmuyor.')
  expect(screen.queryByTestId('Kalan araştırma bütçesi')).toBeNull()
  expect(screen.queryByRole('link', { name: title })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Yenile' }))
  await waitFor(() => expect(read).toHaveBeenCalledTimes(3))
  expect(screen.queryByTestId('Aktif projeler')).toBeNull()
})

test('replaces a denied project title with its safe non-link label', async () => {
  let unavailable = false
  await mount(() => reply(data), { label: () => unavailable ? reply({}, 404) : reply(project) })
  const row = await screen.findByTestId(`progress-${id}`)
  await within(row).findByRole('link', { name: title })
  unavailable = true
  fireEvent.click(screen.getByRole('button', { name: 'Yenile' }))
  await within(row).findByText(`Proje #${id}`)
  expect(screen.queryByRole('link', { name: title })).toBeNull()
})

test('current-session HTTP 401 removes dashboard content', async () => {
  const read = vi.fn().mockImplementationOnce(() => reply(data)).mockImplementationOnce(() => reply({}, 401))
  await mount(read)
  await screen.findByTestId('Açık görevler')
  fireEvent.click(screen.getByRole('button', { name: 'Yenile' }))
  expect(await screen.findByText('Oturum kapalı')).toBeTruthy()
  expect(screen.queryByTestId('Açık görevler')).toBeNull()
})

test('an abandoned response cannot populate the next account dashboard', async () => {
  let close: ((response: Response) => void) | undefined
  const first = new Promise<Response>((resolve) => { close = resolve })
  const read = vi.fn().mockReturnValueOnce(first).mockImplementation(() => reply(empty))
  const { session } = await mount(read)
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1))
  await act(async () => { session.logout(); await session.login(credentials) })
  expect((await screen.findByTestId('Aktif projeler')).textContent).toBe('0')
  await act(async () => { close?.(Response.json(data)) })
  expect(screen.getByTestId('Aktif projeler').textContent).toBe('0')
  expect(screen.queryByText(title)).toBeNull()
  expect(screen.getByRole('heading', { name: 'Hoş geldiniz, Sentetik 2' })).toBeTruthy()
})

test('StrictMode consumes one request per visible summary, preview and authorized title', async () => {
  const { requests } = await mount(() => reply(data), { strict: true })
  await screen.findByText('Açık çağrı örneği')
  const row = await screen.findByTestId(`progress-${id}`)
  await within(row).findByRole('link', { name: title })
  const operations = requests.mock.calls.map(([path]) => path).filter((path) => !path.includes('/auth/'))
  expect(operations.sort()).toEqual([
    '/api/v1/dashboard/summary', '/api/v1/opportunities?limit=3&scope=published', `/api/v1/projects/${id}`,
  ])
})

test('bounds label lookups and computes chart ratios in exact integer minor units', () => {
  expect(projectLabelIds(data)).toEqual([id])
  expect(projectLabelIds({
    ...data, project_progress: Array.from({ length: 8 }, (_, i) => ({ ...data.project_progress[0], project_id: String(10 + i) })),
    upcoming_tasks: Array.from({ length: 8 }, (_, i) => ({ ...task, project_id: String(100 + i) })),
  })).toHaveLength(10)
  expect(budgetUtilization(budget)).toBe(57.75)
  expect(budgetUtilization(usd)).toBe(0)
  expect(budgetUtilization({ ...usd, allocated_amount: '900719925474099312.19', approved_amount: '900719925474099312.19' })).toBe(100)
  expect(budgetUtilization({ ...budget, allocated_amount: '900719925474099312.19', approved_amount: '450359962737049656.09' })).toBe(50)
  expect(selectBudget([budget, usd], 'EUR')).toEqual(budget)
  expect(selectBudget([], 'USD')).toBeUndefined()
})
