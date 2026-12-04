import { useState } from 'react'
import { Modal } from '../../components/layout/Modal'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert } from '../../components/ui/surfaces'
import { FEEDBACK_LIMIT, isTarget, mentorDateInput, mentorTimestamp, type Intent } from './commands'
import { formatMentorTime, MENTOR_ZONE, sessionLabels, type ManagedSession } from './data'
import type { MentorWriter } from './useMentorWrites'

const labels = {
  schedule: 'Görüşme planla', reschedule: 'Yeniden planla', complete: 'Tamamla', cancel: 'Görüşmeyi iptal et',
} as const

export function MentorEditor({ flow, intent, canWrite }: { flow: MentorWriter; intent: Intent; canWrite: boolean }) {
  const session = intent.kind === 'schedule' ? undefined : intent.session
  const label = labels[intent.kind]
  const editingTime = intent.kind === 'schedule' || intent.kind === 'reschedule'
  const [date, setDate] = useState(() => session ? mentorDateInput(session.scheduled_at) : '')
  const [feedback, setFeedback] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [error, setError] = useState<string>()
  const length = Array.from(feedback).length
  const latest = flow.review?.latest
  const confirmation = intent.kind === 'complete' ? 'Görüşmeyi tamamlamayı onaylıyorum.'
    : intent.kind === 'cancel' ? 'Görüşmeyi iptal etmeyi onaylıyorum.' : undefined
  const locked = !canWrite || !!flow.review || !!flow.uncertain

  return <Modal open label={label} onClose={flow.close} trigger={flow.trigger} className="mentor-editor">
    <form className="workflow-card" noValidate onSubmit={(event) => {
      event.preventDefault()
      if (locked || flow.busy || (confirmation && !confirmed)) return
      const scheduledAt = editingTime ? mentorTimestamp(date) : undefined
      if (editingTime && !scheduledAt) {
        setError('Europe/Istanbul saat diliminde geçerli ve tek anlamlı bir tarih ve saat girin.')
        return
      }
      if (intent.kind === 'complete' && (length > FEEDBACK_LIMIT || /\x00/.test(feedback))) {
        setError('Geri bildirim en çok 4000 karakter olabilir ve NUL karakteri içeremez.')
        return
      }
      setError(undefined)
      flow.submit({ scheduledAt, feedback: feedback || null })
    }}>
      <h2>{label}</h2>
      {intent.kind === 'schedule' ? <p>{intent.title}</p> : <p>Görüşme #{intent.session.id}</p>}
      {flow.issue && <Alert>{flow.issue}</Alert>}
      {flow.uncertain && <Alert>{flow.uncertain}</Alert>}
      {!canWrite && !flow.busy && <Alert>Güncel yazma kapsamı doğrulanana kadar kaydedemezsiniz.</Alert>}
      {flow.review && <section className="workflow-confirm" aria-label="Güncel görüşme">
        <h3>Görüşme değişti</h3>
        <p>Taslağınız duruyor. Devam etmeden önce sunucudaki güncel görüşmeyi inceleyin.</p>
        {latest ? <>
          <p>{sessionLabels[latest.status]} · {formatMentorTime(latest.scheduled_at)} · Sürüm {latest.session_version}</p>
          {latest.status === 'scheduled'
            ? <Button variant="outline" disabled={!canWrite || flow.busy} onClick={() => {
              setConfirmed(false)
              flow.acceptReview()
            }}>Güncel sürümü inceledim</Button>
            : <p>Görüşme son duruma geçti. Bu görüşmede yeni işlem yapılamaz.</p>}
        </> : <p>Güncel görüşme henüz doğrulanamadı.</p>}
      </section>}
      {editingTime && <FormField id="mentor-scheduled-at" label="Tarih ve saat" error={error}>
        <Input id="mentor-scheduled-at" type="datetime-local" value={date} step={1} required disabled={flow.busy || !!flow.uncertain}
          aria-describedby={error ? 'mentor-timezone mentor-scheduled-at-error' : 'mentor-timezone'} aria-invalid={!!error || undefined}
          onChange={(event) => { setDate(event.currentTarget.value); setError(undefined) }} />
        <p id="mentor-timezone">Saat dilimi {MENTOR_ZONE}</p>
      </FormField>}
      {intent.kind === 'complete' && <FormField id="mentor-feedback" label="Geri bildirim (isteğe bağlı)" error={error}>
        <textarea id="mentor-feedback" className="input" rows={5} value={feedback} disabled={flow.busy || !!flow.uncertain}
          aria-describedby={error ? 'mentor-feedback-help mentor-feedback-error' : 'mentor-feedback-help'} aria-invalid={!!error || undefined}
          onChange={(event) => { setFeedback(event.currentTarget.value); setError(undefined) }} />
        <p id="mentor-feedback-help">Görüşme tamamlandığında yetkili proje katılımcıları geri bildirimi görebilir.</p>
        <p>{length} / {FEEDBACK_LIMIT} karakter</p>
      </FormField>}
      {confirmation && <label className="mentor-confirmation">
        <input type="checkbox" checked={confirmed} disabled={locked || flow.busy}
          onChange={(event) => setConfirmed(event.currentTarget.checked)} /> {confirmation}
      </label>}
      <div className="workflow-actions">
        <Button type="submit" variant={intent.kind === 'cancel' ? 'destructive' : 'primary'}
          disabled={locked || (!!confirmation && !confirmed)} pending={flow.busy}>{label}</Button>
        <Button variant="outline" disabled={flow.busy} onClick={flow.close}>Vazgeç</Button>
        {(flow.uncertain || flow.review) && <Button variant="outline" disabled={flow.busy}
          onClick={flow.check}>Sunucu kayıtlarını kontrol et</Button>}
      </div>
    </form>
  </Modal>
}

export function MentorSaveNotice({ flow, rows, showAll }: {
  flow: MentorWriter; rows?: ManagedSession[]; showAll: () => void
}) {
  if (!flow.saved) return null
  const saved = flow.saved
  const observed = rows?.find((item) => isTarget(item, saved.projectId, saved.id))
  const state = (saved.state === 'outside' || saved.state === 'unlocated') && observed
    ? observed.session_version === saved.version ? 'visible' : 'changed' : saved.state
  const descriptions = {
    checking: 'Sunucu kayıtları yenileniyor.',
    visible: 'Görüşme ve kaydedilen sürüm sunucu listesinden doğrulandı.',
    outside: 'Kaydedilen sürüm sunucuda doğrulandı. Görüşme bu aralık veya sayfada görünmüyor.',
    unlocated: 'Görüşme taranan sayfalarda bulunamadı. Kaydedilen sürüm listeden doğrulanamadı.',
    changed: 'Görüşme sunucu listesinde farklı bir sürümle görünüyor.',
    unavailable: 'Görüşme listesi yenilenemedi.',
  } as const
  return <Alert tone="info">
    <strong>Sunucu görüşme yazımını onayladı.</strong> <span>{descriptions[state]}</span>
    {saved.refreshFailed && <span> Sunucu kayıtlarından bazıları yenilenemedi.</span>}
    {(state === 'outside' || state === 'unlocated') && <Button variant="outline" disabled={flow.busy}
      onClick={showAll}>Tüm görüşmeleri göster</Button>}
    {(saved.refreshFailed || state === 'unavailable' || state === 'unlocated') && <Button variant="outline" disabled={flow.busy}
      onClick={flow.check}>Sunucu kayıtlarını yeniden kontrol et</Button>}
  </Alert>
}
