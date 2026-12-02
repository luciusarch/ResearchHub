import { queryOptions, type QueryClient } from '@tanstack/react-query'
import { privateScope } from '../app/queryClient'
import type { Session } from '../auth/session'
import { privateOperation, type OperationInput, type ReadOperation, type WriteOperation } from './operations'

const namespace = (generation: number, operation: ReadOperation) => [...privateScope, generation, operation] as const

export function privateQuery<K extends ReadOperation>(session: Session, generation: number, operation: K, input: OperationInput<K>) {
  const queryFn = async (context: { signal: AbortSignal }) => {
    // Let StrictMode reattach before observing the cancellation signal.
    await Promise.resolve()
    return privateOperation(session, generation, operation, input, context.signal)
  }
  return { ...queryOptions({ queryKey: [...namespace(generation, operation), input] as const, queryFn }), queryFn }
}

export function privateMutation<K extends WriteOperation>(session: Session, generation: number, operation: K) {
  return {
    retry: false as const,
    mutationFn: (input: OperationInput<K>) => privateOperation(session, generation, operation, input),
  }
}

const invalidations = {
  task: ['get_task', 'list_project_tasks', 'get_project', 'get_project_progress', 'list_project_workload', 'get_dashboard_summary'],
  expense: ['list_project_expenses', 'get_project_budget', 'get_project', 'get_dashboard_summary'],
} as const satisfies Record<string, ReadOperation[]>

export async function invalidateAfterWrite(client: QueryClient, generation: number, entity: keyof typeof invalidations) {
  await Promise.all(invalidations[entity].map((operation) => client.invalidateQueries({
    queryKey: namespace(generation, operation),
  })))
}
