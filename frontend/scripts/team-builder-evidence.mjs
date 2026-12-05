import { groupsOf, requireRecords, requireSuccessfulReport, rh020BrowserCounts, rh021BrowserCounts, rh022BrowserCounts, rh023BrowserCounts, rh024BrowserCounts, rh025BrowserCounts } from './browser-groups.mjs'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { assertTeamBuilderRevision, browserRevision, checkBrowserCatalog } from './browser-schema.mjs'

const [, , directory, mode, extra] = process.argv
assert.ok([undefined, '--with-rh020', '--with-rh021', '--with-rh022', '--with-rh023', '--with-rh024', '--with-rh025'].includes(mode) && !extra, 'Unexpected browser evidence mode')
assert.ok(directory, 'Usage: node frontend/scripts/team-builder-evidence.mjs <evidence-directory>')
const read = (name) => readFileSync(join(directory, name), 'utf8')

const revision = browserRevision(read('revision.txt'))
assertTeamBuilderRevision(revision)
checkBrowserCatalog(read('catalog.txt'), revision)
const services = read('services.txt').trim().split(/\r?\n/).sort()
assert.deepEqual(services, ['backend healthy', 'db healthy', 'frontend healthy'])

const browser = read('browser-results.txt')
assert.doesNotMatch(browser, /^\s+\d+ (failed|skipped|flaky|did not run)\b/m)
const lines = browser.split(/\r?\n/)
const expected = [
  'RH019_CONSENT preferences_only=false version=1 duplicate=noop withdrawn=excluded post_withdrawal_edit=excluded regrant=eligible events=granted,withdrawn,granted atomic=true sessions=isolated',
  'RH019_RECOMMENDATION sql_http_ui=78.25 parts=41.25,16.00,15.00,6.00 scope=404 limits=1,50 invalid=422 withdrawn=excluded manual_membership=200 audit=1 member=excluded cache=isolated',
  'RH019_KEYBOARD consent=tab,space,tab,enter',
  'RH019_KEYBOARD handoff=enter confirm=tab,enter',
]
for (const line of expected) assert.equal(lines.filter((item) => item === line).length, 1, line)
const groups = mode ? requireSuccessfulReport(browser, mode === '--with-rh025' ? rh025BrowserCounts : mode === '--with-rh024' ? rh024BrowserCounts : mode === '--with-rh023' ? rh023BrowserCounts : mode === '--with-rh022' ? rh022BrowserCounts : mode === '--with-rh021' ? rh021BrowserCounts : rh020BrowserCounts) : groupsOf(browser)
const teamGroups = groups.filter(({ body }) => /e2e[\\/]team-builder\.spec\.ts:/.test(body))
assert.equal(teamGroups.length, 1, 'Two distinct Team Builder successes required')
const [team] = teamGroups
assert.equal(team.count, 2)
assert.match(team.body, /(?:^|\n)\s*2 passed \(/)
try {
  requireRecords(team.body, ['team-builder'], [
    'explicit consent, withdrawal and regrant agree across isolated sessions and private history',
    'SQL, HTTP and UI agree on recommendations and membership remains a separate decision',
  ])
} catch (error) {
  throw new Error('Two distinct Team Builder successes required', { cause: error })
}

for (const view of ['consent', 'ranking']) {
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    const marker = `RH019_RESPONSIVE view=${view} width=${width} scroll=${width}`
    assert.equal(lines.filter((line) => line === marker).length, 1, marker)
  }
  for (const width of [360, 1440]) {
    const scan = new RegExp(`^RH019_A11Y view=${view} width=${width} violations=0 passes=[1-9][0-9]* incomplete=[0-9]+ review=\\S+$`)
    assert.equal(lines.filter((line) => scan.test(line)).length, 1, `${view} axe scan at ${width}px`)
  }
}

const screenshots = [
  ['rh019-consent-regranted.png', null],
  ['rh019-ranking-desktop.png', 1440],
  ['rh019-ranking-mobile.png', 360],
]
assert.deepEqual(readdirSync(join(directory, 'screenshots')).filter((name) => name.startsWith('rh019-')).sort(),
  screenshots.map(([name]) => name).sort())
for (const [name, width] of screenshots) {
  const png = readFileSync(join(directory, 'screenshots', name))
  assert.ok(png.length > 24, `PNG header missing in ${name}`)
  assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a', name)
  assert.equal(png.subarray(12, 16).toString('ascii'), 'IHDR', name)
  const actualWidth = png.readUInt32BE(16)
  const height = png.readUInt32BE(20)
  if (width === null) assert.ok(actualWidth > 0, name)
  else assert.equal(actualWidth, width, name)
  assert.ok(height > 0, name)
  console.log(`RH019_SCREENSHOT ${name} ${actualWidth}x${height}`)
}

console.log('RH019_EVIDENCE chromium_tests=2 responsive_checks=12 axe_scans=4 screenshots=3')
