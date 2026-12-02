import { queryOptions } from '@tanstack/react-query'
import { ApiError } from '../../api/http'
import type { OperationInput, OperationResult, ReadOperation } from '../../api/operations'
import { privateQuery } from '../../api/queries'
import type { Identity } from '../../auth/contracts'
import type { Session } from '../../auth/session'

export type WorkflowSession = { session: Session; generation: number; identity: Identity }
type ReadResult<T> = { kind: 'ready'; value: T } | { kind: 'denied' | 'missing' | 'unavailable' }
export const PAGE_SIZE = 12

export function workflowRead<K extends ReadOperation>(auth: WorkflowSession, operation: K, input: OperationInput<K>) {
  const base = privateQuery(auth.session, auth.generation, operation, input)
  return queryOptions({
    queryKey: [...base.queryKey, 'opportunity-workflow'] as const,
    queryFn: async (context): Promise<ReadResult<OperationResult<K>>> => {
      try {
        return { kind: 'ready', value: await base.queryFn(context) }
      } catch (error) {
        if (error instanceof ApiError) {
          if (error.kind === 'forbidden') return { kind: 'denied' }
          if (error.kind === 'missing') return { kind: 'missing' }
          if (error.kind === 'invalid_response') return { kind: 'unavailable' }
        }
        throw error
      }
    },
    refetchOnMount: 'always',
  })
}

export function pageNext(page: { has_more: boolean; next_offset?: number | null }, offset: number) {
  const next = page.next_offset
  return page.has_more && next != null && Number.isInteger(next) && next > offset && next <= 10000 ? next : undefined
}

export function searchValue(value: string, limit: number) {
  if (/[\x00-\x1f\x7f]/.test(value) || value.length > limit) return null
  return value.trim() || undefined
}
