import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import { AuthProvider } from '../auth/AuthProvider'
import { safeReturnPath } from '../routes/returnPath'
import { App } from './App'
import { createQueryClient } from './queryClient'

function Location() { return <span data-testid="location">{useLocation().pathname}</span> }

function view(path = '/login') {
  render(<QueryClientProvider client={createQueryClient()}>
    <AuthProvider><MemoryRouter initialEntries={[path]}><App /><Location /></MemoryRouter></AuthProvider>
  </QueryClientProvider>)
}

function submit() {
  fireEvent.change(screen.getByLabelText('E-posta adresi'), { target: { value: 'synthetic@example.invalid' } })
  fireEvent.change(screen.getByLabelText('Parola'), { target: { value: '  unchanged  ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Oturum aç' }))
}

const loginSuccess = { access_token: 'test.token.value', token_type: 'bearer', expires_in: 900 }
const identity = { id: 2, display_name: 'Sentetik Kullanıcı', is_active: true, roles: ['student', 'evaluator'] }

test('protects deep links and restores an allowed route with verified identity', async () => {
  const projectId = '9007199254740999'
  const timestamp = '2026-11-01T10:00:00Z'
  const path = `/api/v1/projects/${projectId}`
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/auth/login')) return Response.json(loginSuccess)
    if (url.endsWith('/auth/me')) return Response.json(identity)
    if (url === path) return Response.json({
      id: projectId, title: 'Sentetik proje ayrıntısı', summary: 'Sentetik araştırma özeti', status: 'active',
      opportunity_id: null, starts_at: timestamp, target_end_at: null, created_at: timestamp,
      progress_pct: null, remaining_amount: null, published_avg_score: null,
    })
    if (url === `${path}/progress`) return Response.json({ code: 'not_found' }, { status: 404 })
    return Response.json({ items: [], has_more: false, next_offset: null })
  })
  vi.stubGlobal('fetch', fetch)
  view(`/projects/${projectId}`)
  await screen.findByRole('heading', { name: 'Oturum aç' })
  expect(screen.getByTestId('location').textContent).toBe('/login')
  expect(fetch.mock.calls.some(([url]) => url === path)).toBe(false)
  submit()
  await screen.findByRole('heading', { name: 'Sentetik proje ayrıntısı' })
  expect(screen.getByTestId('location').textContent).toBe(`/projects/${projectId}`)
  expect(screen.getByText('Öğrenci · Değerlendirici')).toBeTruthy()
  expect(screen.queryByRole('link', { name: 'Yönetim' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: /Hesap menüsü/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Oturumu kapat' }))
  await screen.findByRole('heading', { name: 'Oturum aç' })
  expect(screen.queryByText('Sentetik Kullanıcı')).toBeNull()
  expect(screen.queryByText('Sentetik proje ayrıntısı')).toBeNull()
})

test('restores a permitted admin route and shows only approved current roles', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(Response.json(loginSuccess))
    .mockResolvedValueOnce(Response.json({ ...identity, roles: ['admin'] })))
  view('/admin')
  await screen.findByRole('heading', { name: 'Oturum aç' })
  submit()
  await screen.findByRole('heading', { name: 'Yönetim' })
  expect(within(screen.getByRole('navigation', { name: 'Ana gezinme' })).getByRole('link', { name: 'Yönetim' })).toBeTruthy()
})

test('returns an auditor from a disallowed login target to the dashboard', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(Response.json(loginSuccess))
        .mockResolvedValueOnce(Response.json({ ...identity, roles: ['auditor'] }))
    .mockImplementation((url: string) => Promise.resolve(Response.json(url.endsWith('/dashboard/summary') ? {
      visible_projects_by_status: {}, visible_active_project_count: 0, visible_open_task_count: 0,
      open_opportunity_count: 0, upcoming_tasks: [], project_progress: [], budgets_by_currency: [],
    } : { items: [], has_more: false, next_offset: null, next_cursor: null }))))
  view('/admin')
  await screen.findByRole('heading', { name: 'Oturum aç' })
  submit()
  await screen.findByRole('heading', { name: 'Ana Panel' }, { timeout: 4000 })
  expect(screen.queryByRole('link', { name: 'Yönetim' })).toBeNull()
})

test('keeps generic invalid credentials, clears the password, and suppresses raw errors', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ code: 'invalid_credentials', message: 'private details' }, { status: 401 })))
  view()
  submit()
  expect((await screen.findByRole('alert')).textContent).toContain('E-posta veya parola doğrulanamadı.')
  expect(screen.getByLabelText<HTMLInputElement>('Parola').value).toBe('')
  expect(screen.getByLabelText('Parola').getAttribute('aria-invalid')).toBe('true')
  expect(screen.queryByText('private details')).toBeNull()
})

test('exposes a busy form with no authenticated content while login is in flight', async () => {
  vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})))
  view()
  submit()
  const button = await screen.findByRole<HTMLButtonElement>('button', { name: 'Oturum açılıyor' })
  expect(button.disabled).toBe(true)
  await waitFor(() => expect(screen.getByRole('status').textContent).toBe('Oturum açılıyor.'))
  expect(screen.queryByRole('link', { name: 'Projelerim' })).toBeNull()
})

test('restricts stored destinations to recognized internal paths and permitted roles', () => {
  for (const invalid of ['https://example.invalid', '//example.invalid', 'javascript:alert(1)', '/%2fhost',
    '/projects/01', '/projects/9223372036854775808', '/admin', '/projects?bearer=value', null]) {
    expect(safeReturnPath(invalid, ['student'])).toBe('/dashboard')
  }
  expect(safeReturnPath('/projects/9223372036854775807', ['student'])).toBe('/projects/9223372036854775807')
  expect(safeReturnPath('/admin', ['student', 'admin'])).toBe('/admin')
})
