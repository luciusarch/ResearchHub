import { expect, test } from 'vitest'
import { formatCount, formatDate, formatMoney, formatPercent, toOffsetTimestamp } from './format'
import { parseId } from './identifier'

test('formats exact money without rounding large or fractional values', () => {
  const original = '2000000000079.98'
  expect(formatMoney(original, 'TRY')).toBe('₺2.000.000.000.079,98')
  expect(original).toBe('2000000000079.98')
  expect(formatMoney('99999999999999999999.99', 'USD')).toBe('$99.999.999.999.999.999.999,99')
  expect(formatMoney('-0.05', 'EUR')).toBe('-€0,05')
  expect(formatMoney(null, 'TRY')).toBe('—')
  expect(formatMoney('0.00', 'TRY')).toBe('₺0,00')
})

test('keeps ID validation exact and displays counts percentages and offset dates', () => {
  expect(parseId('9223372036854775807')).toBe('9223372036854775807')
  for (const invalid of [0, 1, '0', '01', '1e3', '0.1', '-1', '9223372036854775808']) expect(parseId(invalid)).toBeUndefined()
  expect(formatCount(9_007_199_254_740_993n)).toBe('9.007.199.254.740.993')
  expect(formatCount(Number.MAX_SAFE_INTEGER + 1)).toBe('—')
  expect(formatPercent('25.00')).toBe('%25,00')
  expect(formatPercent(undefined)).toBe('—')
  expect(formatDate('2026-12-02T10:00:00+03:00', true)).toBe(formatDate('2026-12-02T07:00:00Z', true))
  expect(formatDate('2026-12-02T10:00:00')).toBe('—')
  expect(toOffsetTimestamp(new Date('2026-12-02T10:00:00+03:00'))).toBe('2026-12-02T07:00:00.000Z')
})
