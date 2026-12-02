import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const folder = process.argv[2]
assert.ok(folder, 'Provide the browser evidence directory')
const output = readFileSync(join(folder, 'browser-results.txt'), 'utf8').replaceAll('\r\n', '\n')
assert.match(output, /^\s+7 passed \(/m)
assert.match(output, /^\s+3 passed \(/m)
const lines = output.split('\n').filter((line) => line.startsWith('RH016_'))
const counts = {
  OPPORTUNITY: 1, SEARCH: 1, PAGINATION: 1, SUBMIT: 1, READBACK: 1, DATABASE: 1,
  DUPLICATE: 1, CLOSED: 1, AUTHZ: 1, RECONCILE: 1, SECURITY: 1, RESPONSIVE: 24, A11Y: 2, BROWSER: 1,
}
for (const [name, count] of Object.entries(counts)) {
  assert.equal(lines.filter((line) => line.startsWith(`RH016_${name} `)).length, count, name)
}
assert.equal(lines.length, Object.values(counts).reduce((sum, n) => sum + n, 0))
for (const proof of [
  /^RH016_SUBMIT http=201 actor=active_leader procedure=sp_submit_application keyboard=true project=[1-9][0-9]* opportunity=[1-9][0-9]* application=[1-9][0-9]*$/,
  /^RH016_DATABASE before_rows=0 before_audit=0 after_rows=1 after_audit=1 status=submitted pair_match=true$/,
  /^RH016_DUPLICATE http=409 code=conflict rows=1 audit=1 original_readable=true$/,
  /^RH016_CLOSED before=open after=closed http=409 code=conflict published=unavailable rows=0 audit=0$/,
  /^RH016_AUTHZ role=ordinary_member ui_blocked=true http=403 code=forbidden rows=0 audit=0$/,
  /^RH016_RECONCILE injected_lost_response=true upstream=201 attempts=1 readback=true rows=1 audit=1$/,
]) assert.ok(lines.some((line) => proof.test(line)), proof.toString())

for (const view of ['opportunities', 'confirmation', 'application-detail', 'applications']) {
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    assert.ok(lines.includes(`RH016_RESPONSIVE route=${view} width=${width} scroll=${width}`))
  }
}

const photos = ['application-detail', 'application-mobile', 'closed', 'confirmation', 'detail', 'filtered', 'list', 'mobile', 'submitted', 'uncertain']
assert.deepEqual(readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh016-')).sort(),
  photos.map((name) => `rh016-${name}.png`))
console.log(`RH016_ACCEPTANCE foundation=7 workflow=3 observations=${lines.length} screenshots=${photos.length}`)
