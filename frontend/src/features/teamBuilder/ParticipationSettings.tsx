import { useMutation, useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { ApiError } from '../../api/http'
import { privateMutation, privateQuery } from '../../api/queries'
import type { Session } from '../../auth/session'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert, Card } from '../../components/ui/surfaces'

type Props = { session: Session; generation: number }
type Action = 'preferences' | 'grant' | 'withdraw'
const consentVersion = 1

export function ParticipationSettings({ session, generation }: Props) {
  const profile = useQuery(privateQuery(session, generation, 'get_recommendation_profile', {}))
  const preferences = useMutation(privateMutation(session, generation, 'update_recommendation_preferences'))
  const grant = useMutation(privateMutation(session, generation, 'grant_recommendation_consent'))
  const withdraw = useMutation(privateMutation(session, generation, 'withdraw_recommendation_consent'))
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [confirmed, setConfirmed] = useState(false)
  const [pending, setPending] = useState<Action | null>(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  async function submit(action: Action) {
    if (!profile.data || pending) return
    setPending(action)
    setError('')
    setMessage('')
    let written = false
    try {
      if (action === 'preferences') {
        const hours = draft.hours ?? profile.data.availability_hours ?? ''
        const category = draft.category ?? profile.data.interest_category ?? ''
        const experience = draft.experience ?? String(profile.data.experience_count ?? '')
        if ((hours && !/^(0|[1-9][0-9]*)([.,][0-9]+)?$/.test(hours)) ||
          (experience && (!/^[0-9]+$/.test(experience) || Number(experience) > 2147483647))) {
          throw new ApiError('validation')
        }
        await preferences.mutateAsync({ body: {
          availability_hours: hours.replace(',', '.') || null,
          interest_category: category || null,
          experience_count: experience === '' ? null : Number(experience),
        } })
      } else if (action === 'grant') {
        setConfirmed(false)
        await grant.mutateAsync({ body: { version: consentVersion } })
      } else {
        await withdraw.mutateAsync({ body: {} })
      }
      written = true
      await profile.refetch({ throwOnError: true })
      if (action === 'preferences') setDraft({})
      setMessage(action === 'preferences' ? 'Tercihler kaydedildi.' : 'Katılım durumu güncellendi.')
    } catch (failure) {
      if (failure instanceof ApiError && failure.kind === 'cancelled') return
      if (written) {
        if (action === 'preferences') setDraft({})
        setError('İşlem kaydedildi ancak güncel durum okunamadı. Durumu yeniden yükleyin.')
      } else {
        setError(failure instanceof ApiError && failure.kind === 'validation'
          ? 'Tercih değerlerini kontrol edin.'
          : 'İşlem doğrulanamadı. Güncel durumu kontrol edip tekrar deneyin.')
        await profile.refetch()
      }
    } finally {
      setPending(null)
    }
  }

  const current = profile.data
  const submitPreferences = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    void submit('preferences')
  }

  return <div id="recommendation-participation"><Card>
    <h2>Ekip önerilerine katılım</h2>
    <p>Katıldığınızda uygun projelerin yetkili liderleri adınızı, uyumluluk puanınızı ve eşleşen becerilerinizi
      önerilerde görebilir. Tercihleriniz puanlamada kullanılır. Önerilerde yer almak, bir projeye katılmayı kabul etmek değildir.</p>
    <p>Rızanızı geri çekince sonraki önerilerde görünmezsiniz. Geri çekme önceki görüntülemeleri ve mevcut proje üyeliklerini kaldırmaz.</p>
    {profile.isPending && <p role="status">Katılım durumu yükleniyor.</p>}
    {profile.isError && <>
      <Alert>Güncel katılım durumu alınamadı.</Alert>
      <Button variant="outline" pending={profile.isFetching} onClick={() => void profile.refetch()}>Yeniden yükle</Button>
    </>}
    {current && !profile.isError && <>
      <p><strong>Katılım durumu:</strong> {current.participating ? 'Katılıyorsunuz' : 'Katılmıyorsunuz'}</p>
      <form onSubmit={submitPreferences}>
        <fieldset disabled={pending !== null}>
          <legend>Puanlama tercihleri</legend>
          <p>Alanları isteğe bağlı olarak doldurun. Tercihleri kaydetmek katılım durumunu değiştirmez.</p>
          <FormField id="recommendation-hours" label="Haftalık uygunluk (saat)">
            <Input id="recommendation-hours" inputMode="decimal" maxLength={64}
              value={draft.hours ?? current.availability_hours ?? ''}
              onChange={(event) => setDraft({ ...draft, hours: event.target.value })} />
          </FormField>
          <FormField id="recommendation-interest" label="İlgi kategorisi">
            <Input id="recommendation-interest" maxLength={120}
              value={draft.category ?? current.interest_category ?? ''}
              onChange={(event) => setDraft({ ...draft, category: event.target.value })} />
          </FormField>
          <FormField id="recommendation-experience" label="Deneyim sayısı">
            <Input id="recommendation-experience" inputMode="numeric" maxLength={10}
              value={draft.experience ?? String(current.experience_count ?? '')}
              onChange={(event) => setDraft({ ...draft, experience: event.target.value })} />
          </FormField>
          <Button type="submit" variant="outline" pending={pending === 'preferences'}>Tercihleri kaydet</Button>
        </fieldset>
      </form>
      {current.participating
        ? <Button variant="destructive" disabled={pending !== null} pending={pending === 'withdraw'}
          onClick={() => void submit('withdraw')}>Rızayı geri çek</Button>
        : current.current_consent_version === consentVersion
          ? <div>
            <label><input type="checkbox" checked={confirmed} disabled={pending !== null}
              onChange={(event) => setConfirmed(event.target.checked)} /> Ekip önerilerinde görünmeye rıza veriyorum (sürüm 1).</label>
            <Button disabled={!confirmed || pending !== null} pending={pending === 'grant'}
              onClick={() => void submit('grant')}>{current.consent_withdrawn_at ? 'Yeniden rıza ver' : 'Rıza ver'}</Button>
          </div>
          : <Alert>Güncel rıza metni bu arayüzde kullanılamıyor.</Alert>}
    </>}
    {error && <Alert>{error}</Alert>}
    {message && <p role="status">{message}</p>}
  </Card></div>
}
