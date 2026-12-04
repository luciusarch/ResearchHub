import { useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { ApiError } from '../../api/http'
import { privateOperation } from '../../api/operations'
import { invalidateAnalytics } from '../../api/queries'
import { privateScope } from '../../app/queryClient'
import { PAGE_SIZE, type WorkflowSession } from '../opportunities/data'
import { useWriteGuard, writeFailure } from '../workspace/data'
import { findAssignment, findSession, isTarget, targetProject, writeSession,
  type ChangeIntent, type Draft, type Intent, type Receipt, type SessionPosition } from './commands'
import { checkedMentorPage, type ManagedSession } from './data'

type ManagedPage = { items: ManagedSession[] }
type ReadBack = 'checking' | 'visible' | 'outside' | 'unlocated' | 'changed' | 'unavailable'
type Saved = Receipt & { state: ReadBack; refreshFailed?: boolean }
type Review = { latest?: ManagedSession }
type ReadScope = {
  position: SessionPosition
  reloadSessions: () => Promise<ManagedPage | undefined>
  reloadWorkload: () => Promise<boolean>
  loseProject: (projectId: string) => void
}

class ScopeLost extends Error {}

export function useMentorWrites(auth: WorkflowSession, scope: ReadScope) {
  const client = useQueryClient()
  const guard = useWriteGuard(auth)
  const trigger = useRef<HTMLButtonElement>(null)
  const revoked = useRef<string>(undefined)
  const [intent, setIntent] = useState<Intent>()
  const [issue, setIssue] = useState<string>()
  const [review, setReview] = useState<Review>()
  const [uncertain, setUncertain] = useState<string>()
  const [saved, setSaved] = useState<Saved>()
  const [scopeNotice, setScopeNotice] = useState(false)

  function open(source: HTMLButtonElement, target: Intent) {
    revoked.current = undefined
    trigger.current = source
    setIssue(undefined)
    setReview(undefined)
    setUncertain(undefined)
    setSaved(undefined)
    setScopeNotice(false)
    setIntent(target)
  }
  function close() {
    if (!guard.busy) setIntent(undefined)
  }
  function revoke(projectId: string) {
    revoked.current = projectId
    setIntent(undefined)
    setScopeNotice(true)
    scope.loseProject(projectId)
  }

  function keys(projectId: string) {
    const base = [...privateScope, auth.generation]
    return [
      [...base, 'list_managed_mentor_sessions'],
      [...base, 'list_mentor_workload'],
      [...base, 'list_completed_mentor_feedback', { path: { project_id: projectId } }],
    ]
  }

  async function reread(projectId: string, current: () => boolean) {
    const filters = keys(projectId)
    await Promise.all(filters.map((queryKey) => client.cancelQueries({ queryKey })))
    if (!current()) return undefined
    await Promise.all(filters.map((queryKey) => client.invalidateQueries({ queryKey, refetchType: 'none' })))
    if (!current()) return undefined
    const [sessions, workload, feedback] = await Promise.allSettled([
      scope.reloadSessions(), scope.reloadWorkload(),
      privateOperation(auth.session, auth.generation, 'list_completed_mentor_feedback', {
        path: { project_id: projectId }, query: { limit: PAGE_SIZE, offset: 0 },
      }).then((page) => checkedMentorPage(page, 0)),
    ])
    return {
      page: sessions.status === 'fulfilled' ? sessions.value : undefined,
      failed: sessions.status === 'rejected' || !sessions.value
        || workload.status === 'rejected' || !workload.value || feedback.status === 'rejected',
    }
  }

  async function readSaved(receipt: Receipt, current: () => boolean) {
    const result = await reread(receipt.projectId, current)
    if (!current()) return
    let state: ReadBack = 'unavailable'
    if (result?.page) {
      const shown = result.page.items.find((row) => isTarget(row, receipt.projectId, receipt.id))
      if (shown) state = shown.session_version === receipt.version ? 'visible' : 'changed'
      else {
        try {
          const match = await findSession(auth, receipt.projectId, receipt.id, scope.position)
          state = match.kind !== 'found' ? 'unlocated' : match.item.session_version === receipt.version ? 'outside' : 'changed'
        } catch (error) {
          if (current() && writeFailure(error) === 'denied') revoke(receipt.projectId)
        }
      }
    }
    if (current()) setSaved({ ...receipt, state, refreshFailed: result?.failed })
  }

  async function preflight(target: Intent, current: () => boolean) {
    const projectId = targetProject(target)
    const assignment = await findAssignment(auth, projectId, target.assignmentOffset)
    if (!current()) return false
    if (assignment.kind === 'missing') throw new ScopeLost()
    if (assignment.kind === 'limited') throw new ApiError('invalid_response')
    return true
  }

  async function latestSession(target: ChangeIntent) {
    const result = await findSession(auth, target.session.project_id, target.session.id, target.position)
    if (result.kind === 'missing') throw new ScopeLost()
    return result.kind === 'found' ? result.item : undefined
  }

  async function readReview(target: ChangeIntent, current: () => boolean) {
    try {
      if (!await preflight(target, current)) return
      const latest = await latestSession(target)
      if (current()) setReview({ latest })
    } catch (error) {
      if (current() && (error instanceof ScopeLost || writeFailure(error) === 'denied')) revoke(targetProject(target))
    }
  }

  function submit(draft: Draft) {
    if (!intent || uncertain || review) return
    const target = intent
    const projectId = targetProject(target)
    void guard.run(async (current) => {
      const canContinue = () => current() && revoked.current !== projectId
      setIssue(undefined)
      try {
        if (!await preflight(target, canContinue)) return
        if (target.kind !== 'schedule') {
          const latest = await latestSession(target)
          if (!canContinue()) return
          if (!latest) throw new ApiError('invalid_response')
          if (latest.status !== 'scheduled' || latest.session_version !== target.session.session_version) {
            setReview({ latest })
            return
          }
        }
      } catch (error) {
        if (!canContinue()) return
        if (error instanceof ScopeLost || writeFailure(error) === 'denied') revoke(projectId)
        else setIssue('Güncel atama veya görüşme doğrulanamadı. Daha sonra yeniden kontrol edin.')
        return
      }

      let receipt: Receipt
      try {
        receipt = await writeSession(auth, target, draft)
      } catch (error) {
        if (!canContinue()) return
        const failure = writeFailure(error)
        if (failure === 'denied') revoke(projectId)
        else if (failure === 'conflict' && target.kind !== 'schedule') {
          setReview({})
          await readReview(target, canContinue)
        } else if (failure === 'validation' || failure === 'conflict') {
          setIssue('Sunucu görüşme bilgilerini kabul etmedi. Alanları kontrol edin.')
        } else {
          setUncertain('Görüşme yazımının sonucu doğrulanamadı. Sunucu kayıtlarını kontrol edin.')
        }
        return
      }

      if (!canContinue()) return
      setIntent(undefined)
      setSaved({ ...receipt, state: 'checking' })
      await Promise.all([readSaved(receipt, current), invalidateAnalytics(client, auth.generation)])
    })
  }

  function acceptReview() {
    if (intent && intent.kind !== 'schedule' && review?.latest?.status === 'scheduled' && !guard.busy) {
      setIntent({ ...intent, session: review.latest })
      setReview(undefined)
    }
  }

  function check() {
    void guard.run(async (current) => {
      if (saved) {
        setSaved({ ...saved, state: 'checking' })
        await readSaved(saved, current)
      } else if (intent && review && intent.kind !== 'schedule') {
        await readReview(intent, current)
      } else if (intent && uncertain) {
        const projectId = targetProject(intent)
        try {
          if (!await preflight(intent, current)) return
          const readBack = await reread(projectId, current)
          const observed = intent.kind !== 'schedule' ? await latestSession(intent) : undefined
          if (!current()) return
          const context = observed ? ' Güncel görüşme sürümü ' + observed.session_version + '.' : ''
          setUncertain((readBack?.failed
            ? 'Bazı sunucu kayıtları yenilenemedi. Yazımın sonucu hâlâ belirsiz.'
            : 'Sunucu kayıtları yenilendi. Bu yazımın sonucu hâlâ belirsiz.') + context)
        } catch (error) {
          if (!current()) return
          if (error instanceof ScopeLost || writeFailure(error) === 'denied') revoke(projectId)
          else setUncertain('Sunucu kayıtları doğrulanamadı. Yazımın sonucu hâlâ belirsiz.')
        }
      }
    })
  }

  return { intent, issue, review, uncertain, saved, scopeNotice, trigger, busy: guard.busy,
    open, close, revoke, submit, acceptReview, check }
}

export type MentorWriter = ReturnType<typeof useMentorWrites>
