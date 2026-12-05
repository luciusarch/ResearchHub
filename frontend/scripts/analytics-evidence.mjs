import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { browserRevision, checkBrowserCatalog } from './browser-schema.mjs'
import { requireRecords, requireSuccessfulReport, rh021BrowserCounts, rh022BrowserCounts, rh023BrowserCounts, rh024BrowserCounts, rh025BrowserCounts, rh021FocusedCounts } from './browser-groups.mjs'

const canonical = [
  'canonical weighted overview, exact money and direct workload @canonical',
  'restricted roles and existing-token scope loss @canonical',
  'zero acceptance and published zero differ from missing rates @canonical',
]
const changes = [
  'native task completion updates analytics without reload @changes',
  'native expense approval updates exact analytics balances @changes',
  'responsive analytics, accessibility and transient reread recovery @changes',
]
const observations = [
  'RH021_CANONICAL projects=17 done=3 eligible=13 weighted=23.08 unweighted=6.37 accepted=1 applications=1 fan_progress=25.00 score=85.00 pending=2000000000079.98 remaining=42.25',
  'RH021_SCOPE member_progress=true hidden_finance=true coordinator=true advisor=true admin=404 outsider=404 revoked=404 direct_collection_reads=0',
  'RH021_ZERO eligible=0 weighted=null applications=1 accepted=0 acceptance=0.00 published=0.00 project_progress=0.00',
  'RH021_TASK status=200 before=25.00 after=50.00 audit_delta=1 workload_delta=1 weighted=30.77 done=4 eligible=13 spa=true',
  'RH021_EXPENSE status=200 approved=57.75,77.75 pending=20.00,0.00 remaining=42.25,22.25 utilization=57.75,77.75 audit_delta=1 usd_unchanged=true spa=true',
  'RH021_RECOVERY injected=503 stale=true reread=200 keyboard=refresh,project responsive=30 axe=10',
]
const views = ['overview', 'collection', 'mentors', 'detail', 'team']
const widths = [360, 390, 768, 1024, 1280, 1440]

export function analyticsObservations(report, focused = false, observatory = false, administration = false, coreE2e = false, security = false) {
  assert.doesNotMatch(report, /^[ \t]*(?:✘|×|x|not ok|-)\s+\d+\s+e2e[\\/]/m)
  const groups = requireSuccessfulReport(report, focused ? rh021FocusedCounts : security ? rh025BrowserCounts : coreE2e ? rh024BrowserCounts : administration ? rh023BrowserCounts : observatory ? rh022BrowserCounts : rh021BrowserCounts)
  const [readGroup, writeGroup] = security ? groups.slice(-8, -6) : coreE2e ? groups.slice(-7, -5) : administration ? groups.slice(-5, -3) : observatory ? groups.slice(-3, -1) : groups.slice(-2)
  requireRecords(readGroup.body, ['analytics'], canonical)
  requireRecords(writeGroup.body, ['analytics'], changes)
  const markers = report.split(/\r?\n/).filter((line) => line.startsWith('RH021_'))
  assert.equal(markers.length, observations.length + views.length * (widths.length + 2), 'RH-021 marker count')
  for (const required of observations) assert.equal(markers.filter((line) => line === required).length, 1, required)
  for (const view of views) {
    for (const width of widths) {
      const test = new RegExp(`^RH021_RESPONSIVE view=${view} width=${width} doc=(\\d+) region=(\\d+) client=(\\d+)$`)
      const match = markers.map((line) => test.exec(line)).filter(Boolean)
      assert.equal(match.length, 1, `${view} viewport ${width}`)
      const [, document, region, client] = match[0].map(Number)
      assert.ok(document > 0 && document <= width && region > 0 && region <= client, `${view} overflow at ${width}`)
    }
    for (const width of [360, 1440]) {
      const test = new RegExp(`^RH021_A11Y view=${view} width=${width} violations=0 passes=[1-9]\\d* incomplete=\\d+ review=\\S+$`)
      assert.equal(markers.filter((line) => test.test(line)).length, 1, `${view} axe scan at ${width}`)
    }
  }
}

export function validate(folder, focused = false, observatory = false, administration = false, coreE2e = false, security = false) {
  const withAdmin = security || coreE2e || administration
  const read = (name) => readFileSync(join(folder, name), 'utf8')
  assert.match(read('commit.txt').trim(), /^[a-f0-9]{40}$/)
  const revision = browserRevision(read('revision.txt'))
  assert.equal(revision, withAdmin ? '0032_secure_administration' : observatory ? '0031_observatory_revision_read' : '0030_library_runtime_contract')
  checkBrowserCatalog(read('catalog.txt'), revision)
  assert.deepEqual(read('services.txt').trim().split(/\r?\n/).sort(), ['backend healthy', 'db healthy', 'frontend healthy'])
  assert.deepEqual(read('runtime.txt').trim().split(/\r?\n/), [
    'rh_app|rh_app', 'rh_credential_reader|rh_credential_reader',
    'RH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true',
  ])
  const body = read('openapi-live.json')
  const hash = createHash('sha256').update(body).digest('hex')
  assert.equal(read('openapi-verification.txt').trim(),
    `RH020_OPENAPI live=200 products=${withAdmin ? 58 : observatory ? 51 : 48} generated=${withAdmin ? 60 : observatory ? 53 : 50} operations=${withAdmin ? 63 : observatory ? 56 : 53} semantic_drift=0 sha256=${hash}`)
  const published = readFileSync(new URL(`../../docs/evidence/${withAdmin ? 'RH-023' : observatory ? 'RH-022' : 'RH-021'}/openapi.json`, import.meta.url), 'utf8')
  assert.deepEqual(JSON.parse(body), JSON.parse(published))
  analyticsObservations(read('browser-results.txt'), focused, observatory, administration, coreE2e, security)
  const names = views.flatMap((view) => ['mobile', 'desktop'].map((size) => `rh021-analytics-${view}-${size}.png`)).sort()
  assert.deepEqual(readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh021-')).sort(), names)
  for (const name of names) {
    const png = readFileSync(join(folder, 'screenshots', name))
    assert.ok(png.length > 24 && png.subarray(0, 8).toString('hex') === '89504e470d0a1a0a', name)
    assert.equal(png.subarray(12, 16).toString(), 'IHDR', name)
    const width = name.endsWith('-mobile.png') ? 360 : 1440
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [width, 900], name)
  }
  console.log(`RH021_EVIDENCE chromium_tests=${focused ? 6 : 33} analytics_tests=6 responsive_checks=30 axe_scans=10 screenshots=10`)
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const [, , folder, mode, extra] = process.argv
  assert.ok(folder && [undefined, '--focused', '--with-rh022', '--with-rh023', '--with-rh024', '--with-rh025'].includes(mode) && !extra, 'Usage: analytics-evidence.mjs <evidence-dir> [--focused]')
  validate(folder, mode === '--focused', mode === '--with-rh022', mode === '--with-rh023', mode === '--with-rh024', mode === '--with-rh025')
}
