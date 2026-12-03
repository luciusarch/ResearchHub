import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/http'
import { privateOperation } from '../../api/operations'
import { invalidateAfterWrite, privateMutation } from '../../api/queries'
import { Button } from '../../components/ui/controls'
import { Alert } from '../../components/ui/surfaces'
import { formatDate, formatMoney, minorUnits } from '../../utils/format'
import { pageNext, type WorkflowSession } from '../opportunities/data'
import { useWriteGuard } from '../workspace/data'
import { decimalFromMinorUnits, expenseLabels, expensePageSize, verifiedExpenses, type Budget, type Expense } from './data'

type Snapshot = { budget: Budget; rows?: Expense[] }
type Intent = { expense: Expense; budget: Budget }
type Notice =
  | { kind: 'success'; balance: string; currency: string; observed?: Expense }
  | { kind: 'uncertain' | 'observed'; target: string; observed?: Expense }
  | { kind: 'conflict'; observed?: Expense }
  | { kind: 'denied' | 'invalid' | 'changed' }

async function findApproved(auth: WorkflowSession, budget: Budget, id: string, current: () => boolean) {
  let offset = 0
  for (let count = 0; count < 3 && current(); count++) {
    const page = verifiedExpenses(await privateOperation(auth.session, auth.generation, 'list_project_expenses', {
      path: { project_id: budget.project_id }, query: { limit: expensePageSize, offset, status: 'approved' },
    }), budget, 'approved')
    const match = page.items.find((row) => row.id === id)
    if (match) return match
    const next = pageNext(page, offset)
    if (next === undefined) return
    offset = next
  }
}

export function useExpenseApproval(auth: WorkflowSession, projectId: string, reload: () => Promise<Snapshot | undefined>,
  ownership: () => Promise<boolean>) {
  const client = useQueryClient()
  const guard = useWriteGuard(auth)
  const mutation = useMutation(privateMutation(auth.session, auth.generation, 'approve_expense'))
  const [intent, setIntent] = useState<Intent>()
  const [notice, setNotice] = useState<Notice>()
  const origin = useRef<HTMLButtonElement>(null)
  const recordsHeading = useRef<HTMLHeadingElement>(null)
  const resultHeading = useRef<HTMLHeadingElement>(null)

  function restoreFocus() {
    requestAnimationFrame(() => {
      if (origin.current?.isConnected && !origin.current.disabled) origin.current.focus()
      else recordsHeading.current?.focus()
    })
  }

  function prepare(target: Expense, source: HTMLButtonElement) {
    void guard.run(async (current) => {
      origin.current = source
      setNotice(undefined)
      const [fresh, owns] = await Promise.all([reload(), ownership()])
      if (!current()) return
      const row = fresh?.rows?.find((item) => item.id === target.id && item.status === 'pending')
      if (fresh && owns && row) setIntent({ expense: row, budget: fresh.budget })
      else { setNotice({ kind: 'changed' }); restoreFocus() }
    })
  }

  function cancel() {
    setIntent(undefined)
    restoreFocus()
  }

  async function reread(target: string, current: () => boolean) {
    const pendingInvalidation = invalidateAfterWrite(client, auth.generation, 'expense', projectId)
    const fresh = await reload()
    await pendingInvalidation
    if (!fresh || !current()) return
    const row = fresh.rows?.find((item) => item.id === target)
    if (row?.status === 'approved') return row
    const approved = await findApproved(auth, fresh.budget, target, current).catch(() => undefined)
    return approved ?? row
  }

  function submit() {
    if (!intent) return
    const { expense } = intent
    void guard.run(async (current) => {
      let outcome: Notice
      try {
        const result = await mutation.mutateAsync({ path: { expense_id: expense.id }, body: {} })
        if (result.expense_status !== 'approved' || minorUnits(result.remaining_amount) === undefined) {
          throw new ApiError('invalid_response')
        }
        outcome = { kind: 'success', balance: result.remaining_amount, currency: expense.currency }
      } catch (error) {
        const kind = error instanceof ApiError ? error.kind : undefined
        outcome = kind === 'conflict' ? { kind: 'conflict' }
          : kind === 'forbidden' || kind === 'missing' ? { kind: 'denied' }
          : kind === 'validation' || kind === 'throttled' ? { kind: 'invalid' }
          : { kind: 'uncertain', target: expense.id }
      }
      if (!current()) return
      setIntent(undefined)
      setNotice(outcome)
      requestAnimationFrame(() => resultHeading.current?.focus())
      if (outcome.kind === 'denied') {
        void invalidateAfterWrite(client, auth.generation, 'expense', projectId)
        void ownership()
        return
      }
      if (outcome.kind === 'success' || outcome.kind === 'conflict') {
        const observed = await reread(expense.id, current)
        if (current()) setNotice({ ...outcome, observed })
      }
    })
  }

  function reconcile() {
    if (notice?.kind !== 'uncertain') return
    const { target } = notice
    void guard.run(async (current) => {
      const observed = await reread(target, current)
      if (!current()) return
      setNotice({ kind: observed?.status === 'approved' ? 'observed' : 'uncertain', target, observed })
      requestAnimationFrame(() => resultHeading.current?.focus())
    })
  }

  return { guard, intent, notice, prepare, cancel, submit, reconcile, recordsHeading, resultHeading,
    clearDenied: () => { if (notice?.kind === 'denied') setNotice(undefined) } }
}

export function ApprovalConfirmation({ intent, title, busy, valid, submit, cancel }: {
  intent: Intent; title: string; busy: boolean; valid: boolean; submit: () => void; cancel: () => void
}) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => { heading.current?.focus() }, [])
  const { expense, budget } = intent
  const difference = minorUnits(budget.remaining_amount)! - minorUnits(expense.amount)!
  return <section className="workflow-confirm budget-confirm" aria-labelledby="approve-expense-heading">
    <h2 ref={heading} tabIndex={-1} id="approve-expense-heading">Gider onayını doğrula</h2>
    <dl className="workflow-meta">
      <div><dt>Proje</dt><dd>{title}</dd></div>
      <div><dt>Gider</dt><dd>#{expense.id} · {expense.category}</dd></div>
      <div><dt>Tutar</dt><dd>{formatMoney(expense.amount, expense.currency)} ({expense.currency})</dd></div>
      <div><dt>Son okunan kalan bütçe</dt><dd>{formatMoney(budget.remaining_amount, expense.currency)}</dd></div>
      <div><dt>Tahmini kalan bütçe</dt><dd>{formatMoney(decimalFromMinorUnits(difference), expense.currency)}</dd></div>
    </dl>
    {difference < 0n && <p>Bu gider son okunan bakiyeyi aşıyor.</p>}
    <p>PostgreSQL son bakiyeyi, yetkiyi ve kendi talebini onaylama yasağını işlem sırasında denetler.</p>
    <div className="workflow-actions">
      <Button onClick={submit} pending={busy} disabled={!valid}>Gideri onayla</Button>
      <Button variant="outline" onClick={cancel} disabled={busy}>Vazgeç</Button>
    </div>
  </section>
}

export function ApprovalOutcome({ flow, budget }: { flow: ReturnType<typeof useExpenseApproval>; budget?: Budget }) {
  const { notice, guard, resultHeading } = flow
  if (!notice) return null
  const known = notice.kind === 'success' || notice.kind === 'observed'
  const observed = 'observed' in notice ? notice.observed : undefined
  const message = {
    success: 'Gider onayı kaydedildi.',
    observed: 'Yetkili kayıtta gider onaylandı olarak görünüyor. Bu isteğin sonucu kesinleştirilemedi.',
    uncertain: 'Onay sonucu doğrulanamadı. Tekrar işlem yapmadan önce gider ve bütçe bilgilerini yenileyin.',
    denied: 'Bu gideri onaylama yetkisi doğrulanamadı.',
    conflict: 'Gider mevcut durum nedeniyle onaylanamadı.',
    invalid: 'Onay isteği doğrulanamadı.',
    changed: 'Onay hazırlanmadan önce güncel gider, bütçe veya sahiplik doğrulanamadı.',
  }[notice.kind]
  return <Alert tone={known ? 'info' : 'danger'}>
    <h2 className="budget-result-heading" ref={resultHeading} tabIndex={-1}>{message}</h2>
    {budget && notice.kind === 'success' && notice.currency === budget.currency &&
      <p>İşlem anındaki kalan bütçe {formatMoney(notice.balance, notice.currency)}.</p>}
    {budget && observed && <p>Güncel gider durumu {expenseLabels[observed.status]}.
      {observed.decided_at && <> Karar {formatDate(observed.decided_at, true)}.</>}</p>}
    {notice.kind === 'success' && !observed && !guard.busy && <p>Güncel gider ayrıntısı henüz doğrulanamadı.</p>}
    {notice.kind === 'uncertain' && <Button variant="outline" pending={guard.busy} onClick={flow.reconcile}>Gider ve bütçe kayıtlarını kontrol et</Button>}
  </Alert>
}
