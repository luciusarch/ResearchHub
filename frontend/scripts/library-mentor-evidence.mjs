import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { browserRevision, checkBrowserCatalog } from './browser-schema.mjs'
import { requireRecords, requireSuccessfulReport, rh020BrowserCounts, rh020FocusedCounts, rh021BrowserCounts, rh022BrowserCounts, rh023BrowserCounts, rh024BrowserCounts, rh025BrowserCounts } from './browser-groups.mjs'

const library = [
  'library discovery, server paging, locators and committed creation agree',
  'library stale edit, explicit review and leadership loss preserve database identity',
  'library committed upstream write with a lost browser response remains uncertain',
]
const mentorWrite = [
  'mentor workflow uses native commands, exact versions and canonical workload @mentor-write',
  'mentor confirmed refresh failure and committed lost response remain distinct @mentor-write',
]
const mentorRead = [
  'mentor assigned and managed pages use server offsets and window filtering @mentor-read',
  'mentor participant and role boundaries keep project and account data isolated @mentor-read',
]
const views = ['library', 'library-form', 'mentor', 'mentor-form', 'mentor-feedback']
const widths = [360, 390, 768, 1024, 1280, 1440]
const screenshots = {
  'library-desktop': 1440, 'library-mobile': 360, 'library-form-mobile': 360,
  'mentor-desktop': 1440, 'mentor-mobile': 360, 'mentor-form-mobile': 360,
  'mentor-feedback-desktop': 1440, 'mentor-feedback-mobile': 360,
}

export function browserObservations(report, focused = false, extended = false, observatory = false, administration = false, coreE2e = false, security = false) {
  const groups = requireSuccessfulReport(report, focused ? rh020FocusedCounts : security ? rh025BrowserCounts : coreE2e ? rh024BrowserCounts : administration ? rh023BrowserCounts : observatory ? rh022BrowserCounts : extended ? rh021BrowserCounts : rh020BrowserCounts)
  const relevant = groups.filter(({ body }) => /e2e[\\/](?:library|mentor)\.spec\.ts:/.test(body))
  assert.deepEqual(relevant.map(({ count }) => count), rh020FocusedCounts, 'Unexpected RH-020 groups')
  const [resources, commands, reads] = relevant
  requireRecords(resources.body, ['library'], library)
  requireRecords(commands.body, ['mentor'], mentorWrite)
  requireRecords(reads.body, ['mentor'], mentorRead)

  const lines = report.split(/\r?\n/)
  const observations = {
    RESOURCE: 6, LIBRARY: 1, RESOURCE_LOST: 1, MENTOR: 5, MENTOR_WORKLOAD: 1, MENTOR_SCOPE: 1,
    MENTOR_PAGING: 1, MENTOR_PRIVACY: 1, MENTOR_RECOVERY: 1, RESPONSIVE: 30, A11Y: 10, KEYBOARD: 2,
  }
  const markers = lines.filter((line) => line.startsWith('RH020_'))
  for (const [marker, count] of Object.entries(observations)) {
    assert.equal(markers.filter((line) => line.startsWith(`RH020_${marker} `)).length, count, marker)
  }
  assert.equal(markers.length, Object.values(observations).reduce((a, b) => a + b, 0))
  for (const view of views) {
    for (const width of widths) {
      const pattern = new RegExp(`^RH020_RESPONSIVE view=${view} width=${width} doc=(\\d+) region=(\\d+) client=(\\d+)$`)
      const matches = lines.map((line) => pattern.exec(line)).filter(Boolean)
      assert.equal(matches.length, 1, `${view} viewport ${width}`)
      const [, document, region, client] = matches[0].map(Number)
      assert.ok(document > 0 && document <= width && region > 0 && region <= client, `${view} overflow at ${width}`)
    }
    for (const width of [360, 1440]) {
      const pattern = new RegExp(`^RH020_A11Y view=${view} width=${width} violations=0 passes=[1-9]\\d* incomplete=\\d+ review=\\S+$`)
      assert.equal(lines.filter((line) => pattern.test(line)).length, 1, `${view} axe scan at ${width}`)
    }
  }
  for (const module of ['library', 'mentor']) {
    assert.equal(lines.filter((line) => line === `RH020_KEYBOARD view=${module}-form open=enter close=escape focus_restored=true`).length, 1)
  }
  assert.ok(lines.includes('RH020_LIBRARY discovery=true paging=12,1 search=server duplicate=409 cross_project=201 missing=400 unsafe=blocked notes=plain'))
  assert.ok(lines.includes('RH020_MENTOR_WORKLOAD sequence=0,1,2,2,1,0 db_api_ui=true terminal=409'))
  for (const proof of [
    /^RH020_RESOURCE_LOST upstream=201 id=[1-9]\d* version=1 requests=1 audit=1 attribution=uncertain$/,
    /^RH020_MENTOR_RECOVERY confirmed=201 id=[1-9]\d* refresh=503 reread=verified lost_upstream=201 lost_id=[1-9]\d* writes=2 audit_each=1 uncertain=true$/,
    /^RH020_MENTOR_PAGING assigned=12,1 upcoming=12,1 all_reset=0 own_only=true$/,
    /^RH020_MENTOR_SCOPE assignment_ended=true ui_write_requests=0 former_advisor_http=403$/,
  ]) assert.equal(lines.filter((line) => proof.test(line)).length, 1, proof.source)
}

export function validate(folder, focused = false, analyticsContract = false, extended = false, observatory = false, administration = false, coreE2e = false, security = false) {
  const withAdmin = security || coreE2e || administration
  const read = (name) => readFileSync(join(folder, name), 'utf8')
  assert.match(read('commit.txt').trim(), /^[0-9a-f]{40}$/)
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
    `RH020_OPENAPI live=200 products=${withAdmin ? 58 : observatory ? 51 : analyticsContract ? 48 : 46} generated=${withAdmin ? 60 : observatory ? 53 : analyticsContract ? 50 : 48} operations=${withAdmin ? 63 : observatory ? 56 : analyticsContract ? 53 : 51} semantic_drift=0 sha256=${hash}`)
  const actualSchema = JSON.parse(body)
  const expectedSchema = JSON.parse(readFileSync(new URL(`../../docs/evidence/${withAdmin ? 'RH-023' : observatory ? 'RH-022' : analyticsContract ? 'RH-021' : 'RH-020'}/openapi.json`, import.meta.url), 'utf8'))
  assert.deepEqual(actualSchema, expectedSchema)
  browserObservations(read('browser-results.txt'), focused, extended, observatory, administration, coreE2e, security)
  const files = readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh020-')).sort()
  assert.deepEqual(files, Object.keys(screenshots).map((name) => `rh020-${name}.png`).sort())
  for (const [name, width] of Object.entries(screenshots)) {
    const img = readFileSync(join(folder, 'screenshots', `rh020-${name}.png`))
    assert.ok(img.length > 24 && img.subarray(0, 8).toString('hex') === '89504e470d0a1a0a', name)
    assert.equal(img.subarray(12, 16).toString('ascii'), 'IHDR', name)
    assert.deepEqual([img.readUInt32BE(16), img.readUInt32BE(20)], [width, 900], name)
    console.log(`RH020_SCREENSHOT rh020-${name}.png ${width}x900`)
  }
  console.log(`RH020_EVIDENCE chromium_tests=${focused ? 7 : 27} rh020_tests=7 responsive_checks=30 axe_scans=10 keyboard_checks=2 screenshots=8`)
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const [, , folder, mode, extra] = process.argv
  assert.ok(folder && [undefined, '--focused', '--analytics-contract', '--with-rh021', '--with-rh022', '--with-rh023', '--with-rh024', '--with-rh025'].includes(mode) && !extra, 'Usage: library-mentor-evidence.mjs <evidence-dir> [--focused]')
  validate(folder, mode === '--focused', mode === '--analytics-contract' || mode === '--with-rh021' || mode === '--with-rh022', mode === '--with-rh021', mode === '--with-rh022', mode === '--with-rh023', mode === '--with-rh024', mode === '--with-rh025')
}
