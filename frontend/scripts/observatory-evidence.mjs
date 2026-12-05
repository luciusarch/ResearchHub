import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { requireRecords, requireSuccessfulReport, rh022BrowserCounts, rh023BrowserCounts, rh024BrowserCounts, rh025BrowserCounts } from './browser-groups.mjs'
import { browserRevision, checkBrowserCatalog } from './browser-schema.mjs'

const titles = [
  'administrator navigation and live schema, ER, indexes, SQL objects and RLS',
  'archived environment, scale, medians, negative effect and bounded clean plan',
  'isolated sessions deny direct catalog and archive access to ordinary members',
  'catalog error recovery, keyboard controls, responsive and axe checks',
]
const screenshots = [
  'overview', 'schema-er', 'constraints-indexes', 'procedure', 'view', 'function', 'security',
  'performance-cloud', 'plan', 'performance-windows', 'denied', 'catalog-error',
  'overview-mobile', 'schema-mobile', 'performance-mobile',
].map((name) => `rh022-${name}.png`).sort()

const [folder, mode, extra] = process.argv.slice(2)
assert.ok(folder && !extra && [undefined, '--focused', '--with-rh023', '--with-rh024', '--with-rh025'].includes(mode), 'Expected evidence directory [--focused]')
const security = mode === '--with-rh025'
const coreE2e = security || mode === '--with-rh024'
const administration = coreE2e || mode === '--with-rh023'
const read = (file) => readFileSync(join(folder, file), 'utf8')
const revision = browserRevision(read('revision.txt'))
assert.equal(revision, administration ? '0032_secure_administration' : '0031_observatory_revision_read')
checkBrowserCatalog(read('catalog.txt'), revision)
assert.match(read('commit.txt').trim(), /^[a-f0-9]{40}$/)
assert.deepEqual(read('services.txt').trim().split(/\r?\n/).sort(), ['backend healthy', 'db healthy', 'frontend healthy'])
assert.deepEqual(read('runtime.txt').trim().split(/\r?\n/), [
  'rh_app|rh_app', 'rh_credential_reader|rh_credential_reader',
  'RH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true',
])
const live = read('openapi-live.json')
const sha = createHash('sha256').update(live).digest('hex')
assert.equal(read('openapi-verification.txt').trim(),
  `RH020_OPENAPI live=200 products=${administration ? 58 : 51} generated=${administration ? 60 : 53} operations=${administration ? 63 : 56} semantic_drift=0 sha256=${sha}`)
assert.deepEqual(JSON.parse(live), JSON.parse(readFileSync(new URL(`../../docs/evidence/${administration ? 'RH-023' : 'RH-022'}/openapi.json`, import.meta.url))))
const report = read('browser-results.txt')
const groups = requireSuccessfulReport(report, mode === '--focused' ? [4] : security ? rh025BrowserCounts : coreE2e ? rh024BrowserCounts : administration ? rh023BrowserCounts : rh022BrowserCounts)
requireRecords(groups.at(security ? -6 : coreE2e ? -5 : administration ? -3 : -1).body, ['observatory'], titles)
const catalog = JSON.parse(read('rh022-catalog.json'))
const benchmark = JSON.parse(read('rh022-benchmark.json'))
const plan = JSON.parse(read('rh022-plan.json'))
assert.equal(catalog.overview.revision, revision)
assert.equal(catalog.overview.tables, catalog.tables.length)
assert.equal(catalog.overview.force_rls_tables, catalog.tables.filter((row) => row.force_rls).length)
assert.equal(catalog.overview.indexes, catalog.indexes.length)
assert.equal(catalog.overview.foreign_keys, catalog.constraints.filter((row) => row.kind === 'FOREIGN KEY').length)
assert.deepEqual(plan.case, benchmark.items[0])
assert.equal(plan.case.baseline_ms, 0.177)
assert.equal(plan.case.median_ms, 0.183)
assert.ok(plan.case.reduction_percent < 0 && plan.case.equivalent)
const nodeFields = new Set(['node_type', 'relation', 'index', 'plan_rows', 'actual_rows', 'loops', 'startup_cost',
  'total_cost', 'shared_hit', 'shared_read', 'temp_read', 'temp_written', 'heap_fetches', 'children'])
function validateNode(node) {
  assert.equal(typeof node.node_type, 'string')
  assert.ok(Object.keys(node).every((key) => nodeFields.has(key)))
  node.children.forEach(validateNode)
}
validateNode(plan.root)
const lines = report.split(/\r?\n/)
for (const marker of [
  `RH022_CATALOG tables=${catalog.overview.tables} fk=${catalog.overview.foreign_keys} indexes=${catalog.overview.indexes} force_rls=${catalog.overview.force_rls_tables} sql_http_ui=true`,
  'RH022_BENCH cloud_baseline=0.177 cloud_case=0.183 windows_baseline=0.117 negative=true equivalent=true clean=true unknown=404',
  'RH022_SECURITY member=403 anonymous=401 direct_url=denied cache_isolated=true',
  'RH022_RECOVERY injected=503 reread=200 keyboard=true',
]) assert.equal(lines.filter((line) => line === marker).length, 1)

for (const view of ['overview', 'schema', 'performance']) {
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    const check = new RegExp(`^RH022_RESPONSIVE view=${view} width=${width} doc=(\\d+) region=(\\d+) client=(\\d+)$`)
    const rows = lines.map((line) => check.exec(line)).filter(Boolean)
    assert.equal(rows.length, 1)
    const [, document, region, client] = rows[0].map(Number)
    assert.ok(document > 0 && document <= width && region > 0 && region <= client)
  }
  for (const width of [360, 1440]) {
    const check = new RegExp(`^RH022_A11Y view=${view} width=${width} violations=0 passes=[1-9]\\d* incomplete=\\d+ review=\\S+$`)
    assert.equal(lines.filter((line) => check.test(line)).length, 1)
  }
}
assert.deepEqual(readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh022-')).sort(), screenshots)
for (const name of screenshots) {
  const file = readFileSync(join(folder, 'screenshots', name))
  assert.equal(file.subarray(0, 8).toString('hex'), '89504e470d0a1a0a')
  assert.deepEqual([file.readUInt32BE(16), file.readUInt32BE(20)], [name.endsWith('-mobile.png') ? 360 : 1440, 900])
}
console.log(`RH022_EVIDENCE chromium=${mode === '--focused' ? 4 : security ? 49 : coreE2e ? 47 : administration ? 42 : 37} observatory=4 responsive=18 axe=6 png=${screenshots.length}`)
