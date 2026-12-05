import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { requireRecords, requireSuccessfulReport, rh023BrowserCounts, rh024BrowserCounts, rh025BrowserCounts } from './browser-groups.mjs'
import { browserRevision, checkBrowserCatalog } from './browser-schema.mjs'

const folder = process.argv[2]
const mode = process.argv[3]
const focused = mode === '--focused'
const security = mode === '--with-rh025'
const coreE2e = mode === '--with-rh024'
assert.ok(folder && (!mode || focused || coreE2e || security))
const read = (name) => readFileSync(join(folder, name), 'utf8')
const revision = browserRevision(read('revision.txt'))
assert.equal(revision, '0032_secure_administration')
checkBrowserCatalog(read('catalog.txt'), revision)
assert.deepEqual(read('services.txt').trim().split(/\r?\n/).sort(), ['backend healthy','db healthy','frontend healthy'])
assert.match(read('runtime.txt'), /rh_app\|rh_app\r?\nrh_credential_reader\|rh_credential_reader\r?\nRH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true/)
const live = read('openapi-live.json')
const hash = createHash('sha256').update(live).digest('hex')
assert.equal(read('openapi-verification.txt').trim(),
  `RH020_OPENAPI live=200 products=58 generated=60 operations=63 semantic_drift=0 sha256=${hash}`)
assert.deepEqual(JSON.parse(live), JSON.parse(readFileSync(new URL('../../docs/evidence/RH-023/openapi.json', import.meta.url))))
const report = read('browser-results.txt')
const groups = requireSuccessfulReport(report, focused ? [3, 2] : security ? rh025BrowserCounts : coreE2e ? rh024BrowserCounts : rh023BrowserCounts)
const adminOffset = security ? -5 : coreE2e ? -4 : -2
requireRecords(groups.at(adminOffset).body, ['administration'], [
  'administration native role assignment reloads the account and audit @admin-commands',
  'administration existing token loses revoked admin access @admin-commands',
  'administration account state disables login and restores access under the stateless policy @admin-commands',
])
requireRecords(groups.at(adminOffset + 1).body, ['administration'], [
  'administration direct navigation and command deny the student @admin-security',
  'administration self guard, recovery, accessibility and credential rotation @admin-security',
])
const lines = report.split(/\r?\n/).filter((line) => line.startsWith('RH023_'))
for (const marker of [
  'RH023_ROLE assigned=200 database=true audit=1 reread=true',
  'RH023_REVOKE before=200 after=403 existing_token=true audit=1',
  'RH023_STATUS inactive_login=401 inactive_token=401 restored_token=200 audit=2',
  'RH023_SCOPE student_get=403 student_write=403 navigation=hidden direct=denied',
  'RH023_RECOVERY self=409 injected=503 recovered=200 password_old=401 password_new=200 password_audit=1',
]) assert.equal(lines.filter((line) => line === marker).length, 1, marker)
for (const view of ['users', 'roles', 'audit']) {
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    const pattern = new RegExp(`^RH023_RESPONSIVE view=${view} width=${width} doc=(\\d+) region=(\\d+) client=(\\d+)$`)
    const found = lines.map((line) => pattern.exec(line)).filter(Boolean)
    assert.equal(found.length, 1)
    const [, doc, region, client] = found[0].map(Number)
    assert.ok(doc > 0 && doc <= width && region > 0 && region <= client)
  }
  for (const width of [360,1440]) {
    const pattern = new RegExp(`^RH023_A11Y view=${view} width=${width} violations=0 passes=[1-9]\\d* incomplete=\\d+ review=\\S+$`)
    assert.equal(lines.filter((line) => pattern.test(line)).length, 1)
  }
}
assert.equal(lines.length, 29)
const files = readdirSync(join(folder, 'screenshots')).filter((name) => name.startsWith('rh023-')).sort()
assert.deepEqual(files, ['rh023-audit-mobile.png','rh023-roles-mobile.png','rh023-users-desktop.png','rh023-users-mobile.png'])
for (const name of files) {
  const png = readFileSync(join(folder, 'screenshots', name))
  assert.equal(png.subarray(0,8).toString('hex'), '89504e470d0a1a0a')
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [name.endsWith('-desktop.png') ? 1440 : 360,900])
}
console.log(`RH023_EVIDENCE chromium=${focused ? 5 : security ? 49 : coreE2e ? 47 : 42} administration=5 responsive=18 axe=6 png=${files.length}`)
