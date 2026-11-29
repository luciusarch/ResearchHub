import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import { expect, test, vi } from 'vitest'

import { SystemStatus } from './SystemStatus'

function renderStatus() {
  const queryClient = new QueryClient()
  render(
    <QueryClientProvider client={queryClient}>
      <SystemStatus />
    </QueryClientProvider>,
  )
}

function row(label: string) {
  return within(screen.getByText(label).closest('.status-item') as HTMLElement)
}

test('renders the status screen and shows pending network checks', () => {
  vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})))

  renderStatus()

  expect(screen.getByRole('heading', { name: 'ResearchHub' })).toBeTruthy()
  expect(screen.getByText('From Ideas to Impact')).toBeTruthy()
  expect(row('Ön yüz').getByText('Çalışıyor')).toBeTruthy()
  expect(row('API bağlantısı').getByText('Kontrol ediliyor')).toBeTruthy()
  expect(row('Veritabanı bağlantısı').getByText('Kontrol ediliyor')).toBeTruthy()
})

test('shows connected when both health endpoints respond successfully', async () => {
  const fetchMock = vi.fn((path: string) => Promise.resolve(Response.json({
    status: path === '/health/live' ? 'alive' : 'ready',
  })))
  vi.stubGlobal('fetch', fetchMock)

  renderStatus()

  expect(await row('API bağlantısı').findByText('Bağlı')).toBeTruthy()
  expect(await row('Veritabanı bağlantısı').findByText('Bağlı')).toBeTruthy()
  expect(fetchMock.mock.calls.map(([path]) => path).sort()).toEqual([
    '/health/live', '/health/ready',
  ])
})

test('keeps the API connected when PostgreSQL readiness returns 503', async () => {
  vi.stubGlobal('fetch', vi.fn((path: string) => Promise.resolve(
    path === '/health/live'
      ? Response.json({ status: 'alive' })
      : Response.json({ status: 'unavailable' }, { status: 503 }),
  )))

  renderStatus()

  expect(await row('API bağlantısı').findByText('Bağlı')).toBeTruthy()
  expect(await row('Veritabanı bağlantısı').findByText('Erişilemiyor')).toBeTruthy()
})

test('shows both remote services unavailable after a network failure', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Network failure')))

  renderStatus()

  expect(await row('API bağlantısı').findByText('Erişilemiyor')).toBeTruthy()
  expect(await row('Veritabanı bağlantısı').findByText('Erişilemiyor')).toBeTruthy()
})
