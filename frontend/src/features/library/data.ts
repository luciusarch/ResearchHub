import type { ApiSchemas } from '../../api/generated'
import { ApiError } from '../../api/http'
import { parseId } from '../../utils/identifier'
import { PAGE_SIZE, workflowRead, type WorkflowSession } from '../opportunities/data'

export type Resource = ApiSchemas['VersionedResource']
export type LibraryPage = ApiSchemas['LibraryPage']

export function checkedLibraryPage(page: LibraryPage, offset: number): LibraryPage {
  const next = page.next_offset
  if (page.items.length > PAGE_SIZE || new Set(page.items.map((item) => item.id)).size !== page.items.length
    || page.items.some((item) => !parseId(item.edit_version))
    || (next != null && (!page.has_more || next <= offset || next > 10_000))) {
    throw new ApiError('invalid_response')
  }
  return page
}

export function libraryRead(auth: WorkflowSession, id: string, offset: number, q?: string) {
  const read = workflowRead(auth, 'list_library_resources', {
    path: { project_id: id }, query: { limit: PAGE_SIZE, offset, q },
  })
  return {
    ...read,
    staleTime: 30_000,
    select: (result: { kind: 'ready'; value: LibraryPage } | { kind: 'denied' | 'missing' | 'unavailable' }) => result.kind === 'ready'
      ? { kind: 'ready' as const, value: checkedLibraryPage(result.value, offset) } : result,
  }
}
