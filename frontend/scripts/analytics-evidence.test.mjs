import assert from 'node:assert/strict'
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'
import { analyticsObservations, validate } from './analytics-evidence.mjs'
import { browserObservations } from './library-mentor-evidence.mjs'

const read = (filename) => readFileSync(new URL('../../docs/evidence/' + filename, import.meta.url), 'utf8')
const linux = read('RH-020/final/browser-results.txt')
const windows = read('RH-020/windows/browser-results.txt')
const focused = read('RH-021/a32/browser-results.txt')
const newWindows = focused.replaceAll('✓', 'ok').replaceAll('e2e/', 'e2e\\').replace(/\r?\n/g, '\r\n')

test('RH-021 validates the actual focused Linux output and PNGs', () => {
  validate(fileURLToPath(new URL('../../docs/evidence/RH-021/a32', import.meta.url)), true)
})

test('RH-021 accepts extended Linux and CRLF Windows-style groups', () => {
  analyticsObservations(linux + '\n' + focused)
  analyticsObservations(windows + '\r\n' + newWindows)
  browserObservations(linux + '\n' + focused, false, true)
  browserObservations(windows + '\r\n' + newWindows, false, true)
})

test('RH-021 rejects nonpassing, duplicate and wrong-spec records', () => {
  for (const state of ['failed', 'skipped', 'flaky', 'did not run']) {
    assert.throws(() => analyticsObservations(focused.replace('3 passed (', `3 ${state} (`), true))
  }
  assert.throws(() => analyticsObservations(focused + '\n  ✘  1 e2e/analytics.spec.ts:1:1 failed record', true))
  assert.throws(() => analyticsObservations(focused.replace('✓  2', '✓  1'), true), /Distinct browser/)
  assert.throws(() => analyticsObservations(focused.replace('e2e/analytics.spec.ts', 'e2e/other.spec.ts'), true), /Unexpected browser spec/)
})

test('RH-021 rejects wrong arithmetic and missing or changed accessibility observations', () => {
  assert.throws(() => analyticsObservations(focused.replace('weighted=23.08', 'weighted=6.37'), true), /RH021_CANONICAL/)
  assert.throws(() => analyticsObservations(focused.replace('RH021_RESPONSIVE', 'wrong'), true), /marker count/)
  assert.throws(() => analyticsObservations(focused.replace('violations=0', 'violations=1'), true), /axe scan/)
})


test('RH-021 rejects a wrong PNG width in otherwise valid evidence', () => {
  const temp = mkdtempSync(join(tmpdir(), 'rh021-png-test-'))
  try {
    cpSync(fileURLToPath(new URL('../../docs/evidence/RH-021/a32', import.meta.url)), temp, { recursive: true })
    const target = join(temp, 'screenshots', 'rh021-analytics-overview-mobile.png')
    const png = readFileSync(target)
    png.writeUInt32BE(390, 16)
    writeFileSync(target, png)
    assert.throws(() => validate(temp, true), /rh021-analytics-overview-mobile.png/)
  } finally {
    rmSync(temp, { recursive: true, force: true })
  }
})
