import type { QueryClient } from '@tanstack/react-query'
import { ApiError, requestJson } from '../api/http'
import { privateScope } from '../app/queryClient'
import { identityPath, requestToken, verifyIdentity, type Credentials, type Identity } from './contracts'

export type SessionState =
  | { phase: 'anonymous'; issue?: 'invalid' | 'throttled' | 'malformed' }
  | { phase: 'authenticating' | 'verifying' | 'expired' | 'unavailable' }
  | { phase: 'authenticated'; identity: Identity; generation: number }

type Active = { token: string; expiresAt: number; controller: AbortController; generation: number }
export type PrivateRequest = { method?: 'GET' | 'POST' | 'PATCH'; body?: object; signal?: AbortSignal; expectedStatus?: number }

export class Session {
  private state: SessionState = { phase: 'anonymous' }
  private listeners = new Set<() => void>()
  private generation = 0
  private attempt?: AbortController
  private active?: Active
  private timer?: ReturnType<typeof setTimeout>

  constructor(private readonly queries: QueryClient) {}

  snapshot = () => this.state
  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => { this.listeners.delete(listener) }
  }

  private publish(state: SessionState) {
    this.state = state
    this.listeners.forEach((listener) => listener())
  }

  private release() {
    this.attempt?.abort()
    this.attempt = undefined
    this.active?.controller.abort()
    this.active = undefined
    ++this.generation
    clearTimeout(this.timer)
    this.timer = undefined
    void this.queries.cancelQueries({ queryKey: privateScope })
    this.queries.removeQueries({ queryKey: privateScope })
    this.queries.getMutationCache().clear()
  }

  logout = () => {
    this.release()
    this.publish({ phase: 'anonymous' })
  }

  private expire() {
    this.release()
    this.publish({ phase: 'expired' })
  }

  checkExpiry = () => {
    if (this.active && Date.now() >= this.active.expiresAt) this.expire()
  }

  private establish(token: string, expiresAt: number, identity: Identity) {
    const remaining = expiresAt - Date.now()
    if (remaining <= 0) { this.expire(); return }
    const generation = ++this.generation
    this.active = { token, expiresAt, controller: new AbortController(), generation }
    this.timer = setTimeout(this.checkExpiry, remaining)
    this.publish({ phase: 'authenticated', identity, generation })
  }

  async login(credentials: Credentials) {
    if (this.attempt || this.active) return
    const attempt = new AbortController()
    this.attempt = attempt
    const startedAt = Date.now()
    this.publish({ phase: 'authenticating' })
    try {
      const { token, lifetime } = await requestToken(credentials, attempt.signal)
      if (this.attempt !== attempt) return
      this.publish({ phase: 'verifying' })
      const identity = verifyIdentity(await requestJson(identityPath, { token, signal: attempt.signal }))
      if (this.attempt !== attempt) return
      this.establish(token, startedAt + lifetime, identity)
    } catch (error) {
      if (this.attempt !== attempt) return
      if (error instanceof ApiError) {
        if (error.kind === 'authentication') {
          this.publish({ phase: 'anonymous', issue: this.state.phase === 'verifying' ? 'malformed' : 'invalid' })
        } else if (error.kind === 'throttled') this.publish({ phase: 'anonymous', issue: 'throttled' })
        else if (error.kind === 'validation') this.publish({ phase: 'anonymous', issue: 'invalid' })
        else if (error.kind === 'invalid_response') this.publish({ phase: 'anonymous', issue: 'malformed' })
        else this.publish({ phase: 'unavailable' })
      } else this.publish({ phase: 'unavailable' })
    } finally {
      if (this.attempt === attempt) this.attempt = undefined
    }
  }

  async request(path: string, generation: number, { signal, ...options }: PrivateRequest = {}) {
    this.checkExpiry()
    const active = this.active
    if (!active || active.generation !== generation) throw new ApiError('cancelled')
    const combined = signal ? AbortSignal.any([active.controller.signal, signal]) : active.controller.signal
    try {
      const data = await requestJson(path, { ...options, token: active.token, signal: combined })
      this.checkExpiry()
      if (this.active !== active || combined.aborted) throw new ApiError('cancelled')
      return data
    } catch (error) {
      if (this.active === active && error instanceof ApiError && error.kind === 'authentication') this.expire()
      throw error
    }
  }

  async refreshIdentity() {
    const active = this.active
    const previous = this.state
    if (!active || previous.phase !== 'authenticated') throw new ApiError('cancelled')
    let identity: Identity
    try {
      identity = verifyIdentity(await this.request(identityPath, active.generation))
      if (identity.id !== previous.identity.id) throw new ApiError('invalid_response')
    } catch (error) {
      if (this.active === active && error instanceof ApiError && error.kind === 'invalid_response') this.expire()
      throw error
    }
    if (this.active !== active) throw new ApiError('cancelled')
    if (identity.roles.join(',') !== previous.identity.roles.join(',')) {
      this.release()
      this.establish(active.token, active.expiresAt, identity)
    } else this.publish({ ...previous, identity })
  }
}
