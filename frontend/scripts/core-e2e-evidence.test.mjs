import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { validate } from './core-e2e-evidence.mjs'
import { validate as validateLibraryMentor } from './library-mentor-evidence.mjs'
import { validate as validateAnalytics } from './analytics-evidence.mjs'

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
  const dir = mkdtempSync(join(tmpdir(), 'rh024-val-'))
  mkdirSync(join(dir, 'screenshots'), { recursive: true })
  writeFileSync(join(dir, 'revision.txt'), '0032_secure_administration (head)\nNo new upgrade operations detected.\n')
  writeFileSync(join(dir, 'catalog.txt'), readFileSync(new URL('../../docs/evidence/RH-023/final/catalog.txt', import.meta.url)))
  writeFileSync(join(dir, 'services.txt'), 'backend healthy\ndb healthy\nfrontend healthy\n')
  writeFileSync(join(dir, 'runtime.txt'), 'rh_app|rh_app\nrh_credential_reader|rh_credential_reader\nRH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true\n')
  const oa = readFileSync(new URL('../../docs/evidence/RH-023/openapi.json', import.meta.url), 'utf8')
  const hash = createHash('sha256').update(oa).digest('hex')
  writeFileSync(join(dir, 'openapi-live.json'), oa)
  writeFileSync(join(dir, 'openapi-verification.txt'), `RH020_OPENAPI live=200 products=58 generated=60 operations=63 semantic_drift=0 sha256=${hash}\n`)
  writeFileSync(join(dir, 'screenshots/rh024-dashboard-desktop.png'), makePng(1440, 900))
  writeFileSync(join(dir, 'screenshots/rh024-projects-mobile.png'), makePng(360, 900))
  const responsive = ['dashboard', 'projects'].flatMap((v) =>
    [360, 390, 768, 1024, 1280, 1440].flatMap((w) => [
      `RH024_RESPONSIVE view=${v} width=${w} doc=${w} region=${w} client=${w}`,
      ...(w === 360 || w === 1440 ? [`RH024_A11Y view=${v} width=${w} violations=0 passes=19 incomplete=0 review=-`] : []),
    ]),
  ).join('\n')
  writeFileSync(join(dir, 'browser-results.txt'), [
    'Running 3 tests using 1 worker',
    'RH024_LIFECYCLE project=201 project_audit=1 app=201 app_rows=1 app_audit=1 dup=409 closed=403 out_of_scope=404 app_ui=true reload=true',
    '  ok 1 e2e/core-e2e.spec.ts:28:1 › core e2e opportunity discovery, independent project creation and persistence across reload @e2e-lifecycle (2.0s)',
    'RH024_CONSISTENCY task_write=200 progress_before=25.00 progress_after=50.00 progress_reopen=25.00 expense_approve=200 expense_amount=10.00 remaining_before=42.25 remaining_after=32.25 expense_audit=1 currencies=TRY,USD deny_task=403 deny_expense=403 audit_delta=0',
    '  ok 2 e2e/core-e2e.spec.ts:90:1 › core e2e workspace task, dashboard, budget and analytics stay consistent with PostgreSQL @e2e-lifecycle (2.0s)',
    'RH024_RESEARCH rec=200 score_match=true auto_member=false resource=201 dup_doi=409 edit=200 stale_edit=409 out_scope=404 mentor_schedule=201 workload_before=0 workload_after=1',
    '  ok 3 e2e/core-e2e.spec.ts:133:1 › core e2e team recommendation, research library and mentor boundaries on real project lifecycle @e2e-lifecycle (2.0s)',
    '  3 passed (6.0s)',
    'Running 2 tests using 1 worker',
    'RH024_GOVERNANCE tables=20 procs=14 rls=20 policies=98 bench_items=10 role_grant=200 role_revoke=403 student_obs=403 switched_obs=403 leaked_admin_ui=0 logout=login',
    '  ok 1 e2e/core-e2e.spec.ts:181:1 › core e2e observatory catalog, archive integrity and cross-role session isolation @e2e-governance (2.0s)',
    responsive,
    'RH024_RECOVERY status401=401 status403=403 status404=404 race=201,409 race_rows=1 lost_commit_rows=1 lost_reread=true injected=503 recovered=200',
    '  ok 2 e2e/core-e2e.spec.ts:236:1 › core e2e recovery, concurrency conflict, responsive layout and accessibility @e2e-governance (5.0s)',
    '  2 passed (7.0s)',
  ].join('\n') + '\n')
  return dir
}

test('RH-024 validator accepts complete focused core E2E evidence', () => {
  const dir = buildFixtureDir()
  try {
    assert.equal(validate(dir, true), 'RH024_EVIDENCE chromium=5 core_e2e=5 responsive=12 axe=4 png=2')
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('RH-024 validator rejects unexpected audit delta, unchanged progress or wrong HTTP code', () => {
  const dir = buildFixtureDir()
  try {
    const base = readFileSync(join(dir, 'browser-results.txt'), 'utf8')
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('audit_delta=0', 'audit_delta=1'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('progress_after=50.00', 'progress_after=25.00'))
    assert.throws(() => validate(dir, true), /change canonical progress/)
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('role_revoke=403', 'role_revoke=200'))
    assert.throws(() => validate(dir, true))
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('remaining_after=32.25', 'remaining_after=30.00'))
    assert.throws(() => validate(dir, true), /exact 10\.00/)
    writeFileSync(join(dir, 'browser-results.txt'), base.replace('workload_after=1', 'workload_after=0'))
    assert.throws(() => validate(dir, true), /increment workload/)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('RH-024 historical validators require 0032_secure_administration and reject older revisions in coreE2e mode', () => {
  const dir = buildFixtureDir()
  try {
    writeFileSync(join(dir, 'commit.txt'), 'e729aeddcf849a41b600f83441b16df70ac9cb25\n')
    writeFileSync(join(dir, 'revision.txt'), '0030_library_runtime_contract (head)\nNo new upgrade operations detected.\n')
    assert.throws(() => validateLibraryMentor(dir, false, false, false, false, false, true), /0032_secure_administration/)
    assert.throws(() => validateAnalytics(dir, false, false, false, true), /0032_secure_administration/)
    writeFileSync(join(dir, 'revision.txt'), '0031_observatory_revision_read (head)\nNo new upgrade operations detected.\n')
    assert.throws(() => validateLibraryMentor(dir, false, false, false, false, false, true), /0032_secure_administration/)
    assert.throws(() => validateAnalytics(dir, false, false, false, true), /0032_secure_administration/)
    // With 0032_secure_administration, revision & OpenAPI checks pass (it only stops later at missing RH-020/021 groups)
    writeFileSync(join(dir, 'revision.txt'), '0032_secure_administration (head)\nNo new upgrade operations detected.\n')
    assert.throws(() => validateLibraryMentor(dir, false, false, false, false, false, true), /Unexpected browser groups/)
    assert.throws(() => validateAnalytics(dir, false, false, false, true), /Unexpected browser groups/)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})
