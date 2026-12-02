export type Failure = 'authentication' | 'forbidden' | 'missing' | 'conflict' | 'validation' | 'throttled'
  | 'unavailable' | 'invalid_response' | 'network' | 'timeout' | 'cancelled'

export class ApiError extends Error {
  constructor(readonly kind: Failure, readonly status?: number, readonly code?: string) {
    super(kind)
    this.name = 'ApiError'
  }
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

const knownCodes = new Set([
  'invalid_credentials', 'login_throttled', 'forbidden', 'not_found', 'conflict', 'invalid_request',
  'invalid_operation', 'invalid_state', 'transaction_conflict', 'database_unavailable', 'request_too_large', 'internal_error',
])

function failure(status: number): Failure {
  switch (status) {
    case 401: return 'authentication'
    case 403: return 'forbidden'
    case 404: return 'missing'
    case 409: return 'conflict'
    case 400: case 413: case 422: return 'validation'
    case 429: return 'throttled'
    default: return status >= 500 ? 'unavailable' : 'invalid_response'
  }
}

type HttpOptions = {
  method?: 'GET' | 'POST' | 'PATCH'
  token?: string
  body?: object
  signal?: AbortSignal
  timeout?: number
  expectedStatus?: number
}

export async function requestJson(path: string, {
  method = 'GET', token, body, signal, timeout = 10_000, expectedStatus = 200,
}: HttpOptions = {}): Promise<unknown> {
  if (!/^\/api\/v1\/[a-z0-9_-]+(?:\/[a-z0-9_-]+)*(?:\?[^#]*)?$/.test(path)) {
    throw new ApiError('invalid_response')
  }
  const deadline = AbortSignal.timeout(timeout)
  const requestSignal = signal ? AbortSignal.any([signal, deadline]) : deadline
  const headers = new Headers({ Accept: 'application/json' })
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  try {
    const response = await fetch(path, {
      method, headers, signal: requestSignal, cache: 'no-store', credentials: 'omit', redirect: 'error',
      referrerPolicy: 'no-referrer', body: body === undefined ? undefined : JSON.stringify(body),
    })
    requestSignal.throwIfAborted()
    const json = (response.headers.get('content-type') ?? '').split(';')[0].trim() === 'application/json'
    if (!response.ok) {
      const payload: unknown = json ? await response.json().catch(() => null) : null
      requestSignal.throwIfAborted()
      const code = isRecord(payload) && typeof payload.message === 'string' && typeof payload.code === 'string'
        && knownCodes.has(payload.code) ? payload.code : undefined
      throw new ApiError(failure(response.status), response.status, code)
    }
    if (response.status !== expectedStatus || (!json && expectedStatus !== 204)) {
      throw new ApiError('invalid_response', response.status)
    }
    if (expectedStatus === 204) return undefined
    const data: unknown = await response.json().catch(() => { throw new ApiError('invalid_response', response.status) })
    requestSignal.throwIfAborted()
    return data
  } catch (error) {
    if (signal?.aborted) throw new ApiError('cancelled')
    if (deadline.aborted) throw new ApiError('timeout')
    throw error instanceof ApiError ? error : new ApiError('network')
  }
}
