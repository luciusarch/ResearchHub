import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { validate } from './security-acceptance-evidence.mjs'

function makePng(width, height) {
  const buf = Buffer.alloc(24)
  Buffer.from('89504e470d0a1a0a', 'hex').copy(buf, 0)
  buf.writeUInt32BE(13, 8)
  buf.write('IHDR', 12)
  buf.writeUInt32BE(width, 16)
  buf.writeUInt32BE(height, 20)
  return buf
}

function buildFixtureDir() {
  const dir = mkdtempSync(join(tmpdir(), 'rh025-val-'))
  mkdirSync(join(dir, 'screenshots'), { recursive: true })
  writeFileSync(join(dir, 'revision.txt'), '0032_secure_administration (head)\nNo new upgrade operations detected.\n')
  writeFileSync(join(dir, 'catalog.txt'), readFileSync(new URL('../../docs/evidence/RH-023/final/catalog.txt', import.meta.url)))
  writeFileSync(join(dir, 'services.txt'), 'backend healthy\ndb healthy\nfrontend healthy\n')
  writeFileSync(join(dir, 'runtime.txt'), 'rh_app|rh_app\nrh_credential_reader|rh_credential_reader\nRH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true\n')
  const oa = readFileSync(new URL('../../docs/evidence/RH-023/openapi.json', import.meta.url), 'utf8')
  const hash = createHash('sha256').update(oa).digest('hex')
  writeFileSync(join(dir, 'openapi-live.json'), oa)
  writeFileSync(join(dir, 'openapi-verification.txt'), `RH020_OPENAPI live=200 products=58 generated=60 operations=63 semantic_drift=0 sha256=${hash}\n`)
  writeFileSync(join(dir, 'screenshots/rh025-finance-consistency-desktop.png'), makePng(1440, 900))
  writeFileSync(join(dir, 'screenshots/rh025-private-project-desktop.png'), makePng(1440, 900))
  writeFileSync(join(dir, 'screenshots/rh025-library-security-desktop.png'), makePng(1440, 900))
  writeFileSync(join(dir, 'browser-results.txt'), [
    'Running 3 tests using 1 worker',
    'RH025_CACHE_ISOLATION created=201 detail_loaded=true xss_executed=0 leaked_project_ui=0 direct_read=404 user_b_own_loaded=true',
    '  ok 1 e2e/security-acceptance.spec.ts:24:1 › rh025 private project cache isolation across same-context user switch and XSS safe rendering @rh025-security (2.0s)',
    'RH025_SECURITY_E2E rec_count=2 rec_sql_match=true withdraw_excluded=true doi_race=201,409 doi_rows=1 doi_audit=1 lost_ui_reconciled=true lost_rows=1 lost_audit=1 anon=401 bad_limit=422',
    '  ok 2 e2e/security-acceptance.spec.ts:62:1 › rh025 non-empty recommendation consent, DOI concurrency audit and UI library reconciliation @rh025-security (2.0s)',
    'RH025_FINANCE_UI approve_http=200 sql_delta=15.00 budget_ui_match=true dashboard_match=true analytics_ui_match=true audit_delta=1',
    '  ok 3 e2e/security-acceptance.spec.ts:198:1 › rh025 integrated financial UI approval consistency across SQL, Budget, Dashboard and Analytics @rh025-security (2.0s)',
    '  3 passed (6.0s)',
  ].join('\n') + '\n')
  return dir
}

test('RH-025 validator accepts complete focused security acceptance evidence', () => {
  const dir = buildFixtureDir()
  try {
    assert.equal(validate(dir, true), 'RH025_EVIDENCE chromium=3 security_e2e=3 png=3')
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('RH-025 validator rejects empty recommendations, XSS leak or wrong HTTP status', () => {
  const dir = buildFixtureDir()
  try {
    const base = readFileSync(join(dir, 'browser-results.txt'), 'utf8')
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('rec_count=2', 'rec_count=0'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('xss_executed=0', 'xss_executed=1'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('anon=401', 'anon=200'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('doi_audit=1', 'doi_audit=2'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('lost_audit=1', 'lost_audit=0'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('withdraw_excluded=true', 'withdraw_excluded=false'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('audit_delta=1', 'audit_delta=0'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('analytics_ui_match=true', 'analytics_ui_match=false'))
    assert.throws(() => validate(dir, true))
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})
