import { ApiError, isRecord } from '../api/http'
import { operations, type ApiOperations } from '../api/generated'
import { loginOperation } from '../api/operations'
import { isRole, type Role } from '../i18n/tr'

export type Identity = { id: number; display_name: string; is_active: true; roles: Role[] }
export type Credentials = ApiOperations['login_api_v1_auth_login_post']['input']['body']

export function verifyIdentity(data: unknown): Identity {
  if (!isRecord(data) || typeof data.id !== 'number' || !Number.isSafeInteger(data.id) || data.id < 1
    || typeof data.display_name !== 'string' || !data.display_name.trim() || data.is_active !== true
    || !Array.isArray(data.roles) || !data.roles.every(isRole) || new Set(data.roles).size !== data.roles.length) {
    throw new ApiError('invalid_response')
  }
  return { id: data.id, display_name: data.display_name, roles: data.roles, is_active: true }
}

export async function requestToken(body: Credentials, signal: AbortSignal) {
  const data = await loginOperation({ body }, signal)
  if (!isRecord(data) || typeof data.access_token !== 'string' || data.access_token.length > 4096
    || !/^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(data.access_token)
    || data.token_type !== 'bearer' || typeof data.expires_in !== 'number'
    || !Number.isSafeInteger(data.expires_in) || data.expires_in < 60 || data.expires_in > 1800) {
    throw new ApiError('invalid_response')
  }
  return { token: data.access_token, lifetime: data.expires_in * 1000 }
}

export const identityPath = operations.me_api_v1_auth_me_get[1]
