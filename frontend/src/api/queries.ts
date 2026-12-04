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

const analyticsOperations = ['get_analytics_summary', 'list_analytics_projects'] as const

export function invalidateAnalytics(client: QueryClient, generation: number) {
  return Promise.all(analyticsOperations.map((operation) =>
    client.invalidateQueries({ queryKey: namespace(generation, operation) })))
}

const invalidations = {
  task: ['get_task', 'list_project_tasks', 'get_project', 'get_project_progress', 'list_project_workload', 'get_dashboard_summary'],
  expense: ['list_project_expenses', 'get_project_budget', 'get_project', 'get_dashboard_summary'],
} as const satisfies Record<string, ReadOperation[]>

export async function invalidateAfterWrite(client: QueryClient, generation: number, entity: keyof typeof invalidations, projectId?: string) {
  const keys = invalidations[entity].map((operation) => client.invalidateQueries({
    queryKey: projectId && operation !== 'get_dashboard_summary' && operation !== 'get_task'
      ? [...namespace(generation, operation), { path: { project_id: projectId } }]
      : namespace(generation, operation),
  }))
  await Promise.all([...keys, invalidateAnalytics(client, generation)])
}

export async function invalidateApplication(client: QueryClient, generation: number, projectId: string, applicationId: string) {
  const projectMatch = { path: { project_id: projectId } }
  const applicationMatch = { path: { application_id: applicationId } }
  const entries = [
    client.invalidateQueries({ queryKey: namespace(generation, 'list_applications'), predicate: ({ queryKey }) => {
      const filter = queryKey[3] as OperationInput<'list_applications'> | undefined
      return !filter?.query?.project_id || filter.query.project_id === projectId
    } }),
    client.invalidateQueries({ queryKey: [...namespace(generation, 'get_application'), applicationMatch] }),
    client.invalidateQueries({ queryKey: [...namespace(generation, 'get_project'), projectMatch] }),
    client.invalidateQueries({ queryKey: [...namespace(generation, 'get_project_success'), projectMatch] }),
  ]
  await Promise.all([...entries, invalidateAnalytics(client, generation)])
}

export async function invalidateWorkspace(
  client: QueryClient, generation: number, change: 'create' | 'member' | 'task', projectId: string, taskId?: string,
) {
  const project = { path: { project_id: projectId } }
  const projectKey = (operation: ReadOperation) => [...namespace(generation, operation), project]
  const keys: unknown[][] = [projectKey('get_project')]
  if (change === 'create') keys.push([...namespace(generation, 'list_projects')])
  if (change !== 'member') {
    keys.push(projectKey('get_project_progress'), [...namespace(generation, 'get_dashboard_summary')])
  }
  if (change !== 'create') keys.push(projectKey('list_project_workload'))
  if (change === 'member') keys.push(projectKey('list_project_members'))
  if (change === 'task' && taskId) keys.push([...namespace(generation, 'get_task'), { path: { task_id: taskId } }])
  await Promise.all([
    invalidateAnalytics(client, generation),
    ...keys.map((queryKey) => client.invalidateQueries({ queryKey })),
    ...(change === 'task' ? [client.invalidateQueries({ queryKey: projectKey('list_project_tasks'), refetchType: 'none' })] : []),
  ])
}
