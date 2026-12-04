import type { ApiSchemas } from '../../api/generated'
import { ApiError } from '../../api/http'
import { parseId } from '../../utils/identifier'
import { PAGE_SIZE } from '../opportunities/data'

export type AssignedProject = ApiSchemas['AssignedMentorProject']
export type ManagedSession = ApiSchemas['ManagedMentorSession']
export type SessionWindow = 'all' | 'upcoming'

export const MENTOR_ZONE = 'Europe/Istanbul'
const dateTime = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeStyle: 'short', timeZone: MENTOR_ZONE })
const timestamp = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/

export const sessionLabels = {
  scheduled: 'Planlandı', completed: 'Tamamlandı', cancelled: 'İptal edildi',
} as const

export function formatMentorTime(value: string) {
  const instant = timestamp.test(value) ? Date.parse(value) : NaN
  return Number.isFinite(instant) ? dateTime.format(instant) : '—'
}

export function checkedMentorPage<T extends { items: unknown[]; has_more: boolean; next_offset?: number | null }>(
  page: T, offset: number,
): T {
  const next = page.next_offset
  if (page.items.length > PAGE_SIZE || (next != null && (!page.has_more || next <= offset || next > 10_000))) {
    throw new ApiError('invalid_response')
  }
  return page
}

export function checkedSessions<T extends { items: ManagedSession[]; has_more: boolean; next_offset?: number | null }>(
  page: T, offset: number, advisorId: string, window: SessionWindow,
): T {
  if (page.items.some((item) => item.advisor_id !== advisorId || !parseId(item.session_version)
    || !timestamp.test(item.scheduled_at) || !Number.isFinite(Date.parse(item.scheduled_at))
    || (window === 'upcoming' && item.status !== 'scheduled'))) {
    throw new ApiError('invalid_response')
  }
  return checkedMentorPage(page, offset)
}
