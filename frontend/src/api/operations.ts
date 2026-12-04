import { type Session } from '../auth/session'
import { parseId } from '../utils/identifier'
import { operations, schemas, type ApiOperations } from './generated'
import { ApiError, isRecord, requestJson } from './http'

export type Operation = keyof ApiOperations
export type OperationInput<K extends Operation> = ApiOperations[K]['input']
export type OperationResult<K extends Operation> = ApiOperations[K]['result']
export type PrivateOperation = Exclude<Operation, 'login_api_v1_auth_login_post'>
export type ReadOperation = {
  [K in PrivateOperation]: typeof operations[K][0] extends 'GET' ? K : never
}[PrivateOperation]
export type WriteOperation = Exclude<PrivateOperation, ReadOperation>

type Scalar = string | null | boolean | number
type Shape = readonly ['string' | 'integer' | 'number' | 'boolean' | 'null']
  | readonly ['ref', string] | readonly ['enum', readonly Scalar[]]
  | readonly ['array', Shape] | readonly ['union', readonly Shape[]]
  | readonly ['dictionary', readonly string[], Shape]
  | readonly ['object', readonly (readonly [string, boolean, Shape])[]]

const runtimeSchemas: Readonly<Record<string, Shape>> = schemas

function matches(shape: Shape, value: unknown, field?: string): boolean {
  switch (shape[0]) {
    case 'ref': return matches(runtimeSchemas[shape[1]], value, field)
    case 'enum': return shape[1].some((item) => item === value)
    case 'union': return shape[1].some((option) => matches(option, value, field))
    case 'array': return Array.isArray(value) && value.every((item) => matches(shape[1], item))
    case 'dictionary': return isRecord(value)
      && Object.entries(value).every(([key, item]) => shape[1].includes(key) && matches(shape[2], item))
    case 'object': return isRecord(value)
      && shape[1].every(([key, required, rule]) => Object.hasOwn(value, key)
        ? matches(rule, value[key], key) : !required)
      && Object.keys(value).every((key) => shape[1].some(([field]) => field === key))
    case 'null': return value === null
    case 'integer': return typeof value === 'number' && Number.isSafeInteger(value)
    case 'number': return typeof value === 'number' && Number.isFinite(value)
    case 'string': return typeof value === 'string' && (!(field === 'id' || field?.endsWith('_id')) || parseId(value) !== undefined)
    case 'boolean': return typeof value === 'boolean'
  }
}

function options<K extends Operation>(operation: K, input: OperationInput<K>) {
  const [method, template, expectedStatus] = operations[operation]
  const pathParams: Record<string, unknown> = 'path' in input && isRecord(input.path) ? input.path : {}
  let path = template.replace(/\{([a-z_]+)\}/g, (_, key: string) => {
    if (operation === 'get_observatory_plan' && key === 'scenario_id') {
      const scenario = pathParams[key]
      if (typeof scenario !== 'string' || !/^[a-z0-9_-]{16,64}$/.test(scenario)) throw new ApiError('validation')
      return scenario
    }
    const id = parseId(pathParams[key])
    if (!id) throw new ApiError('validation')
    return id
  })
  const query = new URLSearchParams()
  if ('query' in input && isRecord(input.query)) {
    for (const [key, value] of Object.entries(input.query)) {
      if (value === null || value === undefined) continue
      if ((key.endsWith('_id') && !parseId(value)) || !['string', 'number', 'boolean'].includes(typeof value)) {
        throw new ApiError('validation')
      }
      query.set(key, String(value))
    }
  }
  if (query.size) path += `?${query.toString()}`
  const body = 'body' in input && isRecord(input.body) ? input.body : undefined
  if (body && Object.entries(body).some(([key, value]) => key.endsWith('_id') && value !== null && !parseId(value))) {
    throw new ApiError('validation')
  }
  return { path, method, body, expectedStatus }
}

function validated<K extends Operation>(operation: K, value: unknown): OperationResult<K> {
  if (!matches(operations[operation][3], value)) throw new ApiError('invalid_response')
  if (operation === 'get_dashboard_summary' && isRecord(value) && isRecord(value.visible_projects_by_status)
    && Object.values(value.visible_projects_by_status).some((count) => typeof count !== 'number' || count < 0)) {
    throw new ApiError('invalid_response')
  }
  return value as OperationResult<K>
}

export async function loginOperation(input: OperationInput<'login_api_v1_auth_login_post'>, signal: AbortSignal) {
  const operation = 'login_api_v1_auth_login_post'
  const { path, ...init } = options(operation, input)
  return validated(operation, await requestJson(path, { ...init, signal }))
}

export async function privateOperation<K extends PrivateOperation>(
  session: Session, generation: number, operation: K, input: OperationInput<K>, signal?: AbortSignal,
): Promise<OperationResult<K>> {
  const { path, ...init } = options(operation, input)
  return validated(operation, await session.request(path, generation, { ...init, signal }))
}
