import { afterEach, expect, test, vi } from 'vitest'
import { checkHealth } from './health'

afterEach(() => vi.unstubAllEnvs())

test('uses a trusted optional origin solely for anonymous health requests', async () => {
  vi.stubEnv('VITE_API_BASE_URL', 'https://health.example.invalid/')
  const fetch = vi.fn().mockResolvedValue(Response.json({ status: 'ready' }))
  vi.stubGlobal('fetch', fetch)
  await expect(checkHealth('ready', new AbortController().signal)).resolves.toBe('ready')
  expect(fetch).toHaveBeenCalledWith('https://health.example.invalid/health/ready', expect.objectContaining({
    credentials: 'omit', redirect: 'error', cache: 'no-store',
  }))
  expect(fetch.mock.calls[0][1].headers).toBeUndefined()
})

test('rejects optional health origins containing path or query data', async () => {
  const fetch = vi.fn()
  vi.stubGlobal('fetch', fetch)
  for (const invalid of ['https://health.example.invalid/private', 'https://health.example.invalid/?parameter=value',
    '/proxy', 'file:///local']) {
    vi.stubEnv('VITE_API_BASE_URL', invalid)
    await expect(checkHealth('live', new AbortController().signal)).rejects.toThrow()
  }
  expect(fetch).not.toHaveBeenCalled()
})
