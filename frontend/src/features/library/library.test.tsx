import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { useSyncExternalStore } from 'react'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import type { ApiSchemas } from '../../api/generated'
import { createQueryClient } from '../../app/queryClient'
import { Session } from '../../auth/session'
import { safeReturnPath } from '../../routes/returnPath'
import LibraryCenter from './LibraryCenter'

const projectId = '9007199254740997'
const otherProjectId = '9223372036854775806'
const resourceId = '9223372036854775805'
const editVersion = '9007199254740999'
const date = '2026-12-01T10:30:00Z'
const project: ApiSchemas['Project'] = {
  id: projectId, title: 'Sentetik araştırma projesi', summary: 'Proje bağlamı', opportunity_id: null,
  status: 'active', starts_at: date, target_end_at: null, created_at: date,
}
const otherProject = { ...project, id: otherProjectId, title: 'İkinci proje' }
const detail = (item: ApiSchemas['Project']): ApiSchemas['ProjectDetail'] => ({
  ...item, progress_pct: null, remaining_amount: null, published_avg_score: null,
})
const source: ApiSchemas['VersionedResource'] = {
  id: resourceId, title: 'Sentetik kaynak', doi: '10.1234/Original', url: null,
  notes: 'İlk projeye özel not', edit_version: editVersion,
}
const credentials = { email: 'fixture@example.invalid', password: 'synthetic fixture' }
const reply = (value: unknown, status = 200) => Response.json(value, { status })
const page = <T,>(items: T[], next: number | null = null) => ({ items, has_more: next !== null, next_offset: next })
const collection = (items: ApiSchemas['VersionedResource'][], next: number | null = null, canWrite = false) =>
  ({ ...page(items, next), can_write: canWrite }) satisfies ApiSchemas['LibraryPage']
type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response> | undefined

async function mount(handler?: Handler, path = '/library/' + projectId) {
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false }, mutations: { retry: false } })
  const session = new Session(client)
  let actor = 0
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/auth/login')) return reply({ access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 })
    if (url.pathname.endsWith('/auth/me')) return reply({ id: ++actor, roles: ['student'], display_name: 'Kurgu hesap', is_active: true })
    const override = handler?.(url, init)
    if (override) return override
    if (url.pathname === '/api/v1/projects') return reply(page([project]))
    if (url.pathname.endsWith('/projects/' + projectId)) return reply(detail(project))
    if (url.pathname.endsWith('/projects/' + otherProjectId)) return reply(detail(otherProject))
    if (url.pathname.endsWith('/library-resources')) return reply(collection([source]))
    throw new Error('Unexpected library request')
  })
  vi.stubGlobal('fetch', fetch)
  await session.login(credentials)
  function View() {
    const navigate = useNavigate()
    const state = useSyncExternalStore(session.subscribe, session.snapshot)
    if (state.phase !== 'authenticated') return <p>Oturum kapalı</p>
    const props = { session, identity: state.identity, generation: state.generation }
    return <>
      <button onClick={() => navigate(-1)}>Tarayıcıda geri</button>
      <button onClick={() => navigate('/library/' + otherProjectId)}>İkinci projeye git</button>
      <Routes>
        <Route path="/library" element={<LibraryCenter key={state.generation} {...props} />} />
        <Route path="/library/:projectId" element={<LibraryCenter key={state.generation} {...props} />} />
      </Routes>
    </>
  }
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><View /></MemoryRouter></QueryClientProvider>)
  return { fetch, session, client }
}

function click(name: string) { fireEvent.click(screen.getByRole('button', { name })) }

test('discovers authorized projects, uses the server offset and supports browser back', async () => {
  const { fetch } = await mount((url) => {
    if (url.pathname === '/api/v1/projects') return reply(url.searchParams.get('offset') === '0'
      ? page([project], 7) : page([otherProject]))
    if (url.pathname.endsWith(otherProjectId + '/library-resources')) return reply(collection([]))
  }, '/library')
  expect(await screen.findByRole('link', { name: project.title })).toBeTruthy()
  expect(fetch.mock.calls.every(([url]) => !url.includes('/library-resources'))).toBe(true)
  click('Sonraki')
  const link = await screen.findByRole('link', { name: otherProject.title })
  expect(link.getAttribute('href')).toBe('/library/' + otherProjectId)
  expect(fetch.mock.calls.some(([url]) => url.includes('/projects?limit=12&offset=7'))).toBe(true)
  fireEvent.click(link)
  await screen.findByRole('heading', { name: otherProject.title })
  click('Tarayıcıda geri')
  expect(await screen.findByRole('heading', { name: 'Araştırma Kütüphanesi' })).toBeTruthy()
  expect(screen.getByRole('searchbox', { name: 'Proje başlığı' })).toBeTruthy()
})

test('reads a canonical deep route and keeps invalid authentication returns out', async () => {
  const { fetch } = await mount()
  await screen.findByRole('heading', { name: source.title })
  expect(screen.getByRole('heading', { name: project.title })).toBeTruthy()
  expect(fetch.mock.calls.some(([url]) => url.startsWith('/api/v1/projects?'))).toBe(false)
  expect(safeReturnPath('/library/' + projectId, ['student'])).toBe('/library/' + projectId)
  for (const path of ['/library/01', '/library/%31', '/library/9223372036854775808', '/library/1?q=private']) {
    expect(safeReturnPath(path, ['student'])).toBe('/dashboard')
  }
})

test('uses server title and DOI search, pages by next_offset and summarizes the current page', async () => {
  const second = { ...source, id: '47', title: 'Yalnız URL', doi: null, url: 'https://example.invalid/document', notes: null }
  const { fetch } = await mount((url) => {
    if (!url.pathname.endsWith('/library-resources')) return
    if (url.searchParams.get('q')) return reply(collection([source]))
    return reply(url.searchParams.get('offset') === '0' ? collection([source, second], 9) : collection([second]))
  })
  await screen.findByRole('heading', { name: 'Bu sayfanın özeti' })
  const count = (label: string) => screen.getByText(label).nextElementSibling?.textContent
  expect(count('Gösterilen kaynaklar')).toBe('2')
  expect(count('DOI içeren kaynaklar')).toBe('1')
  expect(count('Yalnızca bağlantı içeren kaynaklar')).toBe('1')
  click('Sonraki')
  await waitFor(() => expect(count('Gösterilen kaynaklar')).toBe('1'))
  expect(count('DOI içeren kaynaklar')).toBe('0')
  expect(fetch.mock.calls.some(([url]) => url.includes('/library-resources?limit=12&offset=9'))).toBe(true)
  for (const search of ['Başlık', '10.1234/Original']) {
    fireEvent.change(screen.getByRole('searchbox', { name: 'Başlık veya DOI ara' }), { target: { value: search } })
    click('Ara')
    await waitFor(() => expect(fetch.mock.calls.some(([url]) => new URL(url, 'http://localhost').searchParams.get('q') === search)).toBe(true))
  }
  await screen.findByRole('heading', { name: source.title })
  const expand = screen.getByText('Ayrıntılar')
  fireEvent.click(expand)
  expect(expand.closest('details')?.open).toBe(true)
  expect(screen.getByText(editVersion)).toBeTruthy()
})

test('does not request resources or expose project data for a hidden project', async () => {
  const { fetch } = await mount((url) => url.pathname.endsWith('/projects/' + projectId)
    ? reply({ code: 'not_found', message: 'Resource not found.' }, 404) : undefined)
  await screen.findByText('Bu proje görüntülenemiyor.')
  expect(screen.queryByText(project.title)).toBeNull()
  expect(fetch.mock.calls.some(([url]) => url.includes('/library-resources'))).toBe(false)
})

test('does not show previous-project or previous-session notes while an authorized lookup is pending', async () => {
  let resolveOther!: (response: Response) => void
  const delayed = new Promise<Response>((resolve) => { resolveOther = resolve })
  const { session, client } = await mount((url) => url.pathname.endsWith(otherProjectId + '/library-resources')
    ? delayed : undefined)
  await screen.findByRole('heading', { name: source.title })
  click('İkinci projeye git')
  await screen.findByRole('heading', { name: otherProject.title })
  expect(screen.queryByText(source.notes!)).toBeNull()
  await act(async () => { session.logout() })
  expect(client.getQueryCache().findAll({ queryKey: ['private'] })).toEqual([])
  await act(async () => { resolveOther(reply(collection([{ ...source, notes: 'Geç yanıt' }]))) })
  await screen.findByText('Oturum kapalı')
  expect(screen.queryByText('Geç yanıt')).toBeNull()
})
