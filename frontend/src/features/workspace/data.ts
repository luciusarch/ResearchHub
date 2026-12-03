import { useEffect, useRef, useState } from 'react'
import type { ApiSchemas } from '../../api/generated'
import { ApiError } from '../../api/http'
import { toOffsetTimestamp } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import type { WorkflowSession } from '../opportunities/data'

export type Project = ApiSchemas['Project']
export type Task = ApiSchemas['Task']
export type TaskStatus = Task['status']
export type Member = ApiSchemas['Member']

export const projectLabels = { planning: 'Planlanıyor', active: 'Aktif', completed: 'Tamamlandı', archived: 'Arşivlendi' } as const
export const taskLabels = {
  todo: 'Yapılacak', in_progress: 'Devam ediyor', review: 'İncelemede', done: 'Tamamlandı', cancelled: 'İptal edildi', archived: 'Arşivlendi',
} as const
export const priorityLabels = { low: 'Düşük', normal: 'Normal', high: 'Yüksek' } as const
export const activeColumns = ['todo', 'in_progress', 'review', 'done'] as const
export const historicColumns = ['cancelled', 'archived'] as const
export const TEAM_PAGE = 25

export function localTimestamp(value: string) {
  const pieces = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(value)
  if (!pieces) return undefined
  const [, year, month, day, hour, minute, seconds = '0'] = pieces
  const date = new Date(value)
  if (date.getFullYear() !== Number(year) || date.getMonth() + 1 !== Number(month) || date.getDate() !== Number(day)
    || date.getHours() !== Number(hour) || date.getMinutes() !== Number(minute) || date.getSeconds() !== Number(seconds)) return undefined
  return toOffsetTimestamp(date)
}

export function creationBody(fields: FormData, linkedId?: string): ApiSchemas['CreateProject'] | undefined {
  const title = String(fields.get('title') ?? '').trim()
  const summary = String(fields.get('summary') ?? '').trim()
  const starts = localTimestamp(String(fields.get('starts') ?? ''))
  const target = String(fields.get('target') ?? '')
  const ends = target ? localTimestamp(target) : undefined
  if (!title || title.length > 256 || !summary || summary.length > 4000 || /\x00/.test(title + summary)
    || !starts || (target && (!ends || ends < starts))) return undefined
  const common = { title, summary, starts_at: starts, ...(ends ? { target_end_at: ends } : {}) }
  if (fields.get('kind') === 'linked') return parseId(linkedId) ? { ...common, opportunity_id: linkedId } : undefined
  const capacity = String(fields.get('capacity') ?? '')
  if (!/^[1-9][0-9]{0,9}$/.test(capacity) || Number(capacity) > 2147483647) return undefined
  return { ...common, independent_team_limit: Number(capacity) }
}

const transitions: Record<TaskStatus, readonly TaskStatus[]> = {
  todo: ['in_progress', 'review', 'done', 'cancelled', 'archived'],
  in_progress: ['todo', 'review', 'done', 'cancelled', 'archived'],
  review: ['todo', 'in_progress', 'done', 'cancelled', 'archived'],
  done: ['todo', 'in_progress', 'review', 'archived'],
  cancelled: ['archived'],
  archived: [],
}
export function taskOptions(projectStatus: Project['status'], task: Task, actor: string, role?: Member['member_role']) {
  if (projectStatus !== 'active') return []
  if (role === 'leader') return transitions[task.status]
  if (role !== 'member' || task.assignee_id !== actor) return []
  return transitions[task.status].filter((to) => to !== 'cancelled' && to !== 'archived')
}

export function writeFailure(error: unknown) {
  if (error instanceof ApiError) {
    if (error.kind === 'conflict') return 'conflict'
    if (error.kind === 'forbidden' || error.kind === 'missing') return 'denied'
    if (error.kind === 'validation' || error.kind === 'throttled') return 'validation'
  }
  return 'uncertain'
}

export function useWriteGuard(auth: WorkflowSession) {
  const [busy, setBusy] = useState(false)
  const inFlight = useRef(false)
  const mounted = useRef(false)
  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  function current() {
    const state = auth.session.snapshot()
    return mounted.current && state.phase === 'authenticated' && state.generation === auth.generation
  }
  async function run(action: (current: () => boolean) => Promise<void>) {
    if (inFlight.current || !current()) return
    inFlight.current = true
    setBusy(true)
    try { await action(current) } finally {
      inFlight.current = false
      if (current()) setBusy(false)
    }
  }
  return { busy, run }
}

export type WriteGuard = ReturnType<typeof useWriteGuard>
