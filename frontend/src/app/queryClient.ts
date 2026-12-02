import { QueryClient } from '@tanstack/react-query'
import { ApiError } from '../api/http'

export const privateScope = ['private'] as const

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        gcTime: 5 * 60_000,
        retry: (count, error) => count < 1 && error instanceof ApiError
          && ['network', 'timeout', 'unavailable'].includes(error.kind),
      },
      mutations: { retry: false },
    },
  })
}
