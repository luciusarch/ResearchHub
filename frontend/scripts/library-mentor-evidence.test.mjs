import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { browserObservations } from './library-mentor-evidence.mjs'

const read = (path) => readFileSync(new URL('../../docs/evidence/' + path, import.meta.url), 'utf8')
const legacy = read('RH-019/final/browser-results.txt')
const resources = read('RH-020/l61/browser-results.txt')
const mentor = read('RH-020/l62/browser-results.txt')
const widths = [360, 390, 768, 1024, 1280, 1440]
const views = ['library', 'library-form', 'mentor', 'mentor-form', 'mentor-feedback']
const layouts = views.flatMap((view) => [
  ...widths.map((width) => `RH020_RESPONSIVE view=${view} width=${width} doc=${width} region=320 client=320`),
  ...[360, 1440].map((width) => `RH020_A11Y view=${view} width=${width} violations=0 passes=8 incomplete=0 review=-`),
])
const focused = [resources, mentor, ...layouts,
  'RH020_KEYBOARD view=library-form open=enter close=escape focus_restored=true',
  'RH020_KEYBOARD view=mentor-form open=enter close=escape focus_restored=true',
].join('\n')
const extended = [legacy, focused].join('\n')

test('RH-020 accepts the archived browser records and the extended Linux inventory', () => {
  browserObservations(extended)
})

test('RH-020 accepts equivalent CRLF, Windows separators and ok records', () => {
  const windows = 'RH-019/windows/browser-results.txt'
  const before = read(windows)
  const converted = focused.replaceAll('✓', 'ok').replaceAll('e2e/', 'e2e\\').replace(/\r?\n/g, '\r\n')
  browserObservations([before, converted].join('\r\n'))
  assert.equal(read(windows), before)
  browserObservations(converted, true)
})

test('RH-020 rejects failed, skipped, flaky and missing groups', () => {
  for (const state of ['failed', 'skipped', 'flaky', 'did not run']) {
    assert.throws(() => browserObservations(focused.replace('3 passed (', `3 ${state} (`), true))
  }
  assert.throws(() => browserObservations(mentor, true), /Unexpected browser groups/)
})

test('RH-020 rejects duplicates, wrong specs and unrecognized successful titles', () => {
  assert.throws(() => browserObservations(focused.replace(/✓  2 e2e\/library/, '✓  1 e2e/library'), true),
    /Distinct browser success records/)
  assert.throws(() => browserObservations(focused.replace('e2e/library.spec.ts', 'e2e/budget.spec.ts'), true),
    /Unexpected browser spec/)
  assert.throws(() => browserObservations(focused.replace('library discovery, server paging', 'library discovery only'), true),
    /Unexpected successful browser test names/)
})

test('RH-020 rejects overflow, axe violations and missing keyboard observations', () => {
  assert.throws(() => browserObservations(focused.replace('width=360 doc=360', 'width=360 doc=361'), true), /overflow/)
  assert.throws(() => browserObservations(focused.replace('violations=0', 'violations=1'), true), /axe scan/)
  assert.throws(() => browserObservations(focused.replace('RH020_KEYBOARD', 'UNKNOWN'), true), /KEYBOARD/)
})
