import { redactBrowserOutput, safeTestFailure } from './browser-safe-output.mjs'
import { browserRevision, checkBrowserCatalog } from './browser-schema.mjs'
import { randomBytes } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../..', import.meta.url))
const frontend = join(root, 'frontend')
const run = randomBytes(6).toString('hex')
const project = `rh014-${run}`
const output = resolve(process.argv[2] ?? join(tmpdir(), `${project}-evidence`))
mkdirSync(output, { recursive: true })
const scratch = mkdtempSync(join(tmpdir(), `${project}-`))
const composeEnv = join(scratch, 'compose.env')
writeFileSync(composeEnv, '', { encoding: 'utf8', mode: 0o600 })

function port(name, fallback) {
  const value = Number(process.env[name] ?? fallback)
  if (!Number.isInteger(value) || value < 1024 || value > 65535) throw new Error('Invalid acceptance port')
  return String(value)
}

const env = {
  ...process.env,
  APP_ENV: 'development',
  POSTGRES_DB: `researchhub_seed_rh013_${run}`,
  POSTGRES_USER: 'researchhub',
  POSTGRES_PASSWORD: randomBytes(32).toString('base64url'),
  RH_APP_PASSWORD: randomBytes(32).toString('base64url'),
  RH_CREDENTIALS_PASSWORD: randomBytes(32).toString('base64url'),
  RH_AUTH_SIGNING_KEY: randomBytes(32).toString('base64url'),
  BACKEND_PORT: port('RH014_BACKEND_PORT', 18025),
  FRONTEND_PORT: port('RH014_FRONTEND_PORT', 15139),
  VITE_API_BASE_URL: '',
  ALLOWED_ORIGINS: JSON.stringify([
    `http://127.0.0.1:${port('RH014_FRONTEND_PORT', 15139)}`,
    `http://localhost:${port('RH014_FRONTEND_PORT', 15139)}`,
  ]),
}

const rh025 = process.env.RH025_ACCEPTANCE === '1'
const rh025Focus = process.env.RH025_FOCUS === '1'
const rh024 = rh025 || process.env.RH024_ACCEPTANCE === '1'
const rh024Focus = process.env.RH024_FOCUS === '1'
const rh023 = rh024 || process.env.RH023_ACCEPTANCE === '1'
const rh023Focus = process.env.RH023_FOCUS === '1'
const rh022 = rh023 || process.env.RH022_ACCEPTANCE === '1'
const rh022Focus = process.env.RH022_FOCUS === '1'
const rh021 = rh022 || process.env.RH021_ACCEPTANCE === '1'
if (rh022Focus && (rh021 || process.env.RH021_FOCUS || process.env.RH020_FOCUS)) throw new Error('Conflicting Observatory acceptance modes')
const rh021Focus = process.env.RH021_FOCUS
if (rh021Focus && (rh021 || !['canonical', 'changes', 'both'].includes(rh021Focus))) throw new Error('Unknown RH-021 focus')
const rh020 = rh021 || process.env.RH020_ACCEPTANCE === '1'
const rh020Focus = process.env.RH020_FOCUS
if (rh020Focus && (rh020 || !['library', 'mentor', 'both'].includes(rh020Focus))) {
  throw new Error('Unknown or conflicting RH-020 acceptance mode')
}
const includeTeamBuilder = rh020 || rh024Focus || rh025Focus || process.env.RH019_ACCEPTANCE === '1'
const includeBudget = rh020 || rh024Focus || rh025Focus || process.env.RH018_ACCEPTANCE === '1'
const includeWorkspace = includeBudget || process.env.RH017_ACCEPTANCE === '1'
const includeWorkflow = includeWorkspace || process.env.RH016_ACCEPTANCE === '1'
const includeDashboard = includeWorkflow || process.env.RH015_ACCEPTANCE === '1'
const reuse = process.env.RH014_COMPOSE_OVERRIDE
const base = ['compose', '--env-file', composeEnv, '-p', project, '-f', 'compose.yaml']
if (reuse) base.push('-f', resolve(reuse))
const runtime = [...base, '-f', 'compose.runtime.yaml']
const secrets = [env.POSTGRES_PASSWORD, env.RH_APP_PASSWORD, env.RH_CREDENTIALS_PASSWORD, env.RH_AUTH_SIGNING_KEY]
const psql = ['exec', '-T', 'db', 'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', env.POSTGRES_USER, '-d', env.POSTGRES_DB]
const alembic = ['exec', '-T', 'backend', 'alembic', '-c', '../database/alembic.ini']

function redact(value) {
  return redactBrowserOutput(value, secrets)
}

function call(description, command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: root, env, encoding: 'utf8', timeout: 180_000, maxBuffer: 6_000_000, ...options,
  })
  if (result.status !== 0) {
    const detail = options.diagnosticFile ? safeTestFailure((result.stdout ?? '') + '\n' + (result.stderr ?? '')) : ''
    if (options.diagnosticFile) note(options.diagnosticFile, detail + '\n')
    throw new Error(`${description} failed (${result.error?.code ?? result.status})\n${detail}`)
  }
  return result.stdout
}

const docker = (stage, args, options) => call(stage, 'docker', args, options)
function note(file, text) {
  writeFileSync(join(output, file), redact(text), 'utf8')
}

try {
  note('commit.txt', call('Record checked-out commit', 'git', ['rev-parse', 'HEAD']))
  docker('Compose configuration', [...base, 'config', '--quiet'])
  docker('Isolated bootstrap', [...base, 'up', ...(reuse ? ['--no-build'] : ['--build']), '-d', '--wait', '--wait-timeout', '120'])
  docker('Manage fixture roles', [...base, ...psql], { input: readFileSync(join(root, 'database/provision_roles.sql'), 'utf8') })
  docker('Install existing migrations', [...base, ...alembic, 'upgrade', 'head'])
  const revision = docker('Check migration head', [...base, ...alembic, 'current', '--check-heads'])
  const drift = docker('Check schema drift', [...base, ...alembic, 'check'])
  const fixtureRevision = browserRevision(revision + drift)
  if ((rh022 || rh022Focus) && process.env.RH022_VERIFY_BACKEND === '1') {
    const result = docker('Verify Observatory against disposable PostgreSQL', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', 'backend',
      'python', '-m', 'pytest', '-q', '-s', '-rA', '--tb=no', 'tests/core_api/test_observatory.py',
    ], { diagnosticFile: 'rh022-backend.txt' })
    note('rh022-backend.txt', result)
  }
  if ((rh023 || rh023Focus) && process.env.RH023_VERIFY_BACKEND === '1') {
    const result = docker('Verify Administration against disposable PostgreSQL', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', 'backend',
      'python', '-m', 'pytest', '-q', '-s', '-rA', '--tb=no', 'tests/core_api/test_administration.py',
    ], { diagnosticFile: 'rh023-backend.txt' })
    note('rh023-backend.txt', result)
  }
  if ((rh025 || rh025Focus) && process.env.RH025_VERIFY_BACKEND === '1') {
    const result = docker('Verify RH-025 Security Acceptance against disposable PostgreSQL', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', 'backend',
      'python', '-m', 'pytest', '-q', '-s', '-rA', '--tb=no', 'tests/core_api/test_security_acceptance.py',
    ], { diagnosticFile: 'rh025-backend.txt' })
    note('rh025-backend.txt', result)
  }
  note('revision.txt', revision + drift)
  docker('Prepare synthetic identities', [
    ...base, 'exec', '-T', '-e', 'APP_ENV=testing', '-e', 'PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests',
    'backend', 'python', '-m', 'core_api.runtime_smoke', 'prepare', '--database', env.POSTGRES_DB, '--state', '/tmp/rh014-fixture.json',
  ], { privateResult: true })
  if (includeDashboard) {
    docker('Prepare synthetic dashboard relationships', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', '-e', 'PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests',
      'backend', 'python', '-m', 'core_api.dashboard_fixture', '--database', env.POSTGRES_DB, '--state', '/tmp/rh014-fixture.json',
    ])
  }
  if (includeWorkflow) {
    docker('Prepare synthetic opportunity workflow', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', '-e', 'PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests',
      'backend', 'python', '-m', 'core_api.opportunity_fixture', '--database', env.POSTGRES_DB, '--state', '/tmp/rh014-fixture.json',
    ])
  }
  if (includeWorkspace) {
    docker('Prepare synthetic project workspace', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', '-e', 'PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests',
      'backend', 'python', '-m', 'core_api.workspace_fixture', '--database', env.POSTGRES_DB, '--state', '/tmp/rh014-fixture.json',
    ])
  }
  if (includeBudget) {
    docker('Prepare isolated budgets and financial scenarios', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', '-e', 'PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests',
      'backend', 'python', '-m', 'core_api.budget_fixture', '--database', env.POSTGRES_DB, '--state', '/tmp/rh014-fixture.json',
    ])
  }
  if (includeTeamBuilder) {
    docker('Prepare isolated recommendation actors', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', '-e', 'PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests',
      'backend', 'python', '-m', 'core_api.team_builder_fixture', '--database', env.POSTGRES_DB, '--state', '/tmp/rh014-fixture.json',
    ])
  }
  if (rh020 || rh020Focus || rh021Focus || rh022Focus || rh023Focus || rh024Focus || rh025Focus) {
    const modules = (rh021 || rh024Focus || rh025Focus) ? ['library', 'mentor', 'analytics'] : rh021Focus || rh022Focus || rh023Focus ? ['analytics'] : rh020Focus && rh020Focus !== 'both' ? [rh020Focus] : ['library', 'mentor']
    if (rh023 || rh023Focus || rh024Focus || rh025Focus) modules.push('administration')
    docker('Prepare isolated module fixtures', [
      ...base, 'exec', '-T', '-e', 'APP_ENV=testing', '-e', 'PYTHONPATH=/opt/researchhub/backend:/opt/researchhub/backend/tests',
      'backend', 'python', '-m', 'core_api.rh020_fixture', '--database', env.POSTGRES_DB, '--state', '/tmp/rh014-fixture.json',
      ...modules.flatMap((module) => ['--module', module]),
    ])
  }
  const fixture = docker('Read private browser fixture', [...base, 'exec', '-T', 'backend', 'cat', '/tmp/rh014-fixture.json'],
    { privateResult: true })
  const state = join(scratch, 'identity.json')
  const parsed = JSON.parse(fixture)
  for (const actor of Object.values(parsed.actors)) secrets.push(actor.password, actor.email)
  writeFileSync(state, fixture, { mode: 0o600 })
  chmodSync(state, 0o600)
  docker('Remove container fixture credentials', [...base, 'exec', '-T', 'backend', 'rm', '/tmp/rh014-fixture.json'])
  docker('Enable restricted synthetic logins', [...base, ...psql], {
    input: `ALTER ROLE rh_app LOGIN PASSWORD '${env.RH_APP_PASSWORD}';\n`
      + `ALTER ROLE rh_credential_reader LOGIN PASSWORD '${env.RH_CREDENTIALS_PASSWORD}';\n`,
    privateResult: true,
  })
  docker('Restricted Compose configuration', [...runtime, 'config', '--quiet'])
  docker('Start restricted runtime', [...runtime, 'up', '--no-build', '-d', '--wait', '--wait-timeout', '100'])

  const catalog = docker('Inspect runtime catalog', [...runtime, ...psql],
    { input: readFileSync(join(root, 'database/inspect_authentication.sql'), 'utf8') })
  checkBrowserCatalog(catalog, fixtureRevision)
  note('catalog.txt', catalog)
  const health = docker('Check three healthy services', [...runtime, 'ps', '--format', '{{.Service}} {{.Health}}'])
  if (!['backend', 'db', 'frontend'].every((service) => health.split(/\r?\n/).includes(`${service} healthy`))) {
    throw new Error('Expected three healthy Compose services')
  }
  note('services.txt', health)

  if (rh020 || rh020Focus || rh021Focus || rh022Focus || rh023Focus || rh024Focus || rh025Focus) {
    if (fixtureRevision !== '0032_secure_administration') throw new Error('Unexpected RH-020 acceptance revision')
    const identities = [['rh_app', env.RH_APP_PASSWORD], ['rh_credential_reader', env.RH_CREDENTIALS_PASSWORD]]
    const observed = identities.map(([role, password]) => {
      const line = docker('Verify restricted database LOGIN', ['exec', '-e', 'PGPASSWORD', `${project}-db-1`,
        'psql', '-XqAt', '-h', '127.0.0.1', '-U', role, '-d', env.POSTGRES_DB, '-c', 'SELECT session_user, current_user'],
      { env: { ...env, PGPASSWORD: password }, privateResult: true }).trim()
      if (line !== `${role}|${role}`) throw new Error('Unexpected restricted database LOGIN identity')
      return line
    }).join('\n')
    const verified = call('Verify direct TCP API', process.execPath, [
      join(frontend, 'scripts/rh020-preflight.mjs'), `http://127.0.0.1:${env.BACKEND_PORT}`, state, output,
    ])
    const [tcp, contract] = verified.trim().split(/\r?\n/)
    note('runtime.txt', observed + '\n' + tcp + '\n')
    note('openapi-verification.txt', contract + '\n')
  }

  const browserEnv = {
    ...process.env, RH014_BASE_URL: `http://127.0.0.1:${env.FRONTEND_PORT}`,
    RH014_FIXTURE_FILE: state, RH014_EVIDENCE_DIR: output, RH014_PROJECT: project,
    RH014_DATABASE: env.POSTGRES_DB, RH014_TEST_OUTPUT: join(scratch, 'playwright'),
  }
  delete browserEnv.NO_COLOR
  function runBrowser(specs) {
    const report = spawnSync(process.execPath, ['node_modules/@playwright/test/cli.js', 'test', ...specs], {
      cwd: frontend, encoding: 'utf8', timeout: 150_000, maxBuffer: 5_000_000, env: browserEnv,
    })
    const raw = (report.stdout ?? '') + '\n' + (report.stderr ?? '')
    const summary = report.status === 0 ? redact(raw) : safeTestFailure(raw) + '\n'
    return { summary, status: report.status, error: report.error?.code }
  }
  const suites = [includeDashboard ? ['foundation.spec.ts', 'dashboard.spec.ts'] : ['foundation.spec.ts']]
  if (includeWorkflow) suites.push(['opportunities.spec.ts'])
  if (includeWorkspace) suites.push(['workspace.spec.ts'])
  if (includeBudget) suites.push(['budgets.spec.ts', '--grep', '@budget-browser'], ['budgets.spec.ts', '--grep', '@budget-integrity'])
  if (includeTeamBuilder) suites.push(['team-builder.spec.ts'])
  const focused = {
    library: [['library.spec.ts']],
    mentor: [['mentor.spec.ts', '--grep', '@mentor-write'], ['mentor.spec.ts', '--grep', '@mentor-read']],
  }
  const allRh020 = [...focused.library, ...focused.mentor]
  const analyticsGroups = ['canonical', 'changes'].filter((group) => rh021 || rh021Focus === 'both' || rh021Focus === group)
    .map((group) => ['analytics.spec.ts', '--grep', '@' + group])
  const observatoryGroups = rh022 || rh022Focus ? [['observatory.spec.ts']] : []
  const administrativeGroups = rh023 || rh023Focus ? [['administration.spec.ts', '--grep', '@admin-commands'], ['administration.spec.ts', '--grep', '@admin-security']] : []
  const coreE2eGroups = rh024 || rh024Focus ? [['core-e2e.spec.ts', '--grep', '@e2e-lifecycle'], ['core-e2e.spec.ts', '--grep', '@e2e-governance']] : []
  const securityGroups = rh025 || rh025Focus ? [['security-acceptance.spec.ts', '--grep', '@rh025-security']] : []
  const runGroups = rh025Focus ? securityGroups : rh024Focus ? coreE2eGroups : rh023Focus ? administrativeGroups : rh022Focus ? observatoryGroups : rh021Focus ? analyticsGroups : rh020
    ? [...suites, ...allRh020, ...analyticsGroups, ...observatoryGroups, ...administrativeGroups, ...coreE2eGroups, ...securityGroups]
    : rh020Focus === 'both' ? allRh020 : rh020Focus ? focused[rh020Focus] : suites
  const summaries = []
  for (const specs of runGroups) {
    if (summaries.length) {
      // Each group gets a fresh per-process login budget with the same restricted database.
      docker('Restart isolated API between browser groups', [...runtime, 'restart', 'backend'])
      docker('Wait for restricted runtime to recover', [...runtime, 'up', '--no-build', '-d', '--wait', '--wait-timeout', '100'])
    }
    const report = runBrowser(specs)
    summaries.push(report.summary)
    note('browser-results.txt', summaries.join('\n'))
    process.stdout.write(report.summary)
    if (report.status !== 0) throw new Error(`Browser acceptance for ${specs.join(', ')} failed (${report.error ?? report.status})`)
  }
  console.log(`RH014_BROWSER project=${project} evidence=${output}`)
} catch (error) {
  console.error(redact(error.message))
  process.exitCode = 1
} finally {
  try { docker('Remove isolated browser containers and volume', [...base, 'down', '--volumes']) }
  catch (error) { console.error(redact(error.message)); process.exitCode = 1 }
  rmSync(scratch, { recursive: true, force: true })
}
