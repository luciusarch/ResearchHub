import { expect, test, vi } from 'vitest'
import { createQueryClient } from '../app/queryClient'
import { Session } from '../auth/session'
import { requestJson } from './http'
import { privateOperation } from './operations'
import { invalidateAfterWrite, privateMutation, privateQuery } from './queries'

const signed = { access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 }
const identity = { id: 1, display_name: 'Sentetik', is_active: true, roles: ['student'] }
const credentials = { email: 'synthetic@example.invalid', password: 'fixture password' }

async function setup() {
  const queries = createQueryClient()
  const session = new Session(queries)
  const fetch = vi.fn().mockResolvedValueOnce(Response.json(signed)).mockResolvedValueOnce(Response.json(identity))
  vi.stubGlobal('fetch', fetch)
  await session.login(credentials)
  const state = session.snapshot()
  if (state.phase !== 'authenticated') throw new Error('Fixture identity unavailable')
  return { queries, session, generation: state.generation, fetch }
}

test('only sends protected headers on a fixed same-origin API path and refuses redirects', async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({}))
  vi.stubGlobal('fetch', fetch)
  for (const path of ['https://example.invalid/api/v1/projects', '//example.invalid', '/api/v1/../secret',
    '/api/v1/%2fexample.invalid', '/api/v1/projects#fake', '/health/ready']) {
    await expect(requestJson(path, { token: 'fixture' })).rejects.toMatchObject({ kind: 'invalid_response' })
  }
  await requestJson('/api/v1/projects?q=encoded+text', { token: 'fixture' })
  expect(fetch).toHaveBeenCalledTimes(1)
  expect(fetch.mock.calls[0][1]).toMatchObject({ cache: 'no-store', credentials: 'omit', redirect: 'error' })
})

test('maps safe HTTP errors and rejects non-JSON or unexpected success statuses', async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json({ code: 'invalid_state', message: 'sensitive fixture text' }, { status: 422 }))
    .mockResolvedValueOnce(new Response('<html>unexpected</html>'))
    .mockResolvedValueOnce(Response.json({}, { status: 202 }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockRejectedValueOnce(new TypeError('sensitive network error'))
  vi.stubGlobal('fetch', fetch)
  await expect(requestJson('/api/v1/projects')).rejects.toMatchObject({ kind: 'validation', code: 'invalid_state', message: 'validation' })
  await expect(requestJson('/api/v1/projects')).rejects.toMatchObject({ kind: 'invalid_response' })
  await expect(requestJson('/api/v1/projects')).rejects.toMatchObject({ kind: 'invalid_response' })
  await expect(requestJson('/api/v1/projects', { expectedStatus: 204 })).resolves.toBeUndefined()
  await expect(requestJson('/api/v1/projects')).rejects.toMatchObject({ kind: 'network' })
})

test('distinguishes caller abort from bounded timeout', async () => {
  vi.stubGlobal('fetch', vi.fn((_path, { signal }: RequestInit) => new Promise<Response>((_resolve, reject) => {
    if (signal?.aborted) reject(signal.reason)
    else signal?.addEventListener('abort', () => reject(signal.reason), { once: true })
  })))
  const controller = new AbortController()
  const pending = requestJson('/api/v1/projects', { signal: controller.signal })
  controller.abort()
  await expect(pending).rejects.toMatchObject({ kind: 'cancelled' })
  await expect(requestJson('/api/v1/projects', { timeout: 5 })).rejects.toMatchObject({ kind: 'timeout' })
})

test('preserves large path, filter, and command IDs as canonical strings', async () => {
  const { session, generation, fetch } = await setup()
  try {
    fetch.mockResolvedValueOnce(Response.json({ items: [], has_more: false, next_offset: null, next_cursor: null }))
      .mockResolvedValueOnce(Response.json({ member_user_id: '9223372036854775807' }))
    await privateOperation(session, generation, 'list_project_tasks', {
      path: { project_id: '9007199254740995' }, query: { assignee_id: '9223372036854775807', status: 'todo' },
    })
    const result = await privateOperation(session, generation, 'add_project_member', {
      path: { project_id: '9007199254740995' }, body: { candidate_id: '9223372036854775807' },
    })
    expect(fetch.mock.calls[2][0]).toBe('/api/v1/projects/9007199254740995/tasks?assignee_id=9223372036854775807&status=todo')
    expect(JSON.parse(fetch.mock.calls[3][1].body)).toEqual({ candidate_id: '9223372036854775807' })
    expect(result.member_user_id).toBe('9223372036854775807')
    await expect(privateOperation(session, generation, 'get_project', { path: { project_id: '9223372036854775808' } }))
      .rejects.toMatchObject({ kind: 'validation' })
    expect(fetch).toHaveBeenCalledTimes(4)
  } finally { session.logout() }
})

test('rejects unexpected, out-of-range or excessively broad product payloads', async () => {
  const { session, generation, fetch } = await setup()
  try {
    const path = { project_id: '1' }
    fetch.mockResolvedValueOnce(Response.json({ member_user_id: '9223372036854775808' }))
      .mockResolvedValueOnce(Response.json({ member_user_id: '1', raw_private_value: 'unexpected' }))
    for (const _ of [0, 1]) {
      await expect(privateOperation(session, generation, 'add_project_member', { path, body: { candidate_id: '1' } }))
        .rejects.toMatchObject({ kind: 'invalid_response' })
    }
  } finally { session.logout() }
})

test.each([200, 401])('isolates old private response %s during logout and account switching', async (status) => {
  const { session, generation, queries, fetch } = await setup()
  const pending: { resolve?: (response: Response) => void } = {}
  fetch.mockImplementationOnce(() => new Promise<Response>((resolve) => { pending.resolve = resolve }))
  const old = privateQuery(session, generation, 'list_projects', {})
  const result = queries.fetchQuery(old).catch((error: unknown) => error)
  await vi.waitFor(() => expect(pending.resolve).toBeDefined())
  queries.setQueryData(['health', 'ready'], 'ready')
  session.logout()
  expect(fetch.mock.calls[2][1].signal.aborted).toBe(true)

  try {
    fetch.mockResolvedValueOnce(Response.json(signed))
      .mockResolvedValueOnce(Response.json({ ...identity, id: 2, roles: ['admin'] }))
    await session.login(credentials)
    const next = session.snapshot()
    if (next.phase !== 'authenticated') throw new Error('Second account missing')
    pending.resolve?.(Response.json({ items: ['old'] }, { status }))
    await result
    expect(session.snapshot()).toEqual(next)
    expect(queries.getQueryData(old.queryKey)).toBeUndefined()
    expect(queries.getQueryData(privateQuery(session, next.generation, 'list_projects', {}).queryKey)).toBeUndefined()
    expect(queries.getQueryData(['health', 'ready'])).toBe('ready')
  } finally { session.logout() }
})

test('refreshes changed roles and invalidates only the old private generation', async () => {
  const { session, generation, queries, fetch } = await setup()
  try {
    queries.setQueryData(['private', generation, 'get_project'], 'previous')
    fetch.mockResolvedValueOnce(Response.json({ ...identity, roles: ['student', 'admin'] }))
    await session.refreshIdentity()
    expect(session.snapshot()).toMatchObject({ phase: 'authenticated', identity: { roles: ['student', 'admin'] } })
    expect(queries.getQueryData(['private', generation, 'get_project'])).toBeUndefined()
    await expect(session.request('/api/v1/projects', generation)).rejects.toMatchObject({ kind: 'cancelled' })
  } finally { session.logout() }
})

test('never retries failed mutations and scopes invalidation to the active generation', async () => {
  const { session, generation, queries, fetch } = await setup()
  try {
    fetch.mockRejectedValueOnce(new TypeError('test'))
    const mutate = queries.getMutationCache().build(queries, privateMutation(session, generation, 'approve_expense'))
    await expect(mutate.execute({ path: { expense_id: '1' } })).rejects.toMatchObject({ kind: 'network' })
    expect(fetch).toHaveBeenCalledTimes(3)
    const budget = privateQuery(session, generation, 'get_project_budget', { path: { project_id: '1' } })
    const previous = privateQuery(session, generation + 1, 'get_project_budget', { path: { project_id: '1' } })
    const balance = { allocated_amount: '0.00', approved_amount: '0.00', currency: 'TRY', pending_amount: '0.00',
      project_id: '1', remaining_amount: '0.00', utilization_pct: '0.00' }
    queries.setQueryData(budget.queryKey, balance)
    queries.setQueryData(previous.queryKey, balance)
    await invalidateAfterWrite(queries, generation, 'expense')
    expect(queries.getQueryState(budget.queryKey)?.isInvalidated).toBe(true)
    expect(queries.getQueryState(previous.queryKey)?.isInvalidated).toBe(false)
  } finally { session.logout() }
})

test('accepts an authorized dashboard with a non-empty status dictionary', async () => {
  const { session, generation, fetch } = await setup()
  const data = {
    visible_projects_by_status: { active: 1, planning: 2 },
    visible_active_project_count: 1, visible_open_task_count: 2, open_opportunity_count: 3,
    upcoming_tasks: [], project_progress: [], budgets_by_currency: [],
  }
  try {
    fetch.mockResolvedValueOnce(Response.json(data))
    await expect(privateOperation(session, generation, 'get_dashboard_summary', {})).resolves.toEqual(data)
  } finally { session.logout() }
})

test.each([{ }, { planning: 0, active: 2, completed: 3, archived: 4 }])(
  'accepts an empty or full dashboard dictionary %#',
  async (status) => {
    const { session, generation, fetch } = await setup()
    const data = {
      visible_projects_by_status: status,
      visible_active_project_count: 0, visible_open_task_count: 0, open_opportunity_count: 0,
      upcoming_tasks: [], project_progress: [], budgets_by_currency: [],
    }
    try {
      fetch.mockResolvedValueOnce(Response.json(data))
      await expect(privateOperation(session, generation, 'get_dashboard_summary', {})).resolves.toEqual(data)
    } finally { session.logout() }
  },
)

test.each([{ draft: 1 }, { active: 1.5 }, { active: '1' }, { active: 9007199254740992 }, { active: -1 }, [], null])(
  'fails closed on malformed dashboard dictionary %#',
  async (status) => {
    const { session, generation, fetch } = await setup()
    try {
      fetch.mockResolvedValueOnce(Response.json({
        visible_projects_by_status: status,
        visible_active_project_count: 0, visible_open_task_count: 0, open_opportunity_count: 0,
        upcoming_tasks: [], project_progress: [], budgets_by_currency: [],
      }))
      await expect(privateOperation(session, generation, 'get_dashboard_summary', {})).rejects.toMatchObject({ kind: 'invalid_response' })
    } finally { session.logout() }
  },
)
