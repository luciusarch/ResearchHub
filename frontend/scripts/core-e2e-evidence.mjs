import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { requireRecords, requireSuccessfulReport, rh024BrowserCounts, rh024FocusedCounts } from './browser-groups.mjs'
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
  const groups = requireSuccessfulReport(report, focused ? rh024FocusedCounts : rh024BrowserCounts)
  requireRecords(groups.at(-2).body, ['core-e2e'], [
    'core e2e opportunity discovery, independent project creation and persistence across reload @e2e-lifecycle',
    'core e2e workspace task, dashboard, budget and analytics stay consistent with PostgreSQL @e2e-lifecycle',
    'core e2e team recommendation, research library and mentor boundaries on real project lifecycle @e2e-lifecycle',
  ])
  requireRecords(groups.at(-1).body, ['core-e2e'], [
    'core e2e observatory catalog, archive integrity and cross-role session isolation @e2e-governance',
    'core e2e recovery, concurrency conflict, responsive layout and accessibility @e2e-governance',
  ])
  const lines = report.split(/\r?\n/).filter((line) => line.startsWith('RH024_'))
  for (const pattern of [
    /^RH024_LIFECYCLE opportunities=[1-9]\d* project_created=201 sql_status=planning audit=[1-9]\d* out_of_scope=404 reload=true closed_reject=(?:403|404|409|422)$/,
    /^RH024_CONSISTENCY progress=\d+\.\d{2} remaining=\d+\.\d{2} currencies=[1-9]\d* deny_task=(?:403|404) deny_expense=(?:403|404) audit_delta=0$/,
    /^RH024_RESEARCH rec=200 auto_member=false resource=201 dup_doi=409 out_scope=(?:403|404) mentor=200$/,
    /^RH024_GOVERNANCE tables=20 procs=14 rls=20 policies=98 bench_items=[1-9]\d* student_obs=403 student_admin=403 logout=login$/,
    /^RH024_RECOVERY status401=401 status403=403 status404=404 race=201,409 race_rows=1 injected=503 recovered=200$/,
  ]) {
    assert.equal(lines.filter((line) => pattern.test(line)).length, 1, String(pattern))
  }
  for (const view of ['dashboard', 'projects']) {
    for (const width of [360, 390, 768, 1024, 1280, 1440]) {
      const pattern = new RegExp(`^RH024_RESPONSIVE view=${view} width=${width} doc=(\\d+) region=(\\d+) client=(\\d+)$`)
      const found = lines.map((line) => pattern.exec(line)).filter(Boolean)
      assert.equal(found.length, 1, `Missing responsive check ${view} ${width}`)
      const [, doc, region, client] = found[0].map(Number)
      assert.ok(doc > 0 && doc <= width && region > 0 && region <= client)
    }
    for (const width of [360, 1440]) {
      const pattern = new RegExp(`^RH024_A11Y view=${view} width=${width} violations=0 passes=[1-9]\\d* incomplete=\\d+ review=\\S+$`)
      assert.equal(lines.filter((line) => pattern.test(line)).length, 1, `Missing a11y check ${view} ${width}`)
    }
  }
  assert.equal(lines.length, 21)
  const files = readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh024-')).sort()
  assert.deepEqual(files, ['rh024-dashboard-desktop.png', 'rh024-projects-mobile.png'])
  for (const name of files) {
    const png = readFileSync(join(folder, 'screenshots', name))
    assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a')
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [name.endsWith('-desktop.png') ? 1440 : 360, 900])
  }
  return `RH024_EVIDENCE chromium=${focused ? 5 : 47} core_e2e=5 responsive=12 axe=4 png=${files.length}`
}

if (import.meta.url === `file:///${process.argv[1]?.replaceAll('\\', '/')}` || process.argv[1]?.endsWith('core-e2e-evidence.mjs')) {
  const folder = process.argv[2]
  const focused = process.argv[3] === '--focused'
  assert.ok(folder && (!process.argv[3] || focused), 'Usage: core-e2e-evidence.mjs <evidence-dir> [--focused]')
  console.log(validate(folder, focused))
}
