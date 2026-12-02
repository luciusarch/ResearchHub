import { afterEach, expect, test, vi } from 'vitest'
import { createQueryClient } from '../app/queryClient'
import { Session } from './session'
import { verifyIdentity } from './contracts'

const credentials = { email: 'synthetic@example.invalid', password: '  exact synthetic input  ' }
const identity = { id: 1, display_name: 'Sentetik Öğrenci', is_active: true, roles: ['student'] }
const authentication = { access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 60 }
const sessions: Session[] = []

afterEach(() => {
  sessions.splice(0).forEach((session) => session.logout())
  vi.useRealTimers()
})

function client() {
  const queries = createQueryClient()
  const session = new Session(queries)
  sessions.push(session)
  return { session, queries }
}

function successfulLogin() {
  return vi.fn()
    .mockResolvedValueOnce(Response.json(authentication))
    .mockResolvedValueOnce(Response.json(identity))
}

test('does not authenticate before verified identity and prevents duplicate login', async () => {
  let complete: ((response: Response) => void) | undefined
  const delayed = new Promise<Response>((resolve) => { complete = resolve })
  const fetch = vi.fn().mockResolvedValueOnce(Response.json(authentication)).mockReturnValueOnce(delayed)
  vi.stubGlobal('fetch', fetch)
  const { session } = client()
  const signingIn = session.login(credentials)
  await vi.waitFor(() => expect(session.snapshot().phase).toBe('verifying'))
  await session.login(credentials)
  expect(fetch).toHaveBeenCalledTimes(2)
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual(credentials)
  expect(fetch.mock.calls[0][1].headers.has('Authorization')).toBe(false)
  expect(fetch.mock.calls[1][1].headers.get('Authorization')).toBe('Bearer fixture.jwt.value')
  complete?.(Response.json(identity))
  await signingIn
  expect(session.snapshot()).toMatchObject({ phase: 'authenticated', identity })
  expect(JSON.stringify(session.snapshot())).not.toContain(authentication.access_token)
})

test.each([
  [401, 'anonymous', 'invalid'],
  [429, 'anonymous', 'throttled'],
  [503, 'unavailable', undefined],
] as const)('handles login HTTP %s without exposing details', async (status, phase, issue) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ message: 'private error' }, { status })))
  const { session } = client()
  await session.login(credentials)
  expect(session.snapshot()).toEqual(issue ? { phase, issue } : { phase })
})

test.each([401, 200])('drops a successful token when identity HTTP %s fails validation', async (status) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(Response.json(authentication))
    .mockResolvedValueOnce(Response.json({ ...identity, id: Number.MAX_SAFE_INTEGER + 1 }, { status })))
  const { session } = client()
  await session.login(credentials)
  expect(session.snapshot()).toEqual({ phase: 'anonymous', issue: 'malformed' })
  await expect(session.request('/api/v1/projects', 1)).rejects.toMatchObject({ kind: 'cancelled' })
})

test('expires when elapsed wall time is checked after tab wake', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('fetch', successfulLogin())
  const { session, queries } = client()
  const now = Date.now()
  await session.login(credentials)
  queries.setQueryData(['private', 'prior'], 'private')
  queries.setQueryData(['health', 'ready'], 'ready')
  vi.setSystemTime(now + 60_001)
  session.checkExpiry()
  expect(session.snapshot().phase).toBe('expired')
  expect(queries.getQueryData(['private', 'prior'])).toBeUndefined()
  expect(queries.getQueryData(['health', 'ready'])).toBe('ready')
})

test('preserves a session on 403 and invalidates only on its own 401', async () => {
  const fetch = successfulLogin()
    .mockResolvedValueOnce(Response.json({ message: 'denied' }, { status: 403 }))
    .mockResolvedValueOnce(Response.json({ message: 'denied' }, { status: 401 }))
  vi.stubGlobal('fetch', fetch)
  const { session } = client()
  await session.login(credentials)
  const state = session.snapshot()
  if (state.phase !== 'authenticated') throw Error('Setup failed')
  await expect(session.request('/api/v1/projects', state.generation)).rejects.toMatchObject({ kind: 'forbidden' })
  expect(session.snapshot().phase).toBe('authenticated')
  await expect(session.request('/api/v1/projects', state.generation)).rejects.toMatchObject({ kind: 'authentication' })
  expect(session.snapshot().phase).toBe('expired')
})

test('role source rejects unsafe IDs and unexpected roles', () => {
  expect(() => verifyIdentity({ ...identity, id: 9007199254740992 })).toThrow()
  expect(() => verifyIdentity({ ...identity, roles: ['root'] })).toThrow()
  expect(verifyIdentity({ ...identity, roles: ['student', 'evaluator'] }).roles).toEqual(['student', 'evaluator'])
})
