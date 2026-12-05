import { rh020BrowserCounts, rh021BrowserCounts, rh022BrowserCounts, rh023BrowserCounts, rh024BrowserCounts, rh025BrowserCounts } from './browser-groups.mjs'
import { assertTeamBuilderRevision, browserRevision, checkBrowserCatalog } from './browser-schema.mjs'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const folder = process.argv[2]
assert.ok(folder, 'Provide the browser evidence directory')
const read = (name) => readFileSync(join(folder, name), 'utf8').replaceAll('\r\n', '\n')
const output = read('browser-results.txt')
const mode = process.argv.slice(3).join(' ')
assert.ok(['', '--with-team-builder', '--with-rh020', '--with-rh021', '--with-rh022', '--with-rh023', '--with-rh024', '--with-rh025'].includes(mode), 'Unexpected browser evidence mode')
const groups = mode === '--with-rh025' ? rh025BrowserCounts : mode === '--with-rh024' ? rh024BrowserCounts : mode === '--with-rh023' ? rh023BrowserCounts : mode === '--with-rh022' ? rh022BrowserCounts : mode === '--with-rh021' ? rh021BrowserCounts : mode === '--with-rh020' ? rh020BrowserCounts : mode ? [7, 3, 4, 2, 2, 2] : [7, 3, 4, 2, 2]
assert.deepEqual([...output.matchAll(/^\s+(\d+) passed \(/gm)].map((match) => Number(match[1])), groups)
assert.doesNotMatch(output, /^\s+\d+ (failed|skipped|flaky|did not run)\b/m)
const revision = browserRevision(read('revision.txt'))
if (mode) assertTeamBuilderRevision(revision)
assert.deepEqual(read('services.txt').trim().split('\n').sort(), ['backend healthy', 'db healthy', 'frontend healthy'])
checkBrowserCatalog(read('catalog.txt'), revision)

const lines = output.split('\n').filter((line) => line.startsWith('RH018_'))
const observed = [
  /^RH018_BUDGET project_filter=200 title_match=true authorized_report=200 missing_distinct=true$/,
  /^RH018_CURRENCY primary=TRY separate=USD fx=false$/,
  /^RH018_PRECISION pending=2000000000079\.98 remaining=42\.25 ratio=57\.75$/,
  /^RH018_ZERO currency=USD allocated=0\.00 utilization=0\.00 chart=absent$/,
  /^RH018_EMPTY currency=USD allocated=250\.00 pending=0\.00 rows=0$/,
  /^RH018_EXPENSE_PAGE first=12 next_offset=12 second=5 unique=17 ordered=true status=rejected reset=true$/,
  /^RH018_SCOPE coordinator_rows=17 leader_rows=1 canonical_equal=true member_budget=404 member_expenses=404$/,
  /^RH018_SECURITY logout_clears_finance=true next_actor_budget=404 approval_hidden=true requester_projection=false$/,
  /^RH018_APPROVAL http=200 procedure=sp_approve_expense amount=20\.00 currency=TRY keyboard=true$/,
  /^RH018_DATABASE status=approved decided_by_match=true decided_at_present=true audit_delta=1 audit_timestamp_match=true$/,
  /^RH018_BALANCE allocated=100\.00 before_approved=57\.75 after_approved=77\.75 before_remaining=42\.25 after_remaining=22\.25 before_pending=26\.00 after_pending=6\.00$/,
  /^RH018_READBACK response=22\.25 database=22\.25 http=22\.25 ui=22\.25 approved_filter=true$/,
  /^RH018_DASHBOARD try_remaining_delta=-20\.00 usd_unchanged=true workspace_remaining=22\.25$/,
  /^RH018_INSUFFICIENT http=409 amount=60\.00 remaining=42\.25 status=pending audit_delta=0$/,
  /^RH018_EXACT_BALANCE http=200 amount=42\.25 remaining=0\.00 utilization=100\.00 pending=0\.00 audit_delta=1$/,
  /^RH018_DUPLICATE http=409 audit_delta=0 metadata_unchanged=true$/,
  /^RH018_NONPENDING rejected=409 audit_delta=0$/,
  /^RH018_SELF_APPROVAL http=403 status=pending audit_delta=0$/,
  /^RH018_AUTHZ leader=403 member=403 advisor=403 unrelated_coordinator=403 admin=403 missing=403 unauthorized_reads=404 audit_delta=0$/,
  /^RH018_INDEPENDENT http=403 status=pending audit_delta=0 balance_unchanged=true$/,
  /^RH018_CONCURRENCY requests=2 pids=([1-9]\d*),([1-9]\d*) blocking=budget_lock_chain http=200,409 approved=1 pending=1 total=87\.75 remaining=12\.25 audit=1$/,
  /^RH018_RECONCILE injected=true upstream=200 attempts=1 authorized_status=approved remaining=22\.25 audit=1 attribution=uncertain$/,
  /^RH018_BROWSER chromium=\d+(?:\.\d+)+ tcp=true restricted_roles=true$/,
]
for (const pattern of observed) assert.equal(lines.filter((line) => pattern.test(line)).length, 1, pattern.toString())
const concurrency = /^RH018_CONCURRENCY requests=2 pids=(\d+),(\d+) /.exec(lines.find((line) => line.startsWith('RH018_CONCURRENCY ')))
assert.notEqual(concurrency[1], concurrency[2], 'distinct PostgreSQL backends')

const views = ['center', 'summary', 'expenses', 'unavailable', 'confirmation', 'conflict']
const widths = [360, 390, 768, 1024, 1280, 1440]
for (const view of views) {
  for (const width of widths) assert.ok(lines.includes(`RH018_RESPONSIVE view=${view} width=${width} scroll=${width}`), `${view} ${width}`)
}
const axeViews = ['summary', 'confirmation']
for (const view of axeViews) {
  assert.equal(lines.filter((line) => new RegExp(`^RH018_A11Y view=${view} violations=0 passes=[1-9][0-9]* incomplete=\\S+$`).test(line)).length, 1, view)
}
assert.equal(lines.length, observed.length + views.length * widths.length + axeViews.length)

const photos = ['approved', 'center', 'confirmation', 'currency', 'expenses', 'fully-consumed', 'insufficient',
  'mobile', 'reconciled', 'restricted', 'uncertain']
assert.deepEqual(readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh018-')).sort(),
  photos.map((name) => `rh018-${name}.png`).sort())
console.log(`RH018_ACCEPTANCE existing=14 budget=4 observations=${lines.length} screenshots=${photos.length}`)
