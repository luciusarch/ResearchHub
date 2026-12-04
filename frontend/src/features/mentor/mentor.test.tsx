import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { useSyncExternalStore } from 'react'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import type { ApiSchemas } from '../../api/generated'
import { createQueryClient } from '../../app/queryClient'
import { Session } from '../../auth/session'
import type { Role } from '../../i18n/tr'
import { safeReturnPath } from '../../routes/returnPath'
import MentorCenter from './MentorCenter'
import { mentorTimestamp } from './commands'

const projectId = '9007199254740997'
const otherProjectId = '9223372036854775806'
const sessionId = '9223372036854775805'
const version = '9007199254740999'
const time = '2090-12-01T10:30:00Z'
const project: ApiSchemas['Project'] = {
  id: projectId, title: 'Yetkili proje', summary: 'Proje bağlamı', opportunity_id: null,
  status: 'planning', starts_at: time, target_end_at: null, created_at: time,
}
const other = { ...project, id: otherProjectId, title: 'İkinci proje' }
const assigned: ApiSchemas['AssignedMentorProject'] = { project_id: projectId, title: 'Atandığım proje', status: 'planning' }
const sessionRow: ApiSchemas['ManagedMentorSession'] = {
  id: sessionId, project_id: projectId, advisor_id: '2', status: 'scheduled',
  scheduled_at: time, feedback: null, session_version: version,
}
const reply = (value: unknown, status = 200) => Response.json(value, { status })
const page = <T,>(items: T[], next: number | null = null) => ({ items, has_more: next !== null, next_offset: next })
const credentials = { email: 'fixture@example.invalid', password: 'fixture' }
type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response> | undefined

async function mount(handler?: Handler, { roles = ['advisor'], path = '/mentors' }: { roles?: Role[]; path?: string } = {}) {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', '') }
    HTMLDialogElement.prototype.close = function () { this.removeAttribute('open') }
  }
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { ...client.getDefaultOptions().queries, retry: false }, mutations: { retry: false } })
  const session = new Session(client)
  let actor = 1
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/auth/login')) return reply({ access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 })
    if (url.pathname.endsWith('/auth/me')) return reply({ id: ++actor, roles, display_name: 'Kurgu hesap', is_active: true })
    const override = handler?.(url, init)
    if (override) return override
    if (url.pathname.endsWith('/assigned-projects')) return reply(page(roles.includes('advisor') ? [assigned] : []))
    if (url.pathname.endsWith('/managed-sessions')) return reply(page([sessionRow]))
    if (url.pathname.endsWith('/mentor/workload')) return reply(page([
      { advisor_id: '2', active_project_count: 7, upcoming_session_count: 43 },
    ]))
    if (url.pathname === '/api/v1/projects') return reply(page([project]))
    if (url.pathname === '/api/v1/projects/' + projectId || url.pathname === '/api/v1/projects/' + otherProjectId) {
      return reply({ ...(url.pathname.endsWith(projectId) ? project : other),
        progress_pct: null, remaining_amount: null, published_avg_score: null })
    }
    if (url.pathname.endsWith('/mentor-feedback')) return reply(page([]))
    throw new Error('Unexpected request')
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
      <button onClick={() => navigate('/mentors/' + otherProjectId)}>İkinci projeye git</button>
      <Routes>
        <Route path="/mentors" element={<MentorCenter key={state.generation} {...props} />} />
        <Route path="/mentors/:projectId" element={<MentorCenter key={state.generation} {...props} />} />
      </Routes>
    </>
  }
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><View /></MemoryRouter></QueryClientProvider>)
  const writes = () => fetch.mock.calls.filter(([path, init]) =>
    path.includes('/mentor-sessions') && (init?.method === 'POST' || init?.method === 'PATCH'))
  return { fetch, session, client, writes }
}

const section = (name: string) => within(screen.getByRole('heading', { name }).closest('section')!)

test('advisor discovery and own session pagination use only server offsets and supported windows', async () => {
  const { fetch } = await mount((url) => {
    if (url.pathname.endsWith('/assigned-projects')) return reply(url.searchParams.get('offset') === '0'
      ? page([assigned], 9) : page([{ ...assigned, project_id: otherProjectId, title: 'Sonraki atama' }]))
    if (url.pathname.endsWith('/managed-sessions')) {
      if (url.searchParams.get('window') === 'all') {
        return reply(page([{ ...sessionRow, id: '47', status: 'completed', feedback: 'Kendi tamamlanmış görüşmem' }]))
      }
      return reply(url.searchParams.get('offset') === '0' ? page([sessionRow], 7) : page([{ ...sessionRow, id: '46' }]))
    }
  })
  await screen.findByRole('link', { name: assigned.title })
  const selection = screen.getByLabelText<HTMLSelectElement>('Atandığım projeyi seç')
  fireEvent.change(selection, { target: { value: projectId } })
  expect(selection.value).toBe(projectId)
  fireEvent.click(section('Atandığım projeler').getByRole('button', { name: 'Sonraki' }))
  expect((await screen.findByRole('link', { name: 'Sonraki atama' })).getAttribute('href')).toBe('/mentors/' + otherProjectId)
  expect(screen.getByLabelText<HTMLSelectElement>('Atandığım projeyi seç').value).toBe('')
  await screen.findByRole('heading', { name: 'Görüşme #' + sessionId })
  fireEvent.click(section('Görüşmelerim').getByRole('button', { name: 'Sonraki' }))
  await screen.findByRole('heading', { name: 'Görüşme #46' })
  fireEvent.change(screen.getByLabelText('Görüşme aralığı'), { target: { value: 'all' } })
  await screen.findByText('Kendi tamamlanmış görüşmem')
  const calls = fetch.mock.calls.map(([path]) => new URL(path, 'http://localhost'))
  expect(calls.some((url) => url.pathname.endsWith('/assigned-projects') && url.searchParams.get('offset') === '9')).toBe(true)
  expect(calls.some((url) => url.pathname.endsWith('/managed-sessions') && url.searchParams.get('offset') === '7')).toBe(true)
  for (const url of calls.filter((url) => url.pathname.endsWith('/managed-sessions'))) {
    expect(Array.from(url.searchParams.keys()).sort()).toEqual(['limit', 'offset', 'window'])
    if (url.searchParams.get('window') === 'all') expect(url.searchParams.get('offset')).toBe('0')
  }
})

test('uses advisor-owned canonical workload and preserves coordinator rows without giving private session access', async () => {
  const { fetch } = await mount((url) => url.pathname.endsWith('/mentor/workload')
    ? reply(url.searchParams.get('offset') === '0' ? page([
      { advisor_id: '2', active_project_count: 7, upcoming_session_count: 43 },
      { advisor_id: otherProjectId, active_project_count: 3, upcoming_session_count: 21 },
    ], 6) : page([])) : undefined, { roles: ['coordinator'] })
  await screen.findByText('43')
  expect(screen.getByRole('heading', { name: 'Danışman #' + otherProjectId })).toBeTruthy()
  expect(screen.getByText('21')).toBeTruthy()
  fireEvent.click(section('Danışman iş yükü').getByRole('button', { name: 'Sonraki' }))
  await screen.findByText('Bu sayfada görüntülenebilen iş yükü bulunmuyor.')
  expect(fetch.mock.calls.some(([path]) => path.includes('/mentor/workload?limit=12&offset=6'))).toBe(true)
  expect(fetch.mock.calls.some(([path]) => /managed-sessions|assigned-projects/.test(path))).toBe(false)
})

test('advisor sees the matching workload row and a separate no-assignment state', async () => {
  await mount((url) => {
    if (url.pathname.endsWith('/assigned-projects') || url.pathname.endsWith('/managed-sessions')) return reply(page([]))
    if (url.pathname.endsWith('/mentor/workload')) return reply(page([
      { advisor_id: '2', active_project_count: 7, upcoming_session_count: 43 },
      { advisor_id: otherProjectId, active_project_count: 3, upcoming_session_count: 21 },
    ]))
  })
  await screen.findByText('Bu sayfada güncel danışman atamanız bulunmuyor.')
  expect(screen.getByRole('heading', { name: 'Kendi iş yüküm' })).toBeTruthy()
  expect(screen.getByText('43')).toBeTruthy()
  expect(screen.queryByText('21')).toBeNull()
})

test('project participants discover authorized projects and see only the completed projection as text', async () => {
  const privateText = '<img src="https://remote.invalid/fixture">'
  const { fetch } = await mount((url) => {
    if (url.pathname === '/api/v1/projects') return reply(url.searchParams.get('offset') === '0' ? page([project], 8) : page([other]))
    if (url.pathname.endsWith('/mentor-feedback')) return reply(url.searchParams.get('offset') === '0'
      ? page([{ session_id: sessionId, scheduled_at: time, feedback: privateText }], 5) : page([]))
  }, { roles: ['student'] })
  await screen.findByRole('link', { name: project.title })
  fireEvent.click(section('Tamamlanmış proje geri bildirimleri').getByRole('button', { name: 'Sonraki' }))
  fireEvent.click(await screen.findByRole('link', { name: other.title }))
  await screen.findByText(privateText)
  expect(document.querySelector('img[src="https://remote.invalid/fixture"]')).toBeNull()
  expect(fetch.mock.calls.some(([path]) => /managed-sessions|assigned-projects|mentor\/workload/.test(path))).toBe(false)
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  await screen.findByText('Bu sayfada tamamlanmış görüşme bulunmuyor.')
  expect(fetch.mock.calls.some(([path]) => path.includes('/mentor-feedback?limit=12&offset=5'))).toBe(true)
})

test('feedback deep links protect hidden projects and reject noncanonical returns', async () => {
  const { fetch } = await mount((url) => url.pathname.endsWith('/mentor-feedback')
    ? reply({ code: 'not_found', message: 'Fixture' }, 404) : undefined, { roles: ['admin'], path: '/mentors/' + projectId })
  await screen.findByText('Bu projenin geri bildirimleri görüntülenemiyor.')
  expect(screen.queryByText(project.title)).toBeNull()
  expect(fetch.mock.calls.some(([path]) => /managed-sessions|assigned-projects|mentor\/workload/.test(path))).toBe(false)
  expect(safeReturnPath('/mentors/' + projectId)).toBe('/mentors/' + projectId)
  for (const path of ['/mentors/01', '/mentors/%31', '/mentors/9223372036854775808', '/mentors/1?private=note']) {
    expect(safeReturnPath(path)).toBe('/dashboard')
  }
})

test('does not expose previous-project feedback or late data after logout', async () => {
  let complete!: (response: Response) => void
  const delayed = new Promise<Response>((resolve) => { complete = resolve })
  const { session, client, fetch } = await mount((url) => {
    if (url.pathname.endsWith(projectId + '/mentor-feedback')) {
      return reply(page([{ session_id: sessionId, scheduled_at: time, feedback: 'İlk projeye ait özel geri bildirim' }]))
    }
    if (url.pathname.endsWith(otherProjectId + '/mentor-feedback')) return delayed
  }, { roles: ['student'], path: '/mentors/' + projectId })
  await screen.findByText('İlk projeye ait özel geri bildirim')
  fireEvent.click(screen.getByRole('button', { name: 'İkinci projeye git' }))
  await waitFor(() => expect(fetch.mock.calls.some(([path]) => path.includes(otherProjectId + '/mentor-feedback'))).toBe(true))
  expect(screen.queryByText('İlk projeye ait özel geri bildirim')).toBeNull()
  await act(async () => { session.logout() })
  expect(client.getQueryCache().findAll({ queryKey: ['private'] })).toEqual([])
  await act(async () => { complete(reply(page([{ session_id: sessionId, scheduled_at: time, feedback: 'Geç yanıt' }]))) })
  await screen.findByText('Oturum kapalı')
  expect(screen.queryByText('Geç yanıt')).toBeNull()
})

const changedVersion = '9007199254741000'
const newSessionId = '9223372036854775804'
const futureInput = '2090-12-02T13:30'
const futureTimestamp = '2090-12-02T10:30:00.000Z'

function isWrite(init?: RequestInit) {
  return init?.method === 'POST' || init?.method === 'PATCH'
}

function payload(request: [string, RequestInit?]) {
  return JSON.parse(String(request[1]?.body))
}

async function openSchedule() {
  const select = await screen.findByLabelText('Atandığım projeyi seç')
  fireEvent.change(select, { target: { value: projectId } })
  fireEvent.click(screen.getByRole('button', { name: 'Görüşme planla' }))
  return within(await screen.findByRole('dialog', { name: 'Görüşme planla' }))
}

async function openChange(name: string) {
  const button = await screen.findByRole('button', { name })
  await waitFor(() => expect((button as HTMLButtonElement).disabled).toBe(false))
  fireEvent.click(button)
  return within(await screen.findByRole('dialog', { name }))
}

async function submitMentor(dialog: ReturnType<typeof within>, label: string) {
  const submit = dialog.getByRole('button', { name: label }) as HTMLButtonElement
  await waitFor(() => expect(submit.disabled).toBe(false))
  fireEvent.click(submit)
}

function confirm(dialog: ReturnType<typeof within>) {
  fireEvent.click(dialog.getByRole('checkbox'))
}

test('converts Istanbul wall time and rejects invalid or ambiguous timestamps', () => {
  expect(mentorTimestamp('2026-12-04T18:21')).toBe('2026-12-04T15:21:00.000Z')
  expect(mentorTimestamp('2015-01-15T18:21:10')).toBe('2015-01-15T16:21:10.000Z')
  for (const value of ['2026-02-30T18:21', '2026-12-04T24:00', 'Infinity', '2026-12-04T18:21Z',
    '2015-03-29T03:30', '2015-11-08T03:30']) {
    expect(mentorTimestamp(value)).toBeUndefined()
  }
})

test('plan saves through the assigned planning project and rereads all three collections', async () => {
  let stored: ApiSchemas['ManagedMentorSession'] | undefined
  const scheduledAt = '2020-01-02T10:30:00.000Z'
  const { writes, fetch } = await mount((url, init) => {
    if (isWrite(init)) {
      stored = { ...sessionRow, id: newSessionId, scheduled_at: scheduledAt, session_version: changedVersion }
      return reply({ session_id: newSessionId, session_version: changedVersion }, 201)
    }
    if (url.pathname.endsWith('/managed-sessions')) {
      return reply(page(stored && url.searchParams.get('window') === 'all' ? [stored] : []))
    }
    if (url.pathname.endsWith('/mentor/workload') && stored) {
      return reply(page([{ advisor_id: '2', active_project_count: 8, upcoming_session_count: 42 }]))
    }
  })
  const dialog = await openSchedule()
  expect(dialog.getByText('Saat dilimi Europe/Istanbul')).toBeTruthy()
  await submitMentor(dialog, 'Görüşme planla')
  expect(await dialog.findByText(/geçerli ve tek anlamlı/)).toBeTruthy()
  expect(writes()).toHaveLength(0)
  fireEvent.change(dialog.getByLabelText('Tarih ve saat'), { target: { value: '2020-01-02T13:30' } })
  await submitMentor(dialog, 'Görüşme planla')
  await screen.findByText(/Kaydedilen sürüm sunucuda doğrulandı/)
  expect(writes()).toHaveLength(1)
  expect(writes()[0][0]).toBe('/api/v1/projects/' + projectId + '/mentor-sessions')
  expect(writes()[0][1]?.method).toBe('POST')
  expect(payload(writes()[0])).toEqual({ scheduled_at: scheduledAt })
  const calls = fetch.mock.calls
  const later = calls.slice(calls.findIndex((request) => isWrite(request[1])) + 1).map(([path]) => path)
  expect(later.some((path) => path.includes('/managed-sessions?'))).toBe(true)
  expect(later.some((path) => path.includes('/mentor/workload?'))).toBe(true)
  expect(later.some((path) => path === '/api/v1/projects/' + projectId + '/mentor-feedback?limit=12&offset=0')).toBe(true)
  expect(screen.getByText('42')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Tüm görüşmeleri göster' }))
  await screen.findByRole('heading', { name: 'Görüşme #' + newSessionId })
  expect(await screen.findByText(/kaydedilen sürüm sunucu listesinden doğrulandı/)).toBeTruthy()
})

test('reschedule sends the observed bigint version once even with duplicate submissions', async () => {
  let release!: () => void
  const pending = new Promise<void>((resolve) => { release = resolve })
  let stored = sessionRow
  const { writes } = await mount((url, init) => {
    if (isWrite(init)) return pending.then(() => {
      stored = { ...stored, session_version: changedVersion, scheduled_at: futureTimestamp }
      return reply({ session_version: changedVersion })
    })
    if (url.pathname.endsWith('/managed-sessions')) return reply(page([stored]))
  })
  const dialog = await openChange('Yeniden planla')
  const date = dialog.getByLabelText<HTMLInputElement>('Tarih ve saat')
  expect(date.value).toBe('2090-12-01T13:30')
  fireEvent.change(date, { target: { value: futureInput } })
  await submitMentor(dialog, 'Yeniden planla')
  const form = date.closest('form')!
  fireEvent.submit(form)
  fireEvent.submit(form)
  await waitFor(() => expect(writes()).toHaveLength(1))
  expect(writes()[0][0]).toBe('/api/v1/projects/' + projectId + '/mentor-sessions/' + sessionId + '/reschedule')
  expect(writes()[0][1]?.method).toBe('PATCH')
  expect(payload(writes()[0])).toEqual({ expected_version: version, scheduled_at: futureTimestamp })
  await act(async () => { release() })
  await screen.findByText(/kaydedilen sürüm sunucu listesinden doğrulandı/)
  expect(writes()).toHaveLength(1)
})

test.each([
  { status: 'completed', name: 'Tamamla', command: 'complete', feedback: null },
  { status: 'completed', name: 'Tamamla', command: 'complete', feedback: '🧪'.repeat(4000) },
  { status: 'cancelled', name: 'Görüşmeyi iptal et', command: 'cancel' },
] as const)('sends exact $command payload and reconciles terminal records from all sessions', async ({ status, name, command, feedback }) => {
  let committed = false
  const { writes } = await mount((url, init) => {
    if (isWrite(init)) { committed = true; return reply({ session_version: changedVersion }) }
    if (url.pathname.endsWith('/managed-sessions')) return reply(page(committed
      ? url.searchParams.get('window') === 'upcoming' ? [] : [{ ...sessionRow, feedback: feedback ?? null, status, session_version: changedVersion }]
      : [sessionRow]))
  })
  const dialog = await openChange(name)
  expect(dialog.getByRole<HTMLButtonElement>('button', { name }).disabled).toBe(true)
  if (command === 'complete') {
    expect(dialog.getByText(/yetkili proje katılımcıları/)).toBeTruthy()
    fireEvent.change(dialog.getByLabelText('Geri bildirim (isteğe bağlı)'), { target: { value: feedback ?? '' } })
  }
  confirm(dialog)
  await submitMentor(dialog, name)
  await screen.findByText(/Kaydedilen sürüm sunucuda doğrulandı/)
  expect(writes()).toHaveLength(1)
  expect(writes()[0][0]).toBe('/api/v1/projects/' + projectId + '/mentor-sessions/' + sessionId + '/' + command)
  expect(writes()[0][1]?.method).toBe('POST')
  expect(payload(writes()[0])).toEqual({ expected_version: version, ...(command === 'complete' ? { feedback } : {}) })
  fireEvent.click(screen.getByRole('button', { name: 'Tüm görüşmeleri göster' }))
  await screen.findByRole('heading', { name: 'Görüşme #' + sessionId })
  expect(screen.queryByRole('button', { name: 'Tamamla' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Yeniden planla' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Görüşmeyi iptal et' })).toBeNull()
})

test('rejects 4001 feedback code points without sending the command', async () => {
  const { writes } = await mount()
  const dialog = await openChange('Tamamla')
  fireEvent.change(dialog.getByLabelText('Geri bildirim (isteğe bağlı)'), { target: { value: '🧪'.repeat(4001) } })
  confirm(dialog)
  await submitMentor(dialog, 'Tamamla')
  expect(await dialog.findByText(/en çok 4000 karakter/)).toBeTruthy()
  expect(writes()).toHaveLength(0)
})

test('preserves feedback through a server conflict and waits for explicit review of the new version', async () => {
  let stored = sessionRow
  let attempts = 0
  const { writes } = await mount((url, init) => {
    if (isWrite(init)) {
      if (++attempts === 1) {
        stored = { ...stored, scheduled_at: futureTimestamp, session_version: changedVersion }
        return reply({ code: 'conflict', message: 'Conflict' }, 409)
      }
      stored = { ...stored, feedback: 'Korunacak taslak', status: 'completed', session_version: '9007199254741001' }
      return reply({ session_version: stored.session_version })
    }
    if (url.pathname.endsWith('/managed-sessions')) {
      return reply(page(stored.status === 'completed' && url.searchParams.get('window') === 'upcoming' ? [] : [stored]))
    }
  })
  const dialog = await openChange('Tamamla')
  const draft = dialog.getByLabelText<HTMLTextAreaElement>('Geri bildirim (isteğe bağlı)')
  fireEvent.change(draft, { target: { value: 'Korunacak taslak' } })
  confirm(dialog)
  await submitMentor(dialog, 'Tamamla')
  const review = await dialog.findByRole('button', { name: 'Güncel sürümü inceledim' })
  expect(dialog.getByText(new RegExp(changedVersion))).toBeTruthy()
  expect(draft.value).toBe('Korunacak taslak')
  expect(writes().map(payload)).toEqual([{ expected_version: version, feedback: 'Korunacak taslak' }])
  expect(dialog.getByRole<HTMLButtonElement>('button', { name: 'Tamamla' }).disabled).toBe(true)
  fireEvent.click(review)
  expect(dialog.getByRole<HTMLInputElement>('checkbox').checked).toBe(false)
  confirm(dialog)
  await submitMentor(dialog, 'Tamamla')
  await screen.findByText(/Sunucu görüşme yazımını onayladı/)
  expect(writes().map(payload)).toEqual([
    { expected_version: version, feedback: 'Korunacak taslak' },
    { expected_version: changedVersion, feedback: 'Korunacak taslak' },
  ])
})

test('preflight never silently replaces the date draft or writes a now-terminal session', async () => {
  let terminal = false
  const { writes } = await mount((url) => {
    if (terminal && url.pathname.endsWith('/managed-sessions')) {
      return reply(page(url.searchParams.get('window') === 'all'
        ? [{ ...sessionRow, status: 'cancelled', session_version: changedVersion }] : []))
    }
  })
  const dialog = await openChange('Yeniden planla')
  const date = dialog.getByLabelText<HTMLInputElement>('Tarih ve saat')
  fireEvent.change(date, { target: { value: futureInput } })
  terminal = true
  await submitMentor(dialog, 'Yeniden planla')
  await dialog.findByText(/Görüşme son duruma geçti/)
  expect(date.value).toBe(futureInput)
  expect(dialog.queryByRole('button', { name: 'Güncel sürümü inceledim' })).toBeNull()
  expect(dialog.getByRole<HTMLButtonElement>('button', { name: 'Yeniden planla' }).disabled).toBe(true)
  expect(writes()).toHaveLength(0)
})

test('assignment loss while a form is open closes the form and removes inaccessible session content', async () => {
  let revoked = false
  const privateText = 'Yetki kaldırılınca gizlenecek önceki geri bildirim'
  const { writes } = await mount((url) => {
    if (url.pathname.endsWith('/assigned-projects') && revoked) return reply(page([]))
    if (url.pathname.endsWith('/managed-sessions')) return reply(page([{ ...sessionRow, feedback: privateText }]))
  })
  await screen.findByText(privateText)
  const dialog = await openChange('Yeniden planla')
  revoked = true
  fireEvent.change(dialog.getByLabelText('Tarih ve saat'), { target: { value: futureInput } })
  await submitMentor(dialog, 'Yeniden planla')
  await screen.findByText(/güncel yazma kapsamı yok/)
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.queryByText(privateText)).toBeNull()
  expect(writes()).toHaveLength(0)
})

test.each([403, 404])('write-time %s hides the affected session and refreshes scope', async (status) => {
  const { writes, fetch } = await mount((url, init) => {
    if (isWrite(init)) return reply({ message: 'Denied' }, status)
    if (url.pathname.endsWith('/managed-sessions')) return reply(page([{ ...sessionRow, feedback: 'Özel kayıt' }]))
  })
  const dialog = await openChange('Görüşmeyi iptal et')
  confirm(dialog)
  await submitMentor(dialog, 'Görüşmeyi iptal et')
  await screen.findByText(/güncel yazma kapsamı yok/)
  await waitFor(() => expect(fetch.mock.calls.slice(fetch.mock.calls.findIndex(([, init]) => isWrite(init)) + 1)
    .some(([path]) => path.includes('/assigned-projects?'))).toBe(true))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(screen.queryByText('Özel kayıt')).toBeNull()
  expect(writes()).toHaveLength(1)
})

test('finds assignments on later pages before enabling session controls', async () => {
  const { fetch, writes } = await mount((url) => {
    if (!url.pathname.endsWith('/assigned-projects')) return
    const offset = Number(url.searchParams.get('offset'))
    return offset === 9 ? reply(page([assigned])) : reply(page([{ ...assigned, project_id: otherProjectId }], 9))
  })
  expect(screen.queryByRole('button', { name: 'Yeniden planla' })).toBeNull()
  fireEvent.click(await screen.findByRole('button', { name: 'Atamayı doğrula' }))
  await screen.findByRole('button', { name: 'Yeniden planla' })
  expect(fetch.mock.calls.some(([path]) => path.includes('/assigned-projects?limit=12&offset=9'))).toBe(true)
  expect(writes()).toHaveLength(0)
})

test('fails closed when bounded assignment pagination cannot establish permission', async () => {
  let changeScope = false
  const { fetch, writes } = await mount((url) => {
    if (changeScope && url.pathname.endsWith('/assigned-projects')) {
      return reply(page([{ ...assigned, project_id: otherProjectId }], Number(url.searchParams.get('offset')) + 12))
    }
  })
  const dialog = await openChange('Yeniden planla')
  await waitFor(() => expect(fetch.mock.calls.filter(([path]) => path.includes('/assigned-projects?')).length).toBeGreaterThan(1))
  const start = fetch.mock.calls.length
  changeScope = true
  fireEvent.change(dialog.getByLabelText('Tarih ve saat'), { target: { value: futureInput } })
  await submitMentor(dialog, 'Yeniden planla')
  await dialog.findByText(/Güncel atama veya görüşme doğrulanamadı/)
  expect(fetch.mock.calls.slice(start).filter(([path]) => path.includes('/assigned-projects?'))).toHaveLength(4)
  expect(writes()).toHaveLength(0)
})

test('reports a confirmed save separately when feedback refresh fails', async () => {
  let committed = false
  const { writes } = await mount((url, init) => {
    if (isWrite(init)) { committed = true; return reply({ session_version: changedVersion }) }
    if (committed && url.pathname.endsWith('/mentor-feedback')) return reply({ message: 'Unavailable' }, 503)
    if (committed && url.pathname.endsWith('/managed-sessions')) {
      return reply(page([{ ...sessionRow, session_version: changedVersion, scheduled_at: futureTimestamp }]))
    }
  })
  const dialog = await openChange('Yeniden planla')
  fireEvent.change(dialog.getByLabelText('Tarih ve saat'), { target: { value: futureInput } })
  await submitMentor(dialog, 'Yeniden planla')
  await screen.findByText(/Sunucu kayıtlarından bazıları yenilenemedi/)
  expect(screen.getByText('Sunucu görüşme yazımını onayladı.')).toBeTruthy()
  expect(writes()).toHaveLength(1)
})

test('a lost write response stays uncertain despite matching date and later version, with GET-only recovery', async () => {
  let stored = sessionRow
  const { writes, fetch } = await mount((url, init) => {
    if (isWrite(init)) {
      stored = { ...stored, scheduled_at: futureTimestamp, session_version: changedVersion }
      return Promise.reject(new TypeError('fixture connection closed'))
    }
    if (url.pathname.endsWith('/managed-sessions')) return reply(page([stored]))
  })
  const dialog = await openChange('Yeniden planla')
  fireEvent.change(dialog.getByLabelText('Tarih ve saat'), { target: { value: futureInput } })
  await submitMentor(dialog, 'Yeniden planla')
  await dialog.findByText(/Görüşme yazımının sonucu doğrulanamadı/)
  fireEvent.click(dialog.getByRole('button', { name: 'Sunucu kayıtlarını kontrol et' }))
  await dialog.findByText(/Bu yazımın sonucu hâlâ belirsiz/)
  expect(dialog.getByText(new RegExp(changedVersion))).toBeTruthy()
  expect(dialog.getByRole<HTMLButtonElement>('button', { name: 'Yeniden planla' }).disabled).toBe(true)
  expect(fetch.mock.calls.slice(fetch.mock.calls.findIndex(([, init]) => isWrite(init)) + 1)
    .some(([path]) => path.includes('/managed-sessions?'))).toBe(true)
  expect(writes()).toHaveLength(1)
  expect(screen.queryByText('Sunucu görüşme yazımını onayladı.')).toBeNull()
})

test('coordinator and advisor overlap still requires a current assignment for mutation controls', async () => {
  const { writes } = await mount((url) => url.pathname.endsWith('/assigned-projects') ? reply(page([])) : undefined,
    { roles: ['coordinator', 'advisor'] })
  await screen.findByRole('button', { name: 'Atamayı doğrula' })
  expect(screen.queryByRole('button', { name: 'Yeniden planla' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Görüşme planla' })).toBeNull()
  expect(writes()).toHaveLength(0)
})

test('does not verify an acknowledged version against a different server version', async () => {
  let committed = false
  const { writes } = await mount((url, init) => {
    if (isWrite(init)) { committed = true; return reply({ session_version: changedVersion }) }
    if (committed && url.pathname.endsWith('/managed-sessions')) {
      return reply(page([{ ...sessionRow, scheduled_at: futureTimestamp, session_version: '9007199254741001' }]))
    }
  })
  const dialog = await openChange('Yeniden planla')
  fireEvent.change(dialog.getByLabelText('Tarih ve saat'), { target: { value: futureInput } })
  await submitMentor(dialog, 'Yeniden planla')
  await screen.findByText('Görüşme sunucu listesinde farklı bir sürümle görünüyor.')
  expect(screen.queryByText('Görüşme ve kaydedilen sürüm sunucu listesinden doğrulandı.')).toBeNull()
  expect(writes()).toHaveLength(1)
})

test('drops a pending mutation result after logout and account change', async () => {
  let nextAccount = false
  let finish!: (response: Response) => void
  const pending = new Promise<Response>((resolve) => { finish = resolve })
  const { writes, client, session } = await mount((url, init) => {
    if (isWrite(init)) return pending
    if (nextAccount && url.pathname.endsWith('/assigned-projects')) return reply(page([]))
    if (url.pathname.endsWith('/managed-sessions')) return reply(page(nextAccount ? [{
      ...sessionRow, advisor_id: '3', id: '74', feedback: 'Yeni hesaba ait geri bildirim',
    }] : [{ ...sessionRow, feedback: 'Önceki danışmanın geri bildirimi' }]))
  })
  await screen.findByText('Önceki danışmanın geri bildirimi')
  const dialog = await openChange('Yeniden planla')
  fireEvent.change(dialog.getByLabelText('Tarih ve saat'), { target: { value: futureInput } })
  await submitMentor(dialog, 'Yeniden planla')
  await waitFor(() => expect(writes()).toHaveLength(1))
  await act(async () => { session.logout() })
  expect(client.getQueryCache().findAll({ queryKey: ['private'] })).toEqual([])
  nextAccount = true
  await act(async () => { await session.login(credentials) })
  await screen.findByText('Yeni hesaba ait geri bildirim')
  await act(async () => { finish(reply({ session_version: changedVersion })) })
  expect(screen.queryByText('Önceki danışmanın geri bildirimi')).toBeNull()
  expect(screen.queryByText('Sunucu görüşme yazımını onayladı.')).toBeNull()
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(writes()).toHaveLength(1)
})
