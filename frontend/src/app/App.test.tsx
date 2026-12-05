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

test('protects Mentor Center feedback and restores its project route after sign-in', async () => {
  const id = '9007199254740997'
  const scheduledAt = '2090-12-01T10:30:00Z'
  const projectPath = '/api/v1/projects/' + id
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/auth/login')) return Response.json(loginSuccess)
    if (url.endsWith('/auth/me')) return Response.json(identity)
    if (url === projectPath) return Response.json({ id, title: 'Mentor projesi', summary: '', status: 'active',
      opportunity_id: null, starts_at: scheduledAt, target_end_at: null, created_at: scheduledAt,
      progress_pct: null, remaining_amount: null, published_avg_score: null })
    if (url.startsWith(projectPath + '/mentor-feedback?')) return Response.json({
      items: [{ session_id: id, scheduled_at: scheduledAt, feedback: 'Tamamlanmış görüşme geri bildirimi' }], has_more: false,
    })
    return Response.json({ items: [], has_more: false })
  })
  vi.stubGlobal('fetch', fetch)
  view('/mentors/' + id)
  await screen.findByRole('heading', { name: 'Oturum aç' })
  expect(fetch.mock.calls.some(([url]) => url.startsWith(projectPath))).toBe(false)
  submit()
  await screen.findByText('Tamamlanmış görüşme geri bildirimi')
  expect(screen.getByTestId('location').textContent).toBe('/mentors/' + id)
  const link = screen.getAllByRole('link', { name: 'Mentor Merkezi' }).find((link) => link.getAttribute('aria-current') === 'page')
  expect(link).toBeTruthy()
  fireEvent.click(link!)
  await screen.findByRole('heading', { name: 'Mentor Merkezi' })
  expect(screen.getByTestId('location').textContent).toBe('/mentors')
})

test('restores the library deep route and opens the selector through mobile navigation', async () => {
  const id = '9007199254740999'
  const timestamp = '2026-11-01T10:00:00Z'
  const path = '/api/v1/projects/' + id
  const project = { id, title: 'Yetkili kütüphane projesi', summary: 'Sentetik özet', status: 'active',
    opportunity_id: null, starts_at: timestamp, target_end_at: null, created_at: timestamp }
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/auth/login')) return Response.json(loginSuccess)
    if (url.endsWith('/auth/me')) return Response.json(identity)
    if (url === path) return Response.json({ ...project, progress_pct: null, remaining_amount: null, published_avg_score: null })
    if (url.startsWith(path + '/library-resources?')) return Response.json({ items: [], has_more: false, can_write: false })
    return Response.json({ items: [project], has_more: false })
  })
  vi.stubGlobal('fetch', fetch)
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', '') }
    HTMLDialogElement.prototype.close = function () { this.removeAttribute('open') }
  }
  view('/library/' + id)
  await screen.findByRole('heading', { name: 'Oturum aç' })
  expect(fetch.mock.calls.some(([url]) => url.startsWith(path))).toBe(false)
  submit()
  await screen.findByRole('heading', { name: project.title })
  expect(screen.getByTestId('location').textContent).toBe('/library/' + id)
  fireEvent.click(screen.getByRole('button', { name: 'Gezinme menüsünü aç' }))
  const drawer = await screen.findByRole('dialog', { name: 'Ana gezinme' })
  fireEvent.click(within(drawer).getByRole('link', { name: 'Araştırma Kütüphanesi' }))
  expect(await screen.findByRole('link', { name: project.title })).toBeTruthy()
  expect(screen.getByTestId('location').textContent).toBe('/library')
  expect(screen.queryByRole('dialog', { name: 'Ana gezinme' })).toBeNull()
})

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
    .mockResolvedValueOnce(Response.json({ ...identity, roles: ['admin'] }))
    .mockImplementation((url: string) => Promise.resolve(Response.json(url.endsWith('/admin/summary') ? {
      accounts: 2, active_accounts: 1, active_admins: 1, role_counts: [{role: 'admin', accounts: 1}],
    } : { items: [], has_more: false }))))
  view('/admin')
  await screen.findByRole('heading', { name: 'Oturum aç' })
  submit()
  await screen.findByRole('heading', { name: 'Yönetim Merkezi' }, { timeout: 4000 })
  await screen.findByRole('heading', { name: 'Hesap özeti' })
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

test('saves exact nullable preferences, then reads back explicit grant, withdrawal and regrant', async () => {
  const profile = {
    availability_hours: null as string | null, interest_category: 'robotik' as string | null,
    experience_count: null as number | null, current_consent_version: 1, consent_version: null as number | null,
    consent_granted_at: null as string | null, consent_withdrawn_at: null as string | null, participating: false,
  }
  const writes: { path: string; body: unknown }[] = []
  let reads = 0
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit) => {
    if (url.endsWith('/auth/login')) return Response.json(loginSuccess)
    if (url.endsWith('/auth/me')) return Response.json(identity)
    if (url.endsWith('/profile')) {
      reads++
      return Response.json(profile)
    }
    const body = JSON.parse(String(init.body))
    writes.push({ path: url, body })
    if (url.endsWith('/preferences')) {
      Object.assign(profile, body)
      return Response.json(profile)
    }
    profile.participating = url.endsWith('/consent')
    profile.consent_version = 1
    profile.consent_granted_at = '2026-11-01T10:00:00Z'
    profile.consent_withdrawn_at = profile.participating ? null : '2026-11-01T11:00:00Z'
    return Response.json({ changed: true, profile })
  }))
  view('/settings')
  await screen.findByRole('heading', { name: 'Oturum aç' })
  submit()
  await screen.findByText('Katılmıyorsunuz')
  const checkbox = screen.getByRole<HTMLInputElement>('checkbox', { name: /sürüm 1/ })
  expect(checkbox.checked).toBe(false)
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Rıza ver' }).disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Haftalık uygunluk (saat)'), { target: { value: '12,50' } })
  fireEvent.change(screen.getByLabelText('İlgi kategorisi'), { target: { value: '' } })
  fireEvent.click(screen.getByRole('button', { name: 'Tercihleri kaydet' }))
  await screen.findByText('Tercihler kaydedildi.')
  expect(screen.getByText('Katılmıyorsunuz')).toBeTruthy()
  expect(screen.getByLabelText<HTMLInputElement>('Haftalık uygunluk (saat)').value).toBe('12.50')
  expect(writes).toEqual([{ path: '/api/v1/team-builder/preferences', body: {
    availability_hours: '12.50', interest_category: null, experience_count: null,
  } }])

  fireEvent.click(checkbox)
  fireEvent.click(screen.getByRole('button', { name: 'Rıza ver' }))
  await screen.findByText('Katılıyorsunuz')
  fireEvent.click(screen.getByRole('button', { name: 'Rızayı geri çek' }))
  await screen.findByText('Katılmıyorsunuz')
  const regrant = screen.getByRole<HTMLButtonElement>('button', { name: 'Yeniden rıza ver' })
  expect(regrant.disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox', { name: /sürüm 1/ }))
  fireEvent.click(regrant)
  await screen.findByText('Katılıyorsunuz')
  expect(writes.slice(1)).toEqual([
    { path: '/api/v1/team-builder/consent', body: { version: 1 } },
    { path: '/api/v1/team-builder/withdrawal', body: {} },
    { path: '/api/v1/team-builder/consent', body: { version: 1 } },
  ])
  expect(reads).toBe(5)
})

test('selects only authorized projects and displays returned scores and project context', async () => {
  const allowed = '9007199254740999'
  const hidden = '3'
  const project = { id: allowed, title: 'Sentetik ekip projesi', summary: 'Özet', status: 'active',
    opportunity_id: null, created_at: '2026-11-01T10:00:00Z', starts_at: '2026-11-01T10:00:00Z', target_end_at: null }
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/auth/login')) return Response.json(loginSuccess)
    if (url.endsWith('/auth/me')) return Response.json(identity)
    if (url.startsWith('/api/v1/projects?')) {
      return Response.json(url.includes('offset=12')
        ? { items: [], has_more: false, next_offset: null }
        : { items: [project, { ...project, id: hidden, title: 'Kapsam dışı proje' }], has_more: true, next_offset: 12 })
    }
    if (url.endsWith(`/${hidden}/recommendation-context`)) return Response.json({}, { status: 404 })
    if (url.endsWith(`/${allowed}/recommendation-context`)) return Response.json({
      project_id: allowed, capacity: 6, active_members: 2, remaining_capacity: 4, total_gap: '6',
      required_skills: [{ skill_id: '1', skill_label: 'Veri analizi', required_proficiency: 3,
        required_members: 7, qualified_active_members: '1', gap: 6 }],
    })
    if (url.endsWith(`/${allowed}/recommendations`)) return Response.json({ items: [{
      user_id: '9007199254741001', display_name: 'Sentetik aday', total_score: '9.17',
      explanation: { coverage_score: '9.17', availability_score: '0.01', interest_score: '0.00',
        experience_score: '0.00', total_gap: '6', covered_slots: '1',
        matched_skills: [{ skill_id: '1', skill_label: 'Veri analizi', gap: 6 }] },
    }] })
    if (url.endsWith(`/${allowed}`)) return Response.json({
      ...project, progress_pct: null, remaining_amount: null, published_avg_score: null,
    })
    return Response.json({ items: [], has_more: false, next_offset: null })
  })
  vi.stubGlobal('fetch', fetch)
  view('/team-builder')
  await screen.findByRole('heading', { name: 'Oturum aç' })
  submit()
  await screen.findByRole('link', { name: project.title })
  expect(screen.queryByText('Kapsam dışı proje')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  await screen.findByText('Bu sayfada 0 proje')
  fireEvent.click(screen.getByRole('button', { name: 'Önceki' }))
  fireEvent.click(await screen.findByRole('link', { name: project.title }))

  await screen.findByRole('heading', { name: /Sentetik aday/ })
  expect(screen.getByText(/6 kişi · 4 boş yer/)).toBeTruthy()
  expect(screen.getByText('Toplam açık yuva: 6')).toBeTruthy()
  expect(screen.getByText(/Gerekli seviye 3/)).toBeTruthy()
  expect(screen.getByText('0.01')).toBeTruthy()
  expect(screen.getAllByText('9.17')).toHaveLength(2)
  expect(screen.getByRole('link', { name: 'Öneri katılım ayarları' }).getAttribute('href'))
    .toBe('/settings#recommendation-participation')
  fireEvent.click(screen.getByRole('link', { name: /üyeliği elle değerlendir/ }))
  await screen.findByRole('heading', { name: 'Ekip' })
  expect(screen.getByTestId('location').textContent).toBe(`/projects/${allowed}`)
})
