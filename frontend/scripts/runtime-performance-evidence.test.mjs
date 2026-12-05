import assert from 'node:assert/strict'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { validatePerformanceJson } from './runtime-performance-evidence.mjs'

const HASH_A = 'a'.repeat(64)
const HASH_B = 'b'.repeat(64)
const COMMIT = 'f'.repeat(40)

function makeSql(name, overrides = {}) {
  const restricted = !['P07_observatory_catalog', 'P08_admin_accounts'].includes(name)
  const samples = [10, 11, 12, 13, 14, 15, 16]
  return {
    session_user: restricted ? 'rh_app' : 'researchhub',
    current_user: restricted ? 'rh_app' : 'researchhub',
    actor_id: restricted ? 2 : null,
    observed_actor_id: restricted ? '2' : null,
    actor_context_verified: true,
    warmups: 2,
    runs: 7,
    samples_ms: samples,
    median_ms: 13,
    p95_ms: 16,
    min_ms: 10,
    max_ms: 16,
    rows: 3,
    result_sha256: HASH_A,
    result_hash_consistent: true,
    threshold_ms: name === 'P07_observatory_catalog' ? 150.0 : 100.0,
    pass: true,
    ...overrides,
  }
}

function makeHttp(endpoint, concurrency, overrides = {}) {
  const samples = [20, 21, 22, 23, 24, 25, 26, 27]
  return {
    endpoint,
    actor_scope: 'authenticated_leader',
    actor_id: 2,
    concurrency,
    requests: 8,
    succeeded: 8,
    failed: 0,
    samples_ms: samples,
    median_ms: 23.5,
    p95_ms: 27,
    min_ms: 20,
    max_ms: 27,
    response_sha256: HASH_A,
    result_hash_consistent: true,
    threshold_ms: 500.0,
    pass: true,
    ...overrides,
  }
}

function makeReport() {
  const names = [
    'P01_dashboard_projects', 'P02_project_progress_view', 'P03_budget_balance_view',
    'P04_opportunity_search', 'P04b_opportunity_search_coordinator', 'P05_research_resources',
    'P06_mentor_workload', 'P06b_mentor_workload_advisor', 'P07_observatory_catalog', 'P08_admin_accounts',
  ]
  const sql_queries = Object.fromEntries(names.map((n) => [n, makeSql(n)]))
  const endpoints = [
    '/api/v1/dashboard/summary',
    '/api/v1/opportunities?limit=20',
    '/api/v1/projects?limit=20',
    '/api/v1/analytics/summary',
    '/api/v1/projects/2/resources',
  ]
  const http_endpoints = endpoints.flatMap((ep) => [makeHttp(ep, 1), makeHttp(ep, 4)])
  const http_concurrency_equivalence = Object.fromEntries(
    endpoints.map((ep) => [ep, { concurrency_1_sha256: HASH_A, concurrency_4_sha256: HASH_A, equal: true }]),
  )
  return {
    source_commit: COMMIT,
    postgres_version: '18.6 (Debian 18.6-1.pgdg12+2)',
    alembic_revision: '0032_secure_administration',
    table_counts: {
      users: 310, projects: 100, tasks: 1000, opportunities: 40,
      expenses: 500, research_resources: 300, mentor_sessions: 180,
    },
    all_thresholds_passed: true,
    sql_queries,
    http_endpoints,
    http_concurrency_equivalence,
    sql_http_consistency: {
      actor_identity_match: true,
      projects_match: true,
      project_resources_match: true,
    },
  }
}

test('RH-025 runtime performance validator accepts valid report and evidence directory', () => {
  const dir = mkdtempSync(join(tmpdir(), 'rh025-perf-val-'))
  try {
    const file = join(dir, 'runtime-performance.json')
    writeFileSync(file, JSON.stringify(makeReport()), 'utf8')
    writeFileSync(join(dir, 'rh025-backend.txt'), '9 passed in 10.5s\n', 'utf8')
    writeFileSync(join(dir, 'rh025-demo-seed.txt'), JSON.stringify({
      outcome: 'loaded', profile: 'demo', seed: 42, alembic_revision: '0032_secure_administration',
    }), 'utf8')
    assert.equal(
      validatePerformanceJson(file, { evidenceDir: dir, expectedCommit: COMMIT }),
      `RH025_PERF_EVIDENCE sql=10 http=10 endpoints=5 commit=${COMMIT.slice(0, 12)}`,
    )
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('RH-025 runtime performance validator rejects missing file, tampered median, bad actor, missing sample, hash mismatch, and HTTP failure', () => {
  const dir = mkdtempSync(join(tmpdir(), 'rh025-perf-neg-'))
  try {
    assert.throws(() => validatePerformanceJson(join(dir, 'does-not-exist.json')))

    const writeAndAssertThrows = (mutator) => {
      const report = makeReport()
      mutator(report)
      const file = join(dir, 'bad.json')
      writeFileSync(file, JSON.stringify(report), 'utf8')
      assert.throws(() => validatePerformanceJson(file))
    }

    writeAndAssertThrows((r) => { r.sql_queries.P01_dashboard_projects.median_ms = 1.0 })
    writeAndAssertThrows((r) => { r.sql_queries.P01_dashboard_projects.observed_actor_id = '999' })
    writeAndAssertThrows((r) => { r.sql_queries.P01_dashboard_projects.session_user = 'researchhub' })
    writeAndAssertThrows((r) => { r.sql_queries.P02_project_progress_view.samples_ms.pop() })
    writeAndAssertThrows((r) => { r.sql_queries.P04b_opportunity_search_coordinator.rows = 0 })
    writeAndAssertThrows((r) => { r.sql_queries.P06b_mentor_workload_advisor.rows = 0 })
    writeAndAssertThrows((r) => {
      r.http_endpoints[1].response_sha256 = HASH_B
      r.http_concurrency_equivalence['/api/v1/dashboard/summary'].concurrency_4_sha256 = HASH_B
    })
    writeAndAssertThrows((r) => {
      r.http_endpoints[0].failed = 1
      r.http_endpoints[0].succeeded = 7
    })
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})
