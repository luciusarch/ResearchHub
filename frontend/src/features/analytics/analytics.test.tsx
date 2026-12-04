import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import type { ApiSchemas } from '../../api/generated'
import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import { invalidateAfterWrite, invalidateAnalytics, invalidateApplication, invalidateWorkspace } from '../../api/queries'
import { AuthProvider } from '../../auth/AuthProvider'

vi.mock('recharts', () => ({
  ResponsiveContainer: () => null, BarChart: () => null, Bar: () => null, XAxis: () => null, YAxis: () => null,
}))

const id = '9007199254740997'
const summary: ApiSchemas['AnalyticsSummary'] = {
  project_count: 2, projects_by_status: { active: 2 }, progress_project_count: 2,
  eligible_count: 5, done_count: 1, progress_pct: '20.00', success_project_count: 1,
  application_count: 3, accepted_count: 0, acceptance_pct: '0.00', finance_project_count: 2,
  finance_by_currency: [
    { currency: 'TRY', project_count: 1, allocated_amount: '100.00', approved_amount: '57.75',
      pending_amount: '2000000000079.98', remaining_amount: '42.25' },
    { currency: 'USD', project_count: 1, allocated_amount: '0.00', approved_amount: '0.00',
      pending_amount: '0.00', remaining_amount: '0.00' },
  ],
}
const project: ApiSchemas['AnalyticsProject'] = {
  id, title: 'Kurgu rapor', status: 'active', eligible_count: 4, done_count: 1, progress_pct: '25.00',
  application_count: null, accepted_count: null, published_avg_score: null, currency: null,
  allocated_amount: null, approved_amount: null, pending_amount: null, remaining_amount: null, utilization_pct: null,
}
const reply = (value: unknown, status = 200) => Response.json(value, { status })

async function start(handler: (url: URL) => Response | Promise<Response> | undefined = () => undefined, path = '/analytics', roles = ['student']) {
  const fetch = vi.fn(async (input: string) => {
    const url = new URL(input, 'http://localhost')
    if (url.pathname.endsWith('/auth/login')) return reply({ access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 })
    if (url.pathname.endsWith('/auth/me')) return reply({ id: 2, display_name: 'Kurgu hesap', is_active: true, roles })
    return handler(url) ?? (url.pathname.endsWith('/summary') ? reply(summary) : reply({ items: [project], has_more: false }))
  })
  vi.stubGlobal('fetch', fetch)
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false } })
  render(<QueryClientProvider client={client}><AuthProvider><MemoryRouter initialEntries={[path]}><App /></MemoryRouter></AuthProvider></QueryClientProvider>)
  await screen.findByRole('heading', { name: 'Oturum aç' })
  expect(fetch.mock.calls.some(([url]) => url.includes('/analytics/'))).toBe(false)
  signIn()
  return { fetch, client }
}

function signIn() {
  fireEvent.change(screen.getByLabelText('E-posta adresi'), { target: { value: 'fixture@example.invalid' } })
  fireEvent.change(screen.getByLabelText('Parola'), { target: { value: 'fixture-password' } })
  fireEvent.click(screen.getByRole('button', { name: 'Oturum aç' }))
}

test('protected overview displays server rates, report coverage, exact currencies and hidden reports', async () => {
  await start()
  expect(await screen.findByText('%20,00 · 1 / 5 görev')).toBeTruthy()
  expect(screen.getByText('%0,00 · 0 / 3 başvuru')).toBeTruthy()
  expect(screen.getByText('1 / 2 proje')).toBeTruthy()
  expect(screen.getByText(/2\.000\.000\.000\.079,98/)).toBeTruthy()
  expect(screen.getByText('USD · 1 proje')).toBeTruthy()
  expect(screen.getByText('Planlanıyor', { selector: 'dt' })).toBeTruthy()
  expect(await screen.findByText('Başarı · Yetkili rapor bulunamadı')).toBeTruthy()
})

test('collection uses the server offset and resets it when filters change', async () => {
  const { fetch } = await start((url) => {
    if (url.pathname.endsWith('/analytics/projects')) {
      return reply({ items: [project], has_more: url.searchParams.get('offset') === '0', next_offset: 7 })
    }
  })
  await screen.findByRole('link', { name: project.title })
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  await screen.findByRole('link', { name: project.title })
  fireEvent.change(screen.getByLabelText('Proje durumu'), { target: { value: 'active' } })
  await screen.findByRole('link', { name: project.title })
  fireEvent.change(screen.getByLabelText('Proje başlığı'), { target: { value: 'Kurgu' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ara' }))
  await screen.findByRole('link', { name: project.title })
  const calls = fetch.mock.calls.map(([url]) => new URL(url, 'http://localhost'))
  expect(calls.some((url) => url.searchParams.get('offset') === '7')).toBe(true)
  expect(calls.some((url) => url.searchParams.get('status') === 'active' && url.searchParams.get('q') === 'Kurgu'
    && url.searchParams.get('offset') === '0')).toBe(true)
})

test('null rates stay distinct from zero and absent published evaluations', async () => {
  await start((url) => url.pathname.endsWith('/summary') ? reply({ ...summary, progress_pct: null,
    eligible_count: 0, done_count: 0, application_count: 0, acceptance_pct: null }) : reply({
    items: [{ ...project, application_count: 0, accepted_count: 0 }], has_more: false,
  }))
  expect(await screen.findByText('Veri yok · 0 / 0 görev')).toBeTruthy()
  expect(screen.getByText('Veri yok · 0 / 0 başvuru')).toBeTruthy()
  expect(await screen.findByText('Değerlendirme yayımlanmamış')).toBeTruthy()
})

const projectPath = '/api/v1/projects/' + id
const at = '2026-01-01T00:00:00Z'
const detail = { id, title: 'Kurgu proje ayrıntısı', status: 'active', summary: '', opportunity_id: null,
  starts_at: at, target_end_at: null, created_at: at, progress_pct: '25.00', published_avg_score: '0.00', remaining_amount: null }

test('direct protected project loads scoped reports and paginates canonical members', async () => {
  let revoked = false
  const { fetch, client } = await start((url) => {
    if (url.pathname === projectPath) return revoked ? reply({ code: 'not_found' }, 404) : reply(detail)
    if (url.pathname.endsWith('/progress')) return reply({ project_id: id, eligible_count: 4, done_count: 1, progress_pct: '25.00' })
    if (url.pathname.endsWith('/success')) return reply({ project_id: id, application_count: 1, accepted_count: 0, published_avg_score: '0.00' })
    if (url.pathname.endsWith('/budget')) return reply({ code: 'not_found' }, 404)
    if (url.pathname.endsWith('/members')) return reply({ items: [{
      user_id: '3', display_name: 'Yetkili kurgu üye', member_role: 'member', joined_at: at,
    }], has_more: false })
    if (url.pathname.endsWith('/workload')) {
      const first = url.searchParams.get('offset') === '0'
      return reply({ items: [{ project_id: id, user_id: first ? '3' : id, open_count: 8, done_count: 1 }],
        has_more: first, next_offset: first ? 9 : null })
    }
  }, '/analytics/' + id)
  expect(await screen.findByRole('heading', { name: detail.title })).toBeTruthy()
  expect(await screen.findByText('Yayımlanmış değerlendirme puanı 0.00')).toBeTruthy()
  expect(await screen.findByRole('rowheader', { name: 'Yetkili kurgu üye' })).toBeTruthy()
  expect(screen.queryByRole('link', { name: 'Proje bütçesi' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  expect(await screen.findByRole('rowheader', { name: 'Üye #' + id })).toBeTruthy()
  expect(fetch.mock.calls.some(([url]) => url.includes('/analytics/projects'))).toBe(false)
  const workloadKeys = () => client.getQueryCache().findAll()
    .filter((query) => query.queryKey[2] === 'list_project_workload')
  expect(workloadKeys()).toHaveLength(2)
  revoked = true
  fireEvent.click(screen.getByRole('button', { name: 'Proje kapsamını yenile' }))
  await screen.findByText('Proje raporu görüntülenemiyor.')
  await waitFor(() => expect(workloadKeys()).toHaveLength(0))
})

test('scoped mentor rows and accessible current-page progress use exact identifiers', async () => {
  await start((url) => url.pathname.endsWith('/mentor/workload') ? reply({
    items: [{ advisor_id: id, active_project_count: 3, upcoming_session_count: 5 }], has_more: false,
  }) : undefined, '/analytics', ['advisor'])
  expect(await screen.findByRole('rowheader', { name: 'Danışman #' + id })).toBeTruthy()
  const meter = await screen.findByRole('meter', { name: 'Kurgu rapor ilerlemesi' })
  expect(meter.getAttribute('aria-valuetext')).toBe('%25,00')
  expect(screen.getByRole('link', { name: project.title }).getAttribute('href')).toBe('/analytics/' + id)
})

test('transient failure retains authorized summary, forbidden clears it', async () => {
  let mode = 200
  const { client } = await start((url) => url.pathname.endsWith('/summary') && mode !== 200
    ? reply({ code: 'forbidden' }, mode) : undefined)
  await screen.findByText('%20,00 · 1 / 5 görev')
  mode = 503
  fireEvent.click(screen.getByRole('button', { name: 'Özeti yenile' }))
  await screen.findByText(/Son doğrulanan değerler/)
  expect(screen.getByText('%20,00 · 1 / 5 görev')).toBeTruthy()
  mode = 403
  fireEvent.click(screen.getByRole('button', { name: 'Özeti yenile' }))
  await waitFor(() => expect(screen.queryByText('%20,00 · 1 / 5 görev')).toBeNull())
  const key = client.getQueryCache().findAll().find((item) => item.queryKey[2] === 'get_analytics_summary')!
  expect(key.state.data).toEqual({ kind: 'denied' })
})

test('existing mutation invalidations refresh both analytics collections', async () => {
  const { client, fetch } = await start()
  await screen.findByRole('link', { name: project.title })
  const summaryKey = client.getQueryCache().findAll().find((query) => query.queryKey[2] === 'get_analytics_summary')!
  const generation = Number(summaryKey.queryKey[1])
  const paths = () => fetch.mock.calls.filter(([url]) => url.includes('/analytics/')).length
  for (const refresh of [
    () => invalidateWorkspace(client, generation, 'task', id, id),
    () => invalidateAfterWrite(client, generation, 'expense', id),
    () => invalidateApplication(client, generation, id, '1'),
    () => invalidateAnalytics(client, generation),
  ]) {
    const before = paths()
    await refresh()
    expect(paths()).toBe(before + 2)
  }
})

test('logout drops cached reports and a late summary cannot populate the next session', async () => {
  let release!: (response: Response) => void
  const pending = new Promise<Response>((resolve) => { release = resolve })
  let phase = 'initial'
  const { fetch, client } = await start((url) => {
    if (!url.pathname.endsWith('/summary')) return
    if (phase === 'refresh') return pending
    if (phase === 'next') return reply({ ...summary, project_count: 0, projects_by_status: {},
      progress_pct: null, eligible_count: 0, done_count: 0, finance_by_currency: [] })
  })
  await screen.findByText('%20,00 · 1 / 5 görev')
  phase = 'refresh'
  fireEvent.click(screen.getByRole('button', { name: 'Özeti yenile' }))
  await waitFor(() => expect(fetch.mock.calls.filter(([url]) => url.endsWith('/analytics/summary'))).toHaveLength(2))
  fireEvent.click(screen.getByRole('button', { name: /Hesap menüsü/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Oturumu kapat' }))
  await screen.findByRole('heading', { name: 'Oturum aç' })
  expect(client.getQueryCache().findAll({ queryKey: ['private'] })).toHaveLength(0)
  phase = 'next'
  signIn()
  await screen.findByRole('heading', { name: 'Analitik ve Başarı Raporları' })
  await act(async () => { release(reply(summary)) })
  expect(screen.queryByText('%20,00 · 1 / 5 görev')).toBeNull()
})

test('loading a second project keeps the first project reports out of the new view', async () => {
  const other = '9007199254740999'
  let release!: (response: Response) => void
  const pending = new Promise<Response>((resolve) => { release = resolve })
  const { fetch } = await start((url) => {
    if (url.pathname === projectPath) return reply(detail)
    if (url.pathname === '/api/v1/projects/' + other) return pending
    if (url.pathname === projectPath + '/progress') {
      return reply({ project_id: id, progress_pct: '75.00', eligible_count: 4, done_count: 3 })
    }
    if (url.pathname.endsWith('/analytics/projects')) return reply({
      items: [project, { ...project, id: other, title: 'İkinci kurgu rapor' }], has_more: false,
    })
  }, '/analytics/' + id)
  await screen.findByText(/%75,00/)
  fireEvent.click(screen.getByRole('link', { name: 'Analitik özetine dön' }))
  fireEvent.click(await screen.findByRole('link', { name: 'İkinci kurgu rapor' }))
  await waitFor(() => expect(fetch.mock.calls.some(([url]) => url === '/api/v1/projects/' + other)).toBe(true))
  expect(screen.queryByText(/%75,00/)).toBeNull()
  expect(screen.queryByRole('heading', { name: detail.title })).toBeNull()
  await act(async () => { release(reply({ code: 'not_found' }, 404)) })
  expect(await screen.findByText('Proje raporu görüntülenemiyor.')).toBeTruthy()
})
