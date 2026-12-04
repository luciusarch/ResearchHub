import type { ApiSchemas } from '../../api/generated'

const controls = /[\x00-\x1f\x7f-\x9f]/
const authority = /^https?:\/\/(?:\[[0-9a-f:.]+\]|[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.?)(?::([0-9]{1,5}))?(?:[/?#].*)?$/i

export function safeResourceUrl(value: string) {
  if (controls.test(value) || /\s|\\|%(?:0[0-9a-f]|1[0-9a-f]|7f)/i.test(value)) return undefined
  const match = authority.exec(value)
  if (!match || (match[1] && (Number(match[1]) < 1 || Number(match[1]) > 65535))) return undefined
  try {
    const url = new URL(value)
    return url.hostname && !url.username && !url.password ? url.href : undefined
  } catch {
    return undefined
  }
}

export function safeDoiUrl(value: string) {
  const doi = value.replace(/^ +| +$/g, '')
  const parts = /^(10\.[0-9]{4,9})\/([^\s\x00-\x1f\x7f-\x9f\\]+)$/.exec(doi)
  if (!parts || parts[2] === '.' || parts[2] === '..') return undefined
  try {
    return 'https://doi.org/' + parts[1] + '/' + encodeURIComponent(parts[2])
  } catch {
    return undefined
  }
}

export type Draft = { title: string; doi: string; url: string; notes: string }
export type FieldErrors = Partial<Record<keyof Draft, string>>
export type ResourceFields = Required<ApiSchemas['ResourceCreate']>

export function validateDraft(draft: Draft, originalDoi?: string | null):
  { errors: FieldErrors } | { fields: ResourceFields } {
  const { title, url, notes } = draft
  const doi = originalDoi === undefined ? draft.doi || null : originalDoi
  const errors: FieldErrors = {}
  if (!title.trim() || [...title].length > 300 || title.includes('\x00')) {
    errors.title = 'Başlık girin. En fazla 300 karakter kullanın.'
  }
  if (originalDoi === undefined && doi !== null && (!doi.trim() || controls.test(doi) || [...doi].length > 512)) {
    errors.doi = 'DOI boşluk veya kontrol karakterlerinden oluşamaz ve en fazla 512 karakter olabilir.'
  }
  if (url && ([...url].length > 2048 || !safeResourceUrl(url))) {
    errors.url = 'Kimlik bilgisi içermeyen geçerli bir HTTP veya HTTPS bağlantısı girin. En fazla 2048 karakter kullanın.'
  } else if (!url && doi === null) {
    errors.url = 'Bir DOI veya kaynak bağlantısı girin.'
  }
  if ([...notes].length > 4000 || notes.includes('\x00')) errors.notes = 'Notlar en fazla 4000 karakter olabilir.'
  if (Object.keys(errors).length) return { errors }
  return { fields: { title, doi, url: url || null, notes: notes || null } }
}
