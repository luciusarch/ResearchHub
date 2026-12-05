import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { requireRecords, requireSuccessfulReport, rh025BrowserCounts, rh025FocusedCounts } from './browser-groups.mjs'
import { browserRevision, checkBrowserCatalog } from './browser-schema.mjs'

export function validate(folder, focused = false) {
  const read = (name) => readFileSync(join(folder, name), 'utf8')
  const revision = browserRevision(read('revision.txt'))
  assert.equal(revision, '0032_secure_administration')
  checkBrowserCatalog(read('catalog.txt'), revision)
  assert.deepEqual(read('services.txt').trim().split(/\r?\n/).sort(), ['backend healthy', 'db healthy', 'frontend healthy'])
  assert.match(read('runtime.txt'), /rh_app\|rh_app\r?\nrh_credential_reader\|rh_credential_reader\r?\nRH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true/)
  const live = read('openapi-live.json')
  const hash = createHash('sha256').update(live).digest('hex')
  assert.equal(read('openapi-verification.txt').trim(),
    `RH020_OPENAPI live=200 products=58 generated=60 operations=63 semantic_drift=0 sha256=${hash}`)
  assert.deepEqual(JSON.parse(live), JSON.parse(readFileSync(new URL('../../docs/evidence/RH-023/openapi.json', import.meta.url))))

  const report = read('browser-results.txt')
  const groups = requireSuccessfulReport(report, focused ? rh025FocusedCounts : rh025BrowserCounts)
  requireRecords(groups.at(-1).body, ['security-acceptance'], [
    'rh025 private project cache isolation across same-context user switch and XSS safe rendering @rh025-security',
    'rh025 non-empty recommendation consent, DOI concurrency audit and UI library reconciliation @rh025-security',
    'rh025 integrated financial UI approval consistency across SQL, Budget, Dashboard and Analytics @rh025-security',
  ])

  const lines = report.split(/\r?\n/).filter((line) => line.startsWith('RH025_'))
  const cachePat = /^RH025_CACHE_ISOLATION created=201 detail_loaded=true xss_executed=0 leaked_project_ui=0 direct_read=404 user_b_own_loaded=true$/
  const secPat = /^RH025_SECURITY_E2E rec_count=([1-9]\d*) rec_sql_match=true withdraw_excluded=true doi_race=201,409 doi_rows=1 doi_audit=1 lost_ui_reconciled=true lost_rows=1 lost_audit=1 anon=401 bad_limit=422$/
  const finPat = /^RH025_FINANCE_UI approve_http=200 sql_delta=15\.00 budget_ui_match=true dashboard_match=true analytics_ui_match=true audit_delta=1$/
  assert.equal(lines.filter((line) => cachePat.test(line)).length, 1, 'Missing or invalid RH025_CACHE_ISOLATION')
  const secMatches = lines.filter((line) => secPat.test(line))
  assert.equal(secMatches.length, 1, 'Missing or invalid RH025_SECURITY_E2E')
  assert.ok(Number(secPat.exec(secMatches[0])[1]) >= 1, 'Recommendation count must be non-empty')
  assert.equal(lines.filter((line) => finPat.test(line)).length, 1, 'Missing or invalid RH025_FINANCE_UI')
  assert.equal(lines.length, 3)

  const files = readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh025-')).sort()
  assert.deepEqual(files, [
    'rh025-finance-consistency-desktop.png',
    'rh025-library-security-desktop.png',
    'rh025-private-project-desktop.png',
  ])
  for (const name of files) {
    const png = readFileSync(join(folder, 'screenshots', name))
    assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a')
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1440, 900])
  }
  return `RH025_EVIDENCE chromium=${focused ? 3 : 50} security_e2e=3 png=${files.length}`
}

if (import.meta.url === `file:///${process.argv[1]?.replaceAll('\\', '/')}` || process.argv[1]?.endsWith('security-acceptance-evidence.mjs')) {
  const folder = process.argv[2]
  const focused = process.argv[3] === '--focused'
  assert.ok(folder && (!process.argv[3] || focused), 'Usage: security-acceptance-evidence.mjs <evidence-dir> [--focused]')
  console.log(validate(folder, focused))
}
