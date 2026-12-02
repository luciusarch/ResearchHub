import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const folder = process.argv[2]
assert.ok(folder, 'Provide the browser evidence directory')
const output = readFileSync(join(folder, 'browser-results.txt'), 'utf8').replaceAll('\r\n', '\n')
assert.match(output, /^\s+7 passed \(/m)
const expected = {
  RH015_KPI: 1, RH015_PROGRESS: 1, RH015_FINANCE: 1, RH015_AUTHZ: 1, RH015_CHANGE: 2,
  RH015_BROWSER: 2, RH015_RESPONSIVE: 6, RH015_A11Y: 1, RH015_SECURITY: 1,
}
const observations = output.split('\n').filter((line) => line.startsWith('RH015_'))
for (const [marker, count] of Object.entries(expected)) {
  assert.equal(observations.filter((line) => line.startsWith(`${marker} `)).length, count, marker)
}
assert.equal(observations.length, Object.values(expected).reduce((total, count) => total + count, 0))
assert.ok(observations.some((line) => line === 'RH015_CHANGE before_db=25.00 before_http=25.00 before_ui=25.00 after_db=50.00 after_http=50.00 after_ui=50.00 audit=1 refresh=keyboard'))
const expectedShots = ['collapsed', 'currency', 'desktop', 'keyboard', 'member-no-budget', 'mobile', 'mocked-refresh-error', 'tablet']
assert.deepEqual(readdirSync(join(folder, 'screenshots')).filter((file) => file.startsWith('dashboard-')).sort(),
  expectedShots.map((name) => `dashboard-${name}.png`))
console.log(`RH015_ACCEPTANCE browser_tests=7 observations=${observations.length} dashboard_screenshots=${expectedShots.length}`)
