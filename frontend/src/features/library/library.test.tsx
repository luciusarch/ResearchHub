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
  const writes = () => fetch.mock.calls.filter(([path, init]) =>
    path.startsWith('/api/v1/projects/') && (init?.method === 'POST' || init?.method === 'PATCH'))
  return { fetch, session, client, writes }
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

const validLink = 'https://example.invalid/document'
const nextVersion = '9007199254741000'
const afterReview = '9007199254741001'
const publicError = (status: number) => reply({ code: status === 409 ? 'conflict' : 'database_unavailable', message: 'Fixture' }, status)
const requestBody = (init?: RequestInit) => JSON.parse(String(init?.body))

async function openEditor(name = 'Kaynak ekle') {
  const trigger = await screen.findByRole<HTMLButtonElement>('button', { name })
  await waitFor(() => expect(trigger.disabled).toBe(false))
  fireEvent.click(trigger)
}

function field(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label, { exact: true }), { target: { value } })
}

function prepareDialogs() {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', '') }
    HTMLDialogElement.prototype.close = function () { this.removeAttribute('open') }
  }
}

test('shows writing controls only for a valid server capability response', async () => {
  let invalid = false
  const { writes } = await mount((url) => url.pathname.endsWith('/library-resources')
    ? reply(invalid ? collection([{ ...source, edit_version: '0001' }], null, true) : collection([source])) : undefined)
  await screen.findByRole('heading', { name: source.title })
  expect(screen.queryByRole('button', { name: 'Kaynak ekle' })).toBeNull()
  expect(screen.queryByRole('button', { name: /kaynağını düzenle/ })).toBeNull()
  invalid = true
  click('Yenile')
  await screen.findByText('Veriler alınamadı.')
  expect(screen.queryByRole('button', { name: 'Kaynak ekle' })).toBeNull()
  expect(writes()).toHaveLength(0)
})

test.each([
  { kind: 'DOI only', doi: ' 10.1234/CaseSensitive ', url: null },
  { kind: 'URL only', doi: null, url: validLink },
  { kind: 'both', doi: '10.1234/Mixed', url: validLink },
])('creates with $kind using exact payload and reads the confirmed resource back', async ({ doi, url }) => {
  prepareDialogs()
  const payload = { title: 'Yeni kaynak', doi, url, notes: 'Kurgu not' }
  let posted = false
  const { fetch } = await mount((target, init) => {
    if (init?.method === 'POST') {
      expect(target.pathname).toBe('/api/v1/projects/' + projectId + '/resources')
      expect(requestBody(init)).toEqual(payload)
      posted = true
      return reply({ resource_id: resourceId, edit_version: editVersion }, 201)
    }
    if (target.pathname.endsWith('/library-resources')) {
      return reply(collection(posted ? [{ ...source, ...payload }] : [], null, true))
    }
  })
  await openEditor()
  field('Başlık', payload.title)
  if (doi) field('DOI', doi)
  if (url) field('Kaynak bağlantısı', url)
  field('Notlar', payload.notes)
  click('Kaydet')
  await screen.findByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')
  expect(screen.getByRole('heading', { name: payload.title })).toBeTruthy()
  const operations = fetch.mock.calls.filter(([path]) => /\/(resources|library-resources)(?:\?|$)/.test(path))
  const writes = operations.filter(([, init]) => init?.method === 'POST')
  expect(writes).toHaveLength(1)
  expect(operations.at(-1)?.[0]).toContain('/library-resources?')
})

test('rejects whitespace titles, missing locators and unsafe or oversized create input without calls', async () => {
  prepareDialogs()
  const { writes } = await mount((url) => url.pathname.endsWith('/library-resources')
    ? reply(collection([], null, true)) : undefined)
  await openEditor()
  field('Başlık', '   ')
  click('Kaydet')
  expect(await screen.findByText('Başlık girin. En fazla 300 karakter kullanın.')).toBeTruthy()
  expect(screen.getByText('Bir DOI veya kaynak bağlantısı girin.')).toBeTruthy()
  field('Başlık', 'Bağlantı denemesi')
  for (const url of ['javascript:alert(1)', 'https://user:secret@example.invalid', 'https://example.invalid\\@other.invalid',
    'https://example.invalid/%0A', 'https://bad%40example.invalid', 'https://example.invalid/' + 'q'.repeat(2048)]) {
    field('Kaynak bağlantısı', url)
    click('Kaydet')
    expect(screen.getByText(/Kimlik bilgisi içermeyen geçerli bir HTTP/)).toBeTruthy()
  }
  field('Kaynak bağlantısı', validLink)
  field('DOI', 'x'.repeat(513))
  field('Notlar', 'x'.repeat(4001))
  click('Kaydet')
  expect(screen.getByText(/DOI boşluk veya kontrol karakterlerinden/)).toBeTruthy()
  expect(screen.getByText('Notlar en fazla 4000 karakter olabilir.')).toBeTruthy()
  expect(writes()).toHaveLength(0)
})

test('uses the captured bigint edit version and never sends the immutable DOI', async () => {
  prepareDialogs()
  let current = { ...source, doi: null, url: validLink }
  const { fetch } = await mount((url, init) => {
    if (init?.method === 'PATCH') {
      expect(url.pathname).toBe('/api/v1/projects/' + projectId + '/resources/' + resourceId)
      expect(requestBody(init)).toEqual({ expected_version: editVersion, title: 'Düzeltilen başlık', url: validLink, notes: null })
      current = { ...current, title: 'Düzeltilen başlık', notes: null, edit_version: nextVersion }
      return reply({ edit_version: nextVersion })
    }
    if (url.pathname.endsWith('/library-resources')) return reply(collection([current], null, true))
  })
  await openEditor(source.title + ' kaynağını düzenle')
  const doi = screen.getByLabelText<HTMLInputElement>('DOI', { exact: true })
  expect(doi.readOnly).toBe(true)
  expect(doi.value).toBe('')
  expect(screen.getByText('Kaynak oluşturulduktan sonra DOI değiştirilemez.')).toBeTruthy()
  field('Başlık', 'Düzeltilen başlık')
  field('Notlar', '')
  click('Kaydet')
  await screen.findByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')
  expect(fetch.mock.calls.filter(([, init]) => init?.method === 'PATCH')).toHaveLength(1)
})

test('preserves a stale edit draft and needs explicit review to change the captured version', async () => {
  prepareDialogs()
  let current = source
  const versions: string[] = []
  await mount((url, init) => {
    if (init?.method === 'PATCH') {
      const body = requestBody(init)
      versions.push(body.expected_version)
      if (versions.length === 1) {
        current = { ...source, title: 'Sunucudaki başlık', notes: 'Sunucudaki yeni not', edit_version: nextVersion }
        return publicError(409)
      }
      expect(body).toEqual({ expected_version: nextVersion, title: 'Benim taslağım', url: validLink, notes: 'Taslak notu' })
      current = { ...current, title: body.title, url: body.url, notes: body.notes, edit_version: afterReview }
      return reply({ edit_version: afterReview })
    }
    if (url.pathname.endsWith('/library-resources')) return reply(collection([current], null, true))
  })
  await openEditor(source.title + ' kaynağını düzenle')
  expect(screen.getByLabelText<HTMLInputElement>('DOI', { exact: true }).value).toBe(source.doi)
  field('Başlık', 'Benim taslağım')
  field('Kaynak bağlantısı', validLink)
  field('Notlar', 'Taslak notu')
  click('Kaydet')
  const approve = await screen.findByRole<HTMLButtonElement>('button', { name: 'Güncel sürümü inceledim' })
  await waitFor(() => expect(approve.disabled).toBe(false))
  expect(screen.getByLabelText<HTMLInputElement>('Başlık', { exact: true }).value).toBe('Benim taslağım')
  expect(screen.getByLabelText<HTMLTextAreaElement>('Notlar', { exact: true }).value).toBe('Taslak notu')
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Kaydet' }).disabled).toBe(true)
  expect(versions).toEqual([editVersion])
  fireEvent.click(approve)
  expect(screen.getByLabelText<HTMLInputElement>('Başlık', { exact: true }).value).toBe('Benim taslağım')
  click('Kaydet')
  await screen.findByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')
  expect(versions).toEqual([editVersion, nextVersion])
})

test('explains a possible duplicate DOI and keeps the create fields', async () => {
  prepareDialogs()
  const { writes } = await mount((url, init) => {
    if (init?.method === 'POST') return publicError(409)
    if (url.pathname.endsWith('/library-resources')) return reply(collection([], null, true))
  })
  await openEditor()
  field('Başlık', 'Taslak')
  field('DOI', source.doi!)
  click('Kaydet')
  await screen.findByText(/aynı DOI kullanılmış olabilir/)
  expect(screen.getByLabelText<HTMLInputElement>('DOI', { exact: true }).value).toBe(source.doi)
  expect(writes()).toHaveLength(1)
})

test('a fresh permission check blocks writes after permission loss in an open editor', async () => {
  prepareDialogs()
  let mayWrite = true
  const { fetch } = await mount((url) => url.pathname.endsWith('/library-resources')
    ? reply(collection([source], null, mayWrite)) : undefined)
  await openEditor(source.title + ' kaynağını düzenle')
  field('Başlık', 'Benim taslağım')
  mayWrite = false
  click('Kaydet')
  await screen.findByText('Bu projede kaynak düzenleme yetkiniz yok.')
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Kaydet' }).disabled).toBe(true)
  expect(screen.getByLabelText<HTMLInputElement>('Başlık', { exact: true }).value).toBe('Benim taslağım')
  expect(fetch.mock.calls.some(([, init]) => init?.method === 'PATCH')).toBe(false)
  click('Vazgeç')
  expect(screen.getByRole('heading', { name: source.title })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Kaynak ekle' })).toBeNull()
})

test('invalidating a cached permission disables an open form until it refreshes', async () => {
  prepareDialogs()
  const { client } = await mount((url) => url.pathname.endsWith('/library-resources')
    ? reply(collection([source], null, true)) : undefined)
  await openEditor()
  await act(async () => {
    await client.invalidateQueries({ queryKey: ['private'], refetchType: 'none' })
  })
  await waitFor(() => expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Kaydet' }).disabled).toBe(true))
  click('Sunucu kayıtlarını kontrol et')
  await waitFor(() => expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Kaydet' }).disabled).toBe(false))
})

test('keeps a successful acknowledgement when refresh fails, and retries only the read', async () => {
  prepareDialogs()
  let posted = false
  let unavailable = true
  const { writes } = await mount((url, init) => {
    if (init?.method === 'POST') {
      posted = true
      return reply({ resource_id: resourceId, edit_version: editVersion }, 201)
    }
    if (url.pathname.endsWith('/library-resources')) return posted && unavailable
      ? publicError(503) : reply(collection(posted ? [source] : [], null, true))
  })
  await openEditor()
  field('Başlık', source.title)
  field('DOI', source.doi!)
  click('Kaydet')
  await screen.findByText('Sunucu listesi yenilenemedi. Yazım sunucu tarafından onaylandı.')
  unavailable = false
  click('Listeyi yeniden kontrol et')
  await screen.findByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')
  expect(writes()).toHaveLength(1)
})

test('reports a resource outside the filter and provides a way to clear the search', async () => {
  prepareDialogs()
  let posted = false
  await mount((url, init) => {
    if (init?.method === 'POST') {
      posted = true
      return reply({ resource_id: resourceId, edit_version: editVersion }, 201)
    }
    if (url.pathname.endsWith('/library-resources')) return reply(collection(
      posted && !url.searchParams.has('q') ? [source] : [], null, true))
  })
  await screen.findByRole('searchbox', { name: 'Başlık veya DOI ara' })
  fireEvent.change(screen.getByRole('searchbox', { name: 'Başlık veya DOI ara' }), { target: { value: 'Başka kayıt' } })
  click('Ara')
  await openEditor()
  field('Başlık', source.title)
  field('DOI', source.doi!)
  click('Kaydet')
  await screen.findByText(/Kaynak bu filtre ve sayfada görünmüyor/)
  click('Aramayı ve sayfayı sıfırla')
  await screen.findByRole('heading', { name: source.title })
  await screen.findByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')
  expect(screen.getByRole<HTMLInputElement>('searchbox').value).toBe('')
})

test('never retries an ambiguous write or infers its result from a similar resource', async () => {
  prepareDialogs()
  let posted = false
  const { writes } = await mount((url, init) => {
    if (init?.method === 'POST') {
      posted = true
      return Promise.reject(new TypeError('connection reset'))
    }
    if (url.pathname.endsWith('/library-resources')) return reply(collection(posted ? [source] : [], null, true))
  })
  await openEditor()
  field('Başlık', source.title)
  field('DOI', source.doi!)
  click('Kaydet')
  await screen.findByText(/İşlemin sonucu doğrulanamadı/)
  click('Sunucu kayıtlarını kontrol et')
  await screen.findByRole('heading', { name: source.title })
  expect(screen.queryByText('Kaynak kaydedildi.')).toBeNull()
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Kaydet' }).disabled).toBe(true)
  expect(writes()).toHaveLength(1)
})

test('renders resource content as text and opens only approved external targets', async () => {
  const malicious = { ...source, id: '42', title: '<img src=https://remote.invalid>', doi: 'javascript:alert(1)',
    url: 'https://user:secret@unsafe.invalid', notes: '<b>Gizli not</b>' }
  const legitimate = { ...source, doi: ' 10.1234/Original?x#fragment ', url: validLink }
  const { fetch } = await mount((url) => url.pathname.endsWith('/library-resources')
    ? reply(collection([legitimate, malicious])) : undefined)
  await screen.findByRole('heading', { name: malicious.title })
  expect(screen.getAllByText(malicious.notes)).not.toHaveLength(0)
  expect(document.querySelector('img[src="https://remote.invalid"]')).toBeNull()
  expect(screen.queryByRole('link', { name: malicious.doi })).toBeNull()
  expect(screen.queryByRole('link', { name: malicious.url })).toBeNull()
  const doi = screen.getByRole('link', { name: '10.1234/Original?x#fragment' })
  expect(doi.getAttribute('href')).toBe('https://doi.org/10.1234/Original%3Fx%23fragment')
  const url = screen.getByRole('link', { name: validLink })
  expect(url.getAttribute('href')).toBe(validLink)
  expect(url.getAttribute('target')).toBe('_blank')
  expect(url.getAttribute('rel')).toBe('noopener noreferrer')
  expect(fetch.mock.calls.every(([path]) => path.startsWith('/api/'))).toBe(true)
})

test('prevents duplicate submission while the server write is pending', async () => {
  prepareDialogs()
  let finish!: (value: Response) => void
  const response = new Promise<Response>((resolve) => { finish = resolve })
  let saved = false
  const { writes } = await mount((url, init) => {
    if (init?.method === 'POST') return response
    if (url.pathname.endsWith('/library-resources')) return reply(collection(saved ? [source] : [], null, true))
  })
  await openEditor()
  field('Başlık', source.title)
  field('DOI', source.doi!)
  click('Kaydet')
  await waitFor(() => expect(writes()).toHaveLength(1))
  const submit = screen.getByRole<HTMLButtonElement>('button', { name: 'Kaydet' })
  expect(submit.disabled).toBe(true)
  fireEvent.submit(submit.closest('form')!)
  expect(writes()).toHaveLength(1)
  saved = true
  await act(async () => { finish(reply({ resource_id: resourceId, edit_version: editVersion }, 201)) })
  await screen.findByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')
})

test('closes an editor when the resource collection becomes hidden', async () => {
  prepareDialogs()
  let hidden = false
  const { writes } = await mount((url) => url.pathname.endsWith('/library-resources')
    ? hidden ? publicError(404) : reply(collection([source], null, true)) : undefined)
  await openEditor(source.title + ' kaynağını düzenle')
  hidden = true
  click('Kaydet')
  await screen.findByText('Bu projenin kaynakları görüntülenemiyor.')
  expect(screen.queryByRole('dialog', { name: 'Kaynağı düzenle' })).toBeNull()
  expect(screen.queryByText(source.notes!)).toBeNull()
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Yenile' }).disabled).toBe(false)
  expect(writes()).toHaveLength(0)
})
