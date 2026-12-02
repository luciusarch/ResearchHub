const maxBigint = '9223372036854775807'

export function parseId(value: unknown): string | undefined {
  return typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value)
    && (value.length < maxBigint.length || value <= maxBigint) ? value : undefined
}
