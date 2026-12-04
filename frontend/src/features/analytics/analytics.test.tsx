import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import type { ApiSchemas } from '../../api/generated'
import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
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

async function start(handler: (url: URL) => Response | Promise<Response> | undefined = () => undefined, path = '/analytics') {
  const fetch = vi.fn(async (input: string) => {
    const url = new URL(input, 'http://localhost')
    if (url.pathname.endsWith('/auth/login')) return reply({ access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 })
    if (url.pathname.endsWith('/auth/me')) return reply({ id: 2, display_name: 'Kurgu hesap', is_active: true, roles: ['student'] })
    return handler(url) ?? (url.pathname.endsWith('/summary') ? reply(summary) : reply({ items: [project], has_more: false }))
  })
  vi.stubGlobal('fetch', fetch)
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false } })
  render(<QueryClientProvider client={client}><AuthProvider><MemoryRouter initialEntries={[path]}><App /></MemoryRouter></AuthProvider></QueryClientProvider>)
  await screen.findByRole('heading', { name: 'Oturum aç' })
  expect(fetch.mock.calls.some(([url]) => url.includes('/analytics/'))).toBe(false)
  fireEvent.change(screen.getByLabelText('E-posta adresi'), { target: { value: 'fixture@example.invalid' } })
  fireEvent.change(screen.getByLabelText('Parola'), { target: { value: 'fixture-password' } })
  fireEvent.click(screen.getByRole('button', { name: 'Oturum aç' }))
  return { fetch, client }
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
  await screen.findByText(project.title)
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  await screen.findByText(project.title)
  fireEvent.change(screen.getByLabelText('Proje durumu'), { target: { value: 'active' } })
  await screen.findByText(project.title)
  fireEvent.change(screen.getByLabelText('Proje başlığı'), { target: { value: 'Kurgu' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ara' }))
  await screen.findByText(project.title)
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
