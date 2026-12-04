import { ApiError } from '../../api/http'
import { privateOperation } from '../../api/operations'
import { toOffsetTimestamp } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { PAGE_SIZE, pageNext, type WorkflowSession } from '../opportunities/data'
import { checkedMentorPage, checkedSessions, MENTOR_ZONE, type ManagedSession, type SessionWindow } from './data'

const istanbulClock = new Intl.DateTimeFormat('en-CA', {
  timeZone: MENTOR_ZONE, calendar: 'iso8601', numberingSystem: 'latn', hourCycle: 'h23',
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit',
})
export const FEEDBACK_LIMIT = 4000

function wallClock(instant: number) {
  const parts = Object.fromEntries(istanbulClock.formatToParts(instant).map(({ type, value }) => [type, value]))
  return parts.year.padStart(4, '0') + '-' + parts.month + '-' + parts.day
    + 'T' + parts.hour + ':' + parts.minute + ':' + parts.second
}

export function mentorDateInput(value: string) {
  const instant = Date.parse(value)
  return Number.isFinite(instant) ? wallClock(instant) : ''
}

export function mentorTimestamp(input: string) {
  if (!/^(?!0000)\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/.test(input)) return undefined
  const wall = input.length === 16 ? input + ':00' : input
  const anchor = Date.parse(wall + 'Z')
  if (!Number.isFinite(anchor) || new Date(anchor).toISOString().slice(0, 19) !== wall) return undefined

  // Round-trip candidate offsets around the local date to reject gaps and ambiguous times.
  const day = 86_400_000
  const matches = new Set<number>()
  for (const probe of [anchor - day, anchor, anchor + day]) {
    const offset = Date.parse(wallClock(probe) + 'Z') - probe
    const instant = anchor - offset
    if (Number.isFinite(instant) && wallClock(instant) === wall) matches.add(instant)
  }
  if (matches.size === 1) return toOffsetTimestamp(new Date([...matches][0]))
}

export type SessionPosition = { window: SessionWindow; offset: number }
type Lookup<T> = { kind: 'found'; item: T; offset: number } | { kind: 'missing' | 'limited' }
const MAX_LOOKUP_PAGES = 4

async function locate<T>(
  read: (offset: number) => Promise<{ items: T[]; has_more: boolean; next_offset?: number | null }>,
  matches: (item: T) => boolean, hint: number, signal?: AbortSignal,
): Promise<Lookup<T>> {
  const pages = new Map<number, Awaited<ReturnType<typeof read>>>()
  const load = async (offset: number) => {
    signal?.throwIfAborted()
    const page = pages.get(offset) ?? await read(offset)
    pages.set(offset, page)
    return page
  }
  if (hint > 0) {
    const item = (await load(hint)).items.find(matches)
    if (item) return { kind: 'found', item, offset: hint }
  }
  let offset = 0
  for (let attempt = 0; attempt < MAX_LOOKUP_PAGES; attempt++) {
    if (pages.size >= MAX_LOOKUP_PAGES && !pages.has(offset)) break
    const page = await load(offset)
    const item = page.items.find(matches)
    if (item) return { kind: 'found', item, offset }
    if (!page.has_more) return { kind: 'missing' }
    const next = pageNext(page, offset)
    if (next === undefined) break
    offset = next
  }
  return { kind: 'limited' }
}

export function findAssignment(auth: WorkflowSession, projectId: string, hint: number, signal?: AbortSignal) {
  return locate(async (offset) => checkedMentorPage(await privateOperation(
    auth.session, auth.generation, 'list_mentor_assigned_projects', { query: { limit: PAGE_SIZE, offset } }, signal,
  ), offset), (project) => project.project_id === projectId, hint, signal)
}

export function isTarget(session: ManagedSession, projectId: string, sessionId: string) {
  return session.project_id === projectId && session.id === sessionId
}

export async function findSession(auth: WorkflowSession, projectId: string, sessionId: string, position: SessionPosition) {
  const read = async (window: SessionWindow, offset: number) => checkedSessions(await privateOperation(
    auth.session, auth.generation, 'list_managed_mentor_sessions', { query: { limit: PAGE_SIZE, offset, window } },
  ), offset, String(auth.identity.id), window)
  const matches = (item: ManagedSession) => isTarget(item, projectId, sessionId)
  if (position.window === 'upcoming') {
    const item = (await read('upcoming', position.offset)).items.find(matches)
    if (item) return { kind: 'found' as const, item, offset: position.offset }
  }
  return locate((offset) => read('all', offset), matches, position.window === 'all' ? position.offset : 0)
}

type CommandContext = { assignmentOffset: number }
export type ScheduleIntent = CommandContext & { kind: 'schedule'; projectId: string; title: string }
export type ChangeIntent = CommandContext & {
  kind: 'reschedule' | 'complete' | 'cancel'; session: ManagedSession; position: SessionPosition
}
export type Intent = ScheduleIntent | ChangeIntent
export type Draft = { scheduledAt?: string; feedback: string | null }
export type Receipt = { projectId: string; id: string; version: string }

export function targetProject(intent: Intent) {
  return intent.kind === 'schedule' ? intent.projectId : intent.session.project_id
}

export async function writeSession(auth: WorkflowSession, intent: Intent, draft: Draft): Promise<Receipt> {
  const { session, generation } = auth
  const projectId = targetProject(intent)
  const project = { project_id: projectId }

  const schedule = () => {
    if (!draft.scheduledAt) throw new ApiError('validation')
    return { scheduled_at: draft.scheduledAt }
  }
  // Each invocation sends a single command through the authenticated client.
  if (intent.kind === 'schedule') {
    const { session_id, session_version } = await privateOperation(session, generation, 'schedule_mentor_session', {
      path: project, body: schedule(),
    })
    if (!parseId(session_id) || !parseId(session_version)) throw new ApiError('invalid_response')
    return { projectId, id: session_id, version: session_version }
  }

  const path = { ...project, session_id: intent.session.id }
  const expected = { expected_version: intent.session.session_version }
  const result = intent.kind === 'reschedule' ? await privateOperation(session, generation, 'reschedule_mentor_session', {
    path, body: { ...expected, ...schedule() },
  }) : intent.kind === 'complete' ? await privateOperation(session, generation, 'complete_mentor_session', {
    path, body: { ...expected, feedback: draft.feedback },
  }) : await privateOperation(session, generation, 'cancel_mentor_session', { path, body: expected })
  if (!parseId(result.session_version)) throw new ApiError('invalid_response')
  return { projectId, id: intent.session.id, version: result.session_version }
}
