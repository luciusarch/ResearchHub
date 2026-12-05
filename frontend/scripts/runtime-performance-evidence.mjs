import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

const SHA256_RE = /^[0-9a-f]{64}$/
const COMMIT_RE = /^[0-9a-f]{40}$/

const SQL_THRESHOLDS = {
  P01_dashboard_projects: 100.0,
  P02_project_progress_view: 100.0,
  P03_budget_balance_view: 100.0,
  P04_opportunity_search: 100.0,
  P04b_opportunity_search_coordinator: 100.0,
  P05_research_resources: 100.0,
  P06_mentor_workload: 100.0,
  P06b_mentor_workload_advisor: 100.0,
  P07_observatory_catalog: 150.0,
  P08_admin_accounts: 100.0,
}

const RESTRICTED_SQL = [
  'P01_dashboard_projects',
  'P02_project_progress_view',
  'P03_budget_balance_view',
  'P04_opportunity_search',
  'P04b_opportunity_search_coordinator',
  'P05_research_resources',
  'P06_mentor_workload',
  'P06b_mentor_workload_advisor',
]

const NONEMPTY_SQL = [
  'P04b_opportunity_search_coordinator',
  'P06b_mentor_workload_advisor',
]

const EXPECTED_COUNTS = {
  users: 310,
  projects: 100,
  tasks: 1000,
  opportunities: 40,
  expenses: 500,
  research_resources: 300,
  mentor_sessions: 180,
}

function round3(n) {
  return Math.round(n * 1000) / 1000
}

function calcMedian(values) {
  const s = [...values].sort((a, b) => a - b)
  const mid = Math.floor(s.length / 2)
  const m = s.length % 2 === 1 ? s[mid] : (s[mid - 1] + s[mid]) / 2
  return round3(m)
}

function calcP95(values) {
  const s = [...values].sort((a, b) => a - b)
  const idx = Math.min(s.length - 1, Math.max(0, Math.floor(0.95 * s.length + 0.999999) - 1))
  return round3(s[idx])
}

export function validatePerformanceJson(jsonPath, options = {}) {
  const raw = readFileSync(jsonPath, 'utf8')
  const data = JSON.parse(raw)

  assert.match(String(data.postgres_version ?? ''), /^18\.6\b/, 'Expected PostgreSQL 18.6')
  assert.equal(data.alembic_revision, '0032_secure_administration', 'Unexpected Alembic revision')
  assert.match(String(data.source_commit ?? ''), COMMIT_RE, 'Missing or invalid source_commit')
  if (options.expectedCommit) {
    assert.equal(data.source_commit, options.expectedCommit, 'source_commit mismatch')
  }
  assert.deepEqual(data.table_counts, EXPECTED_COUNTS, 'Unexpected demo seed table counts')
  assert.equal(data.all_thresholds_passed, true, 'all_thresholds_passed must be true')

  const sql = data.sql_queries ?? {}
  assert.deepEqual(Object.keys(sql).sort(), Object.keys(SQL_THRESHOLDS).sort(), 'Unexpected SQL query inventory')

  for (const [name, threshold] of Object.entries(SQL_THRESHOLDS)) {
    const q = sql[name]
    assert.ok(q && typeof q === 'object', `Missing SQL entry ${name}`)
    assert.equal(q.runs, 7, `${name}: expected 7 runs`)
    assert.ok(Array.isArray(q.samples_ms) && q.samples_ms.length === 7, `${name}: expected 7 raw samples`)
    assert.ok(q.samples_ms.every((v) => typeof v === 'number' && Number.isFinite(v) && v >= 0), `${name}: invalid sample`)

    const med = calcMedian(q.samples_ms)
    const p95 = calcP95(q.samples_ms)
    assert.ok(Math.abs(med - q.median_ms) <= 0.002, `${name}: recomputed median ${med} != reported ${q.median_ms}`)
    assert.ok(Math.abs(p95 - q.p95_ms) <= 0.002, `${name}: recomputed p95 ${p95} != reported ${q.p95_ms}`)
    assert.equal(q.threshold_ms, threshold, `${name}: unexpected threshold`)
    assert.ok(med <= threshold, `${name}: median ${med} exceeds threshold ${threshold}`)
    assert.equal(q.result_hash_consistent, true, `${name}: result_hash_consistent must be true`)
    assert.match(String(q.result_sha256 ?? ''), SHA256_RE, `${name}: invalid result_sha256`)
    assert.equal(q.actor_context_verified, true, `${name}: actor_context_verified must be true`)

    if (RESTRICTED_SQL.includes(name)) {
      assert.equal(q.session_user, 'rh_app', `${name}: session_user must be rh_app`)
      assert.equal(q.current_user, 'rh_app', `${name}: current_user must be rh_app`)
      assert.ok(Number.isInteger(q.actor_id) && q.actor_id > 0, `${name}: missing actor_id`)
      assert.equal(q.observed_actor_id, String(q.actor_id), `${name}: observed_actor_id mismatch`)
    }
    if (NONEMPTY_SQL.includes(name)) {
      assert.ok(Number.isInteger(q.rows) && q.rows >= 1, `${name}: required non-empty workload returned ${q.rows}`)
    }
  }

  const http = data.http_endpoints ?? []
  assert.ok(Array.isArray(http) && http.length === 10, 'Expected 10 HTTP endpoint runs (5 endpoints x 2 concurrencies)')
  const byEndpoint = new Map()
  for (const h of http) {
    assert.equal(h.requests, 8, `${h.endpoint}: expected 8 requests`)
    assert.equal(h.succeeded, 8, `${h.endpoint}: expected 8 succeeded`)
    assert.equal(h.failed, 0, `${h.endpoint}: expected 0 failed`)
    assert.ok(Array.isArray(h.samples_ms) && h.samples_ms.length === 8, `${h.endpoint}: expected 8 raw samples`)
    assert.ok(h.samples_ms.every((v) => typeof v === 'number' && Number.isFinite(v) && v >= 0), `${h.endpoint}: invalid sample`)

    const med = calcMedian(h.samples_ms)
    const p95 = calcP95(h.samples_ms)
    assert.ok(Math.abs(med - h.median_ms) <= 0.002, `${h.endpoint}: recomputed median ${med} != reported ${h.median_ms}`)
    assert.ok(Math.abs(p95 - h.p95_ms) <= 0.002, `${h.endpoint}: recomputed p95 ${p95} != reported ${h.p95_ms}`)
    assert.equal(h.threshold_ms, 500.0, `${h.endpoint}: unexpected HTTP threshold`)
    assert.ok(med <= 500.0, `${h.endpoint}: median ${med} exceeds 500.0`)
    assert.equal(h.result_hash_consistent, true, `${h.endpoint}: result_hash_consistent must be true`)
    assert.match(String(h.response_sha256 ?? ''), SHA256_RE, `${h.endpoint}: invalid response_sha256`)

    if (!byEndpoint.has(h.endpoint)) byEndpoint.set(h.endpoint, new Map())
    byEndpoint.get(h.endpoint).set(h.concurrency, h)
  }
  assert.equal(byEndpoint.size, 5, 'Expected 5 distinct HTTP endpoints')

  const equiv = data.http_concurrency_equivalence ?? {}
  for (const [ep, groups] of byEndpoint.entries()) {
    const c1 = groups.get(1)
    const c4 = groups.get(4)
    assert.ok(c1 && c4, `${ep}: missing concurrency 1 or 4`)
    assert.equal(c1.response_sha256, c4.response_sha256, `${ep}: concurrency 1 and 4 response hashes differ`)
    assert.equal(equiv[ep]?.equal, true, `${ep}: http_concurrency_equivalence.equal must be true`)
    assert.equal(equiv[ep]?.concurrency_1_sha256, c1.response_sha256)
    assert.equal(equiv[ep]?.concurrency_4_sha256, c4.response_sha256)
  }

  const cons = data.sql_http_consistency ?? {}
  assert.equal(cons.actor_identity_match, true, 'HTTP and SQL actor_id mismatch')
  assert.equal(cons.projects_match, true, 'Canonical SQL vs HTTP projects count mismatch')
  assert.equal(cons.project_resources_match, true, 'Canonical SQL vs HTTP project resources count mismatch')

  if (options.evidenceDir) {
    const backendLog = readFileSync(join(options.evidenceDir, 'rh025-backend.txt'), 'utf8')
    assert.match(backendLog, /\b9 passed\b/, 'Expected 9 passed in rh025-backend.txt')
    const demoSeed = JSON.parse(readFileSync(join(options.evidenceDir, 'rh025-demo-seed.txt'), 'utf8'))
    assert.equal(demoSeed.outcome, 'loaded', 'Expected demo seed outcome=loaded')
    assert.equal(demoSeed.profile, 'demo', 'Expected demo seed profile=demo')
    assert.equal(demoSeed.seed, 42, 'Expected demo seed=42')
    assert.equal(demoSeed.alembic_revision, '0032_secure_administration', 'Unexpected demo seed revision')
  }

  return `RH025_PERF_EVIDENCE sql=${Object.keys(sql).length} http=${http.length} endpoints=${byEndpoint.size} commit=${data.source_commit.slice(0, 12)}`
}

if (import.meta.url === `file:///${process.argv[1]?.replaceAll('\\', '/')}` || process.argv[1]?.endsWith('runtime-performance-evidence.mjs')) {
  const args = process.argv.slice(2)
  let jsonPath = ''
  let evidenceDir = ''
  let expectedCommit = ''
  for (let i = 0; i < args.length; i += 1) {
    if (args[i] === '--evidence-dir' && args[i + 1]) {
      evidenceDir = args[++i]
    } else if (args[i] === '--commit' && args[i + 1]) {
      expectedCommit = args[++i]
    } else if (!jsonPath) {
      jsonPath = args[i]
    }
  }
  assert.ok(jsonPath, 'Usage: runtime-performance-evidence.mjs <runtime-perf.json> [--evidence-dir <dir>] [--commit <sha>]')
  console.log(validatePerformanceJson(jsonPath, { evidenceDir, expectedCommit }))
}
