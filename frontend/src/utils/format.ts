const locale = 'tr-TR'
const empty = '—'
const grouped = new Intl.NumberFormat(locale)
const plainDate = new Intl.DateTimeFormat(locale, { dateStyle: 'medium' })
const dateTime = new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' })
const offsetDateTime = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/

function parts(value: string | null | undefined) {
  const match = value?.match(/^(-?)(\d+)\.(\d{2})$/)
  return match ? { negative: match[1] === '-', integer: BigInt(match[2]), fraction: match[3] } : undefined
}

export function minorUnits(value: string) {
  return /^(?:0|[1-9]\d*)\.\d{2}$/.test(value) ? BigInt(value.replace('.', '')) : undefined
}

export function formatMoney(value: string | null | undefined, currency: string): string {
  const exact = parts(value)
  if (!exact || !/^[A-Z]{3}$/.test(currency)) return empty
  const integer = exact.negative ? (exact.integer === 0n ? -0 : -exact.integer) : exact.integer
  return new Intl.NumberFormat(locale, { style: 'currency', currency, minimumFractionDigits: 2, maximumFractionDigits: 2 })
    .formatToParts(integer).map((part) => part.type === 'fraction' ? exact.fraction : part.value).join('')
}

export function formatPercent(value: string | null | undefined): string {
  const exact = parts(value)
  return exact ? `${exact.negative ? '-' : ''}%${grouped.format(exact.integer)},${exact.fraction}` : empty
}

export function formatCount(value: number | bigint | null | undefined): string {
  return typeof value === 'bigint' || (typeof value === 'number' && Number.isSafeInteger(value)) ? grouped.format(value) : empty
}

export function formatDate(value: string | null | undefined, withTime = false): string {
  if (!value || !offsetDateTime.test(value)) return empty
  const time = Date.parse(value)
  return Number.isFinite(time) ? (withTime ? dateTime : plainDate).format(time) : empty
}

export function toOffsetTimestamp(value: Date): string | undefined {
  return Number.isFinite(value.getTime()) ? value.toISOString() : undefined
}
