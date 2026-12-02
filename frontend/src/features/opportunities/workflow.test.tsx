import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { useSyncExternalStore } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, test, vi } from 'vitest'
import type { ApiSchemas } from '../../api/generated'
import { createQueryClient } from '../../app/queryClient'
import { Session } from '../../auth/session'
import type { Role } from '../../i18n/tr'
import { safeReturnPath } from '../../routes/returnPath'
import ApplicationCenter from '../applications/ApplicationCenter'
import OpportunityCenter from './OpportunityCenter'

const opportunityId = '9223372036854775807'
const projectId = '9007199254740993'
const timestamp = '2027-01-01T00:00:00Z'
const opportunity: ApiSchemas['Opportunity'] = {
  opportunity_id: opportunityId, title: 'Kurgu iklim çağrısı', organizer: 'Kurgu kurum', category: 'İklim',
  closes_at: timestamp, max_team_size: 4, eligibility_text: null, opens_at: null, status: null,
}
const project: ApiSchemas['ProjectDetail'] = {
  id: projectId, title: 'Kurgu ölçüm projesi', status: 'planning', opportunity_id: opportunityId, summary: 'Kurgu',
  starts_at: timestamp, target_end_at: null, created_at: timestamp, progress_pct: null, remaining_amount: null, published_avg_score: null,
}
const { progress_pct: _progress, remaining_amount: _budget, published_avg_score: _score, ...projectListRow } = project
const application: ApiSchemas['Application'] = {
  id: '9223372036854775806', project_id: projectId, opportunity_id: opportunityId, status: 'submitted', submitted_at: timestamp,
}
const leader = { user_id: '1', display_name: null, joined_at: timestamp, member_role: 'leader' }
const credentials = { email: 'fixture@example.invalid', password: 'synthetic fixture' }
const page = <T,>(items: T[], has_more = false, next_offset: number | null = null) => ({ items, has_more, next_offset })
const reply = (value: unknown, status = 200) => Response.json(value, { status })

type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response> | undefined

async function mount(path: string, handler?: Handler, roles: Role[] = ['student']) {
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false }, mutations: { retry: false } })
  const session = new Session(client)
  let actor = 0
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/auth/login')) return reply({ access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 })
    if (url.pathname.endsWith('/auth/me')) return reply({ id: ++actor, roles, display_name: 'Kurgu hesap', is_active: true })
    const custom = handler?.(url, init)
    if (custom) return custom
    if (url.pathname === '/api/v1/opportunities') return reply(page([opportunity]))
    if (url.pathname === `/api/v1/opportunities/${opportunityId}`) return reply(opportunity)
    if (url.pathname === '/api/v1/projects') return reply(page([projectListRow, { ...projectListRow, id: '7', title: 'Başka fırsat', opportunity_id: '7' },
      { ...projectListRow, id: '8', title: 'Bitmiş proje', status: 'completed' }]))
    if (url.pathname === `/api/v1/projects/${projectId}`) return reply(project)
    if (url.pathname.endsWith('/members')) return reply(page([leader]))
    if (url.pathname === '/api/v1/applications') return reply(page([]))
    if (url.pathname.endsWith(`/applications/${application.id}`)) return reply(application)
    if (init?.method === 'POST') return reply({ application_id: application.id }, 201)
    throw new Error('Unexpected product request')
  })
  vi.stubGlobal('fetch', fetch)
  await session.login(credentials)
  function View() {
    const state = useSyncExternalStore(session.subscribe, session.snapshot)
    if (state.phase !== 'authenticated') return <p>Oturum kapalı</p>
    const auth = { session, identity: state.identity, generation: state.generation }
    return <Routes>
      <Route path="/opportunities" element={<OpportunityCenter key={state.generation} {...auth} />} />
      <Route path="/opportunities/:opportunityId" element={<OpportunityCenter key={state.generation} {...auth} />} />
      <Route path="/applications" element={<ApplicationCenter key={state.generation} {...auth} />} />
      <Route path="/applications/:applicationId" element={<ApplicationCenter key={state.generation} {...auth} />} />
    </Routes>
  }
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><View /></MemoryRouter></QueryClientProvider>)
  return { session, fetch, posts: () => fetch.mock.calls.filter(([path, init]) => path.endsWith('/applications') && init?.method === 'POST') }
}

afterEach(() => vi.unstubAllGlobals())

async function choose() {
  fireEvent.change(await screen.findByLabelText('Fırsata bağlı proje'), { target: { value: projectId } })
}

async function confirm() {
  await choose()
  fireEvent.click(await screen.findByRole('button', { name: 'Başvuruya hazırlan' }))
  return screen.getByRole('button', { name: 'Başvuruyu gönder' })
}

test('searches title and organizer plus an exact category, uses the returned offset and resets on filter submission', async () => {
  const seen: URL[] = []
  await mount('/opportunities', (url) => {
    if (!url.pathname.endsWith('/opportunities')) return
    seen.push(url)
    if (url.searchParams.has('q')) return reply(page([]))
    return reply(page([opportunity], true, url.searchParams.get('offset') === '0' ? 21 : null))
  })
  expect((await screen.findByRole('link', { name: opportunity.title })).getAttribute('href')).toBe(`/opportunities/${opportunityId}`)
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  await screen.findByText(/Sayfalama sınırına/)
  expect(seen.at(-1)?.searchParams.get('offset')).toBe('21')
  expect((screen.getByRole('button', { name: 'Sonraki' }) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Başlık veya düzenleyen'), { target: { value: '  Kurgu  ' } })
  fireEvent.change(screen.getByLabelText('Kategori (tam eşleşme)'), { target: { value: 'İklim' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ara' }))
  await screen.findByText('Bu filtrelere uyan fırsat bulunamadı.')
  expect(Object.fromEntries(seen.at(-1)!.searchParams)).toMatchObject({ q: 'Kurgu', category: 'İklim', scope: 'published', offset: '0', limit: '12' })
})

test('asks for owned data only for coordinators and shows actual returned fields', async () => {
  const { fetch } = await mount(`/opportunities/${opportunityId}?scope=owned`, (url) => {
    if (url.searchParams.get('scope') === 'owned') return reply({ ...opportunity, status: 'draft', eligibility_text: 'Kurgu koşul', opens_at: timestamp })
  }, ['coordinator'])
  await screen.findByText('Kurgu koşul')
  expect(screen.getByText('Taslak')).toBeTruthy()
  expect(screen.queryByText('Projeyle başvur')).toBeNull()
  expect(fetch.mock.calls.some(([url]) => url.endsWith('?scope=owned'))).toBe(true)
})

test('keeps published fields private even on a requested owned URL and rejects invalid return paths', async () => {
  const { fetch } = await mount(`/opportunities/${opportunityId}?scope=owned`, (url) => {
    if (url.pathname.endsWith(opportunityId)) return reply({ ...opportunity, status: 'draft', eligibility_text: 'Gizli koşul' })
  })
  await screen.findByText(/uygunluk koşullarının ayrıntısı sunulmuyor/)
  expect(screen.queryByText('Gizli koşul')).toBeNull()
  expect(fetch.mock.calls.some(([url]) => url.endsWith('?scope=owned'))).toBe(false)
  expect(safeReturnPath(`/applications/${opportunityId}`)).toBe(`/applications/${opportunityId}`)
  for (const path of ['/applications/9223372036854775808', '/opportunities/0', '/opportunities/-1', '/applications/%31', '//example.org', '/admin']) {
    expect(safeReturnPath(path, ['student'])).toBe('/dashboard')
  }
})

test('blocks ordinary members and incomplete leadership reads, excluding mismatched and completed projects', async () => {
  let visible = page([{ ...leader, member_role: 'member' }], true, 25)
  await mount(`/opportunities/${opportunityId}`, (url) => url.pathname.endsWith('/members') ? reply(visible) : undefined)
  await choose()
  expect(await screen.findByText('Aktif lider değilsiniz')).toBeTruthy()
  expect(screen.queryByText('Başka fırsat')).toBeNull()
  expect(screen.queryByText('Bitmiş proje')).toBeNull()
  expect(screen.queryByRole('button', { name: 'Başvuruya hazırlan' })).toBeNull()
  fireEvent.change(screen.getByLabelText('Fırsata bağlı proje'), { target: { value: '' } })
  visible = page([], true, 25)
  await choose()
  expect(await screen.findByText('Aktif liderlik doğrulanamadı')).toBeTruthy()
})

test('cancels confirmation, synchronously guards duplicate dispatch and preserves a committed 201 on read-back failure', async () => {
  const { posts } = await mount(`/opportunities/${opportunityId}`, (url) =>
    url.pathname.endsWith(`/applications/${application.id}`) ? reply({}, 503) : undefined)
  await confirm()
  fireEvent.click(screen.getByRole('button', { name: 'Vazgeç' }))
  const prepare = screen.getByRole('button', { name: 'Başvuruya hazırlan' })
  expect(document.activeElement).toBe(prepare)
  expect(posts()).toHaveLength(0)
  fireEvent.click(prepare)
  const button = screen.getByRole('button', { name: 'Başvuruyu gönder' })
  act(() => { button.click(); button.click() })
  await screen.findByText(/ayrıntıları henüz okunamadı/)
  expect(posts()).toHaveLength(1)
  expect(posts()[0][0]).toBe(`/api/v1/projects/${projectId}/applications`)
  expect(posts()[0][1]?.body).toBe('{}')
  expect(screen.getByRole('link', { name: 'Başvuruyu görüntüle' }).getAttribute('href')).toBe(`/applications/${application.id}`)
})

test('reconciles an uncertain mutation through a fresh authorized filtered read and never retries POST', async () => {
  let committed = false
  const { posts, fetch } = await mount(`/opportunities/${opportunityId}`, (url, init) => {
    if (init?.method === 'POST') { committed = true; return Promise.reject(new TypeError('synthetic network failure')) }
    if (url.pathname === '/api/v1/applications' && committed) return reply(page([application]))
  })
  fireEvent.click(await confirm())
  await screen.findByText(/sonucu doğrulanamadı/)
  fireEvent.click(screen.getByRole('button', { name: 'Başvuru kayıtlarını kontrol et' }))
  await screen.findByText(/gönderilmiş başvuru bulundu/)
  expect(posts()).toHaveLength(1)
  expect(fetch.mock.calls.some(([url]) => url.includes(`project_id=${projectId}`))).toBe(true)
})

test('drops a delayed mutation result after an account switch', async () => {
  let resolve!: (r: Response) => void
  const pending = new Promise<Response>((done) => { resolve = done })
  const { session, posts } = await mount(`/opportunities/${opportunityId}`, (_url, init) => init?.method === 'POST' ? pending : undefined)
  fireEvent.click(await confirm())
  await waitFor(() => expect(posts()).toHaveLength(1))
  await act(async () => { session.logout(); await session.login(credentials); resolve(reply({ application_id: application.id }, 201)) })
  await screen.findByRole('heading', { name: opportunity.title })
  expect(screen.queryByText(/Başvurunuz gönderildi/)).toBeNull()
  expect(((await screen.findByLabelText('Fırsata bağlı proje')) as HTMLSelectElement).value).toBe('')
})

test('renders a generic conflict and revalidates the current published scope', async () => {
  let conflict = false
  const { posts } = await mount(`/opportunities/${opportunityId}`, (url, init) => {
    if (init?.method === 'POST') { conflict = true; return reply({ code: 'conflict', message: 'Private detail' }, 409) }
    if (conflict && url.pathname.endsWith(opportunityId)) return reply({ code: 'not_found', message: 'hidden' }, 404)
  })
  fireEvent.click(await confirm())
  await screen.findByText('Fırsat bu kapsamda kullanılamıyor.')
  expect(screen.getByText(/mevcut durum nedeniyle/)).toBeTruthy()
  expect(screen.queryByText('Private detail')).toBeNull()
  expect(posts()).toHaveLength(1)
})

test('application filtering uses server status and historical detail stays readable after opportunity loss', async () => {
  const { fetch } = await mount('/applications', (url) => {
    if (url.pathname === '/api/v1/applications') return reply(page([application]))
    if (url.pathname.endsWith(opportunityId)) return reply({}, 404)
  })
  const link = await screen.findByRole('link', { name: `Başvuru #${application.id}` })
  expect(screen.getByText('Bu sayfada 1 başvuru')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Başvuru durumu'), { target: { value: 'submitted' } })
  fireEvent.click(screen.getByRole('button', { name: 'Filtrele' }))
  await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('status=submitted'))).toBe(true))
  fireEvent.click(await screen.findByRole('link', { name: link.textContent!.trim() }))
  await screen.findByRole('heading', { name: `Başvuru #${application.id}` })
  expect(screen.getByText(`Fırsat #${opportunityId}`)).toBeTruthy()
})

test('does not turn 403 and 404 application details into transport disclosures', async () => {
  let status = 403
  await mount(`/applications/${application.id}`, (url) => url.pathname.endsWith(application.id) ? reply({}, status) : undefined)
  await screen.findByText('Bu kaynağa erişim yetkiniz bulunmuyor.')
  status = 404
  fireEvent.click(screen.getByRole('button', { name: 'Başvuruyu yenile' }))
  await screen.findByText('Başvuru bu kapsamda kullanılamıyor.')
})

test('an authorized existing application prevents a new submission', async () => {
  const { posts } = await mount(`/opportunities/${opportunityId}`, (url) =>
    url.pathname === '/api/v1/applications' ? reply(page([application])) : undefined)
  await choose()
  await screen.findByText(/mevcut başvuru var/)
  expect(screen.queryByRole('button', { name: 'Başvuruya hazırlan' })).toBeNull()
  expect(posts()).toHaveLength(0)
})
