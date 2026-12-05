import { rh020BrowserCounts, rh021BrowserCounts, rh022BrowserCounts, rh023BrowserCounts, rh024BrowserCounts, rh025BrowserCounts } from './browser-groups.mjs'
import { assertTeamBuilderRevision, browserRevision } from './browser-schema.mjs'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const folder = process.argv[2]
assert.ok(folder, 'Provide the browser evidence directory')
const read = (name) => readFileSync(join(folder, name), 'utf8').replaceAll('\r\n', '\n')
const output = read('browser-results.txt')
const mode = process.argv.slice(3).join(' ')
assert.ok(['', '--with-budget', '--with-budget --with-team-builder', '--with-rh020', '--with-rh021', '--with-rh022', '--with-rh023', '--with-rh024', '--with-rh025'].includes(mode), 'Unexpected browser evidence mode')
const groups = mode === '--with-rh025' ? rh025BrowserCounts : mode === '--with-rh024' ? rh024BrowserCounts : mode === '--with-rh023' ? rh023BrowserCounts : mode === '--with-rh022' ? rh022BrowserCounts : mode === '--with-rh021' ? rh021BrowserCounts : mode === '--with-rh020' ? rh020BrowserCounts : [7, 3, 4]
if (mode.startsWith('--with-budget')) groups.push(2, 2)
if (mode.endsWith('--with-team-builder')) groups.push(2)
assert.deepEqual([...output.matchAll(/^\s+(\d+) passed \(/gm)].map((match) => Number(match[1])), groups)
assert.doesNotMatch(output, /^\s+\d+ (failed|skipped|flaky|did not run)\b/m)
const revision = browserRevision(read('revision.txt'))
if (mode.endsWith('--with-team-builder') || mode === '--with-rh020' || mode === '--with-rh021' || mode === '--with-rh022' || mode === '--with-rh023' || mode === '--with-rh024' || mode === '--with-rh025') assertTeamBuilderRevision(revision)
assert.equal(read('services.txt').trim(), 'backend healthy\ndb healthy\nfrontend healthy')
assert.match(read('catalog.txt'), /^PostgreSQL 18\.6\b/m)

const lines = output.split('\n').filter((line) => line.startsWith('RH017_'))
const observations = [
  /^RH017_CREATE independent_http=201 linked_http=201 planning=2 leaders=2 audits=2 projects=[1-9][0-9]*,[1-9][0-9]* linked_opportunity=[1-9][0-9]* keyboard=true$/,
  /^RH017_TIMESTAMPS browser=Europe\/Istanbul starts=2026-12-06T07:30:00\.000Z target=2027-03-08T14:45:00\.000Z database_equal=true$/,
  /^RH017_CREATE_REJECT closed=403:forbidden capacity=422:invalid_request extra_projects=0 extra_leaders=0 extra_audits=0$/,
  /^RH017_SEARCH q=title status=active http=200 matched=1 reauth=true history=true linked_application_candidate=true$/,
  /^RH017_MEMBER http=200 active_before=2 active_after=3 candidate=1 audit=1 role=member readback=200 keyboard=true$/,
  /^RH017_MEMBER_REJECT duplicate=409:conflict full=409:conflict planning=409:conflict member=403:forbidden candidate=404:not_found new_writes=0$/,
  /^RH017_REPORTS milestones=true skills=true workload=true$/,
  /^RH017_CURSOR first=12 second=2 unique=14 ordered=true cross_filter=422 cross_project=422 filter_reset=true write_reset=true$/,
  /^RH017_LOST_RESPONSE injected=true upstream=200 attempts=1 observed=review audit_delta=1 attribution=uncertain$/,
  /^RH017_TASK http=200 expected=review new=done progress=25\.00:50\.00 eligible=4 done=1:2 timestamp=server audit_delta=1 workload=true dashboard=true keyboard=true$/,
  /^RH017_REOPEN http=200 expected=done new=review completed_at=null progress=25\.00 audit_delta=1$/,
  /^RH017_STALE expected=review competing=in_progress http=409 code=conflict final=in_progress extra_audit=0 refreshed=true$/,
  /^RH017_SCOPE leader_rows=4 member_rows=1 canonical_eligible=4 canonical_done=1 progress=25\.00$/,
  /^RH017_AUTHZ member_own=200 member_cancel=403 member_archive=403 other_task=403 outsider_read=404 advisor_read=200 advisor_write=403 extra_audits=0$/,
  /^RH017_ARCHIVE http=200 historical_completed_at=preserved eligible=4:3 progress=25\.00:0\.00 audit_delta=1 history=true$/,
  /^RH017_BROWSER chromium=\d+(?:\.\d+)+ real_tcp=true restricted_roles=true$/,
]
for (const proof of observations) assert.equal(lines.filter((line) => proof.test(line)).length, 1, proof.toString())
const views = ['list', 'creation', 'workspace', 'team', 'milestones', 'skills', 'workload', 'kanban', 'task-detail', 'conflict']
const widths = [360, 390, 768, 1024, 1280, 1440]
for (const view of views) {
  for (const width of widths) assert.ok(lines.includes(`RH017_RESPONSIVE view=${view} width=${width} scroll=${width}`), `${view} ${width}`)
}
const axeViews = ['creation', 'kanban']
for (const view of axeViews) {
  assert.equal(lines.filter((line) => new RegExp(`^RH017_A11Y view=${view} violations=0 passes=[1-9][0-9]* incomplete=\\S+$`).test(line)).length, 1, view)
}
assert.equal(lines.length, observations.length + views.length * widths.length + axeViews.length)

const photos = ['create', 'created', 'kanban', 'kanban-mobile', 'linked', 'member-added', 'member-confirm', 'milestones',
  'projects', 'projects-mobile', 'skills', 'task-done', 'task-stale', 'workload']
assert.deepEqual(readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh017-')).sort(),
  photos.map((name) => `rh017-${name}.png`).sort())
console.log(`RH017_ACCEPTANCE existing=10 workspace=4 observations=${lines.length} screenshots=${photos.length}`)
