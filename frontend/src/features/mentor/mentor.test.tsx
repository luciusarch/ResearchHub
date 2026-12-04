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
