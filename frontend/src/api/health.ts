const apiBase = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')

export async function checkHealth(
  endpoint: 'live' | 'ready',
  signal: AbortSignal,
): Promise<'alive' | 'ready'> {
  const response = await fetch(`${apiBase}/health/${endpoint}`, {
    cache: 'no-store',
    signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
  })

  const expectedStatus = endpoint === 'live' ? 'alive' : 'ready'
  if (!response.ok || (await response.json())?.status !== expectedStatus) {
    throw new Error('Health check unavailable')
  }
  return expectedStatus
}
