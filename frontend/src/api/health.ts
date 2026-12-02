function healthOrigin() {
  const value = import.meta.env.VITE_API_BASE_URL
  if (!value) return ''
  const url = new URL(value)
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password
    || url.pathname !== '/' || url.search || url.hash) throw new Error('Health check unavailable')
  return url.origin
}

export async function checkHealth(
  endpoint: 'live' | 'ready',
  signal: AbortSignal,
): Promise<'alive' | 'ready'> {
  const response = await fetch(`${healthOrigin()}/health/${endpoint}`, {
    cache: 'no-store',
    credentials: 'omit',
    redirect: 'error',
    signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
  })

  const expectedStatus = endpoint === 'live' ? 'alive' : 'ready'
  if (!response.ok || (await response.json())?.status !== expectedStatus) {
    throw new Error('Health check unavailable')
  }
  return expectedStatus
}
