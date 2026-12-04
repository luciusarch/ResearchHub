import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { ApiError } from '../../api/http'
import { privateOperation } from '../../api/operations'
import { privateMutation, privateQuery } from '../../api/queries'
import { Modal } from '../../components/layout/Modal'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert } from '../../components/ui/surfaces'
import { parseId } from '../../utils/identifier'
import { PAGE_SIZE, pageNext, searchValue, type WorkflowSession } from '../opportunities/data'
import { useWriteGuard, writeFailure } from '../workspace/data'
import { checkedLibraryPage, type LibraryPage, type Resource } from './data'
import { validateDraft, type Draft, type FieldErrors, type ResourceFields } from './locators'

type Intent = { kind: 'create' } | { kind: 'edit'; resource: Resource }
type Review = { latest?: Resource }
type ReadBack = 'checking' | 'visible' | 'changed' | 'outside' | 'unavailable'
type Saved = { id: string; version: string; readBack: ReadBack }

export function useLibraryWrites(auth: WorkflowSession, projectId: string, reload: () => Promise<LibraryPage | undefined>) {
  const client = useQueryClient()
  const guard = useWriteGuard(auth)
  const create = useMutation(privateMutation(auth.session, auth.generation, 'create_research_resource'))
  const edit = useMutation(privateMutation(auth.session, auth.generation, 'edit_research_resource'))
  const trigger = useRef<HTMLButtonElement>(null)
  const path = { project_id: projectId }
  const [intent, setIntent] = useState<Intent>()
  const [saved, setSaved] = useState<Saved>()
  const [issue, setIssue] = useState<string>()
  const [blocked, setBlocked] = useState(false)
  const [uncertain, setUncertain] = useState(false)
  const [review, setReview] = useState<Review>()

  function open(source: HTMLButtonElement, resource?: Resource) {
    trigger.current = source
    setIntent(resource ? { kind: 'edit', resource } : { kind: 'create' })
    setSaved(undefined)
    setIssue(undefined)
    setBlocked(false)
    setUncertain(false)
    setReview(undefined)
  }

  function close() {
    if (!guard.busy) setIntent(undefined)
  }

  async function refreshSaved(result: Saved, current: () => boolean) {
    const page = await reload()
    if (!current()) return
    const resource = page?.items.find((item) => item.id === result.id)
    const readBack = !page ? 'unavailable' : !resource ? 'outside'
      : resource.edit_version === result.version ? 'visible' : 'changed'
    setSaved({ ...result, readBack })
  }

  async function refreshConflict(resource: Resource, current: () => boolean) {
    const page = await reload()
    if (!current()) return
    let latest = page?.items.find((item) => item.id === resource.id)
    if (page?.can_write && !latest) {
      // The record may have moved outside the current search. Only exact IDs establish a match.
      const q = searchValue(resource.doi ?? '', 120) ?? undefined
      let offset = 0
      try {
        for (let attempt = 0; attempt < 3 && current(); attempt++) {
          const candidate = checkedLibraryPage(await privateOperation(
            auth.session, auth.generation, 'list_library_resources', { path, query: { limit: PAGE_SIZE, offset, q } },
          ), offset)
          if (!current()) return
          if (!candidate.can_write) { setBlocked(true); break }
          latest = candidate.items.find((item) => item.id === resource.id)
          const next = pageNext(candidate, offset)
          if (latest || next === undefined) break
          offset = next
        }
      } catch {
        // Without a verified current record there is no version the user can accept.
      }
    }
    if (current()) setReview({ latest })
  }

  function submit(fields: ResourceFields) {
    if (!intent || blocked || uncertain || review) return
    const target = intent
    void guard.run(async (current) => {
      setIssue(undefined)
      // Cached permission is never sufficient to send a mutation.
      const fresh = await reload()
      if (!current()) return
      if (!fresh?.can_write) {
        setIssue(fresh ? 'Bu projede kaynak düzenleme yetkiniz yok.' : 'Güncel yazma yetkisi doğrulanamadı.')
        return
      }
      let result: Saved
      try {
        if (target.kind === 'create') {
          const ack = await create.mutateAsync({ path, body: fields })
          result = { id: ack.resource_id, version: ack.edit_version, readBack: 'checking' }
        } else {
          const ack = await edit.mutateAsync({
            path: { ...path, resource_id: target.resource.id },
            body: { expected_version: target.resource.edit_version, title: fields.title, url: fields.url, notes: fields.notes },
          })
          result = { id: target.resource.id, version: ack.edit_version, readBack: 'checking' }
        }
        if (!parseId(result.version)) throw new ApiError('invalid_response')
      } catch (error) {
        if (!current()) return
        const failure = writeFailure(error)
        if (failure === 'conflict' && target.kind === 'edit') {
          setReview({})
          await refreshConflict(target.resource, current)
        } else if (failure === 'conflict') {
          setIssue('Kaynak eklenemedi. Bu projede aynı DOI kullanılmış olabilir. Bilgileri kontrol edin.')
          await reload()
        } else if (failure === 'denied') {
          setBlocked(true)
          setIssue('Bu kaynak için yazma yetkiniz doğrulanamadı.')
          await reload()
        } else if (failure === 'validation') {
          setIssue('Sunucu kaynak bilgilerini kabul etmedi. Alanları kontrol edin.')
        } else {
          setUncertain(true)
          setIssue('İşlemin sonucu doğrulanamadı. Tekrar göndermeden önce sunucu kayıtlarını kontrol edin.')
        }
        return
      }
      if (!current()) return
      setIntent(undefined)
      setSaved(result)
      await Promise.all((['list_library_resources', 'list_project_resources'] as const).map((operation) =>
        client.invalidateQueries({
          queryKey: privateQuery(auth.session, auth.generation, operation, { path }).queryKey, refetchType: 'none',
        })))
      if (current()) await refreshSaved(result, current)
    })
  }

  function acceptReview() {
    if (intent?.kind === 'edit' && review?.latest && !blocked && !guard.busy) {
      setIntent({ kind: 'edit', resource: review.latest })
      setReview(undefined)
    }
  }

  function check() {
    void guard.run(async (current) => {
      if (saved) {
        setSaved({ ...saved, readBack: 'checking' })
        await refreshSaved(saved, current)
      } else if (intent?.kind === 'edit' && review) {
        await refreshConflict(intent.resource, current)
      } else {
        await reload()
      }
    })
  }

  return { intent, saved, issue, blocked, uncertain, review, trigger, busy: guard.busy,
    open, close, submit, acceptReview, check }
}

type Writer = ReturnType<typeof useLibraryWrites>
const formLabels = { title: 'Başlık', doi: 'DOI', url: 'Kaynak bağlantısı', notes: 'Notlar' } as const

export function ResourceEditor({ flow, canWrite }: { flow: Writer; canWrite: boolean }) {
  const source = flow.intent?.kind === 'edit' ? flow.intent.resource : undefined
  const label = source ? 'Kaynağı düzenle' : 'Kaynak ekle'
  const [draft, setDraft] = useState<Draft>(() => ({
    title: source?.title ?? '', doi: source?.doi ?? '', url: source?.url ?? '', notes: source?.notes ?? '',
  }))
  const [errors, setErrors] = useState<FieldErrors>({})
  const locked = !canWrite || flow.blocked || flow.uncertain || !!flow.review
  const update = (key: keyof Draft, value: string) => {
    setDraft((previous) => ({ ...previous, [key]: value }))
    setErrors((previous) => ({ ...previous, [key]: undefined }))
  }
  const props = (key: keyof Draft) => ({
    id: 'resource-' + key, value: draft[key], disabled: flow.busy,
    'aria-invalid': !!errors[key] || undefined, 'aria-describedby': errors[key] ? 'resource-' + key + '-error' : undefined,
  })
  return <Modal open label={label} onClose={flow.close} trigger={flow.trigger} className="library-editor">
    <form className="workflow-card" noValidate onSubmit={(event) => {
      event.preventDefault()
      if (locked || flow.busy) return
      const result = validateDraft(draft, source?.doi)
      if ('errors' in result) { setErrors(result.errors); return }
      setErrors({})
      flow.submit(result.fields)
    }}>
      <h2>{label}</h2>
      {flow.issue && <Alert>{flow.issue}</Alert>}
      {!canWrite && !flow.busy && !flow.blocked && <Alert>Yazma yetkisi güncel olarak doğrulanana kadar kaydedemezsiniz.</Alert>}
      {flow.review && <section className="workflow-confirm" aria-label="Güncel kaynak">
        <h3>Kaynak değişmiş olabilir</h3>
        <p>Taslağınız duruyor. Yeniden kaydetmeden önce sunucudaki kaydı inceleyin.</p>
        {flow.review.latest ? <>
          <dl className="library-fields">
            <div><dt>Güncel sürüm</dt><dd>{flow.review.latest.edit_version}</dd></div>
            <div><dt>Güncel başlık</dt><dd>{flow.review.latest.title}</dd></div>
            <div><dt>Güncel bağlantı</dt><dd>{flow.review.latest.url ?? '—'}</dd></div>
            <div><dt>Güncel notlar</dt><dd className="library-notes">{flow.review.latest.notes ?? '—'}</dd></div>
          </dl>
          <Button variant="outline" disabled={!canWrite || flow.blocked || flow.busy} onClick={flow.acceptReview}>
            Güncel sürümü inceledim
          </Button>
        </> : <p>Güncel kayıt doğrulanamadı. Taslak korunuyor.</p>}
      </section>}
      <FormField id="resource-title" label={formLabels.title} error={errors.title}>
        <Input {...props('title')} autoFocus required onChange={(event) => update('title', event.currentTarget.value)} />
      </FormField>
      {source ? <FormField id="resource-doi" label={formLabels.doi}>
        <Input id="resource-doi" value={source.doi ?? ''} placeholder="DOI eklenmemiş" readOnly aria-describedby="resource-doi-help" />
        <p id="resource-doi-help">Kaynak oluşturulduktan sonra DOI değiştirilemez.</p>
      </FormField> : <FormField id="resource-doi" label={formLabels.doi} error={errors.doi}>
        <Input {...props('doi')} onChange={(event) => update('doi', event.currentTarget.value)} />
      </FormField>}
      <FormField id="resource-url" label={formLabels.url} error={errors.url}>
        <Input {...props('url')} type="text" inputMode="url" onChange={(event) => update('url', event.currentTarget.value)} />
      </FormField>
      <FormField id="resource-notes" label={formLabels.notes} error={errors.notes}>
        <textarea {...props('notes')} className="input" rows={4} onChange={(event) => update('notes', event.currentTarget.value)} />
      </FormField>
      <div className="workflow-actions">
        <Button type="submit" disabled={locked} pending={flow.busy}>Kaydet</Button>
        <Button variant="outline" disabled={flow.busy} onClick={flow.close}>Vazgeç</Button>
        {(flow.uncertain || flow.review || !canWrite) && <Button variant="outline" disabled={flow.busy}
          onClick={flow.check}>Sunucu kayıtlarını kontrol et</Button>}
      </div>
    </form>
  </Modal>
}

export function LibrarySaveNotice({ flow, page, reset }: { flow: Writer; page?: LibraryPage; reset: () => void }) {
  if (!flow.saved) return null
  const descriptions: Record<ReadBack, string> = {
    checking: 'Sunucudaki liste kontrol ediliyor.',
    visible: 'Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.',
    changed: 'Kaynak sunucu listesinde farklı bir sürümle görünüyor.',
    outside: 'Kaynak bu filtre ve sayfada görünmüyor. Aramayı temizleyebilir veya diğer sayfalara geçebilirsiniz.',
    unavailable: 'Sunucu listesi yenilenemedi. Yazım sunucu tarafından onaylandı.',
  }
  const observed = page?.items.find((item) => item.id === flow.saved?.id)
  const readBack = flow.saved.readBack === 'outside' && observed
    ? observed.edit_version === flow.saved.version ? 'visible' : 'changed'
    : flow.saved.readBack
  return <Alert tone="info">
    <strong>Kaynak kaydedildi.</strong> <span>{descriptions[readBack]}</span>
    {readBack === 'outside' && <Button variant="outline" disabled={flow.busy} onClick={reset}>Aramayı ve sayfayı sıfırla</Button>}
    {readBack === 'unavailable' && <Button variant="outline" disabled={flow.busy} onClick={flow.check}>Listeyi yeniden kontrol et</Button>}
  </Alert>
}
