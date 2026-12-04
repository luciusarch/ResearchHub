import { ApiError } from '../../api/http'
import { Alert } from '../../components/ui/surfaces'

type Read<T> = {
  data?: { kind: 'ready'; value: T } | { kind: string }
  isFetchedAfterMount: boolean
  error: unknown
}

function stale(error: unknown) {
  return error instanceof ApiError && error.status === 503
}

export function available<T>(query: Read<T>): T | undefined {
  const response = query.data
  if (query.isFetchedAfterMount && (!query.error || stale(query.error)) && response?.kind === 'ready' && 'value' in response) {
    return response.value
  }
}

export function Stale({ query }: { query: Read<unknown> }) {
  return stale(query.error) && available(query) !== undefined
    ? <Alert>Rapor güncellenemedi. Son doğrulanan değerler gösteriliyor.</Alert> : null
}
