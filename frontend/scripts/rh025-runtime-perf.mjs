import { randomBytes } from 'node:crypto'
import { execFileSync, spawnSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..')

function run(program, args, options = {}) {
  const res = spawnSync(program, args, {
    cwd: root,
    encoding: 'utf8',
    maxBuffer: 32 * 1024 * 1024,
    ...options,
  })
  if (res.status !== 0) {
    throw new Error(`${program} ${args[0] ?? ''} failed (${res.status})`)
  }
  return res.stdout ?? ''
}

function base64UrlKey() {
  return randomBytes(32).toString('base64').replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '')
}

function sleep(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms)
}

const args = process.argv.slice(2)
let outPath = ''
let backendImage = ''
let demoSeedOut = ''
for (let i = 0; i < args.length; i += 1) {
  if (args[i] === '--image' && args[i + 1]) {
    backendImage = args[++i]
  } else if (args[i] === '--demo-seed-out' && args[i + 1]) {
    demoSeedOut = args[++i]
  } else if (!outPath) {
    outPath = args[i]
  }
}
if (!outPath) {
  console.error('Usage: node frontend/scripts/rh025-runtime-perf.mjs <output-json> [--image <backend-image>] [--demo-seed-out <seed-log>]')
  process.exit(2)
}

const id = randomBytes(6).toString('hex')
const project = `rh025perf-${id}`
const dbName = `researchhub_seed_rh025_${id}`
const ownerPw = randomBytes(18).toString('hex')
const appPw = randomBytes(18).toString('hex')
const credPw = randomBytes(18).toString('hex')
const signingKey = base64UrlKey()
const sourceCommit = execFileSync('git', ['-C', root, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim()

const tempDir = mkdtempSync(join(tmpdir(), `rh025perf-${id}-`))
const overrideFile = join(tempDir, 'override.yaml')
const overrideLines = [
  'services:',
  '  backend:',
  ...(backendImage ? [`    image: ${backendImage}`] : []),
  '    ports: !reset []',
]
writeFileSync(overrideFile, overrideLines.join('\n') + '\n', 'utf8')

const composeEnv = {
  ...process.env,
  POSTGRES_USER: 'researchhub',
  POSTGRES_PASSWORD: ownerPw,
  POSTGRES_DB: dbName,
  RH_APP_PASSWORD: appPw,
  RH_CREDENTIALS_PASSWORD: credPw,
  RH_AUTH_SIGNING_KEY: signingKey,
}

const composeBase = [
  'compose', '-p', project,
  '-f', 'compose.yaml',
  '-f', 'compose.runtime.yaml',
  '-f', overrideFile,
]

let ok = false
try {
  run('docker', [...composeBase, 'up', '-d', 'db'], { env: composeEnv })

  let dbReady = false
  for (let i = 0; i < 30; i += 1) {
    const chk = spawnSync('docker', [...composeBase, 'exec', '-T', 'db', 'pg_isready', '-U', 'researchhub', '-d', dbName], {
      cwd: root, env: composeEnv, encoding: 'utf8',
    })
    if (chk.status === 0) { dbReady = true; break }
    sleep(1000)
  }
  if (!dbReady) throw new Error('Isolated PostgreSQL 18.6 db did not become ready')

  const provisionSql = readFileSync(join(root, 'database', 'provision_roles.sql'), 'utf8')
  run('docker', [...composeBase, 'exec', '-T', 'db', 'psql', '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', dbName], {
    env: composeEnv, input: provisionSql,
  })

  const alterSql = `ALTER ROLE rh_app WITH LOGIN PASSWORD '${appPw}'; ALTER ROLE rh_credential_reader WITH LOGIN PASSWORD '${credPw}';\n`
  run('docker', [...composeBase, 'exec', '-T', 'db', 'psql', '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', dbName], {
    env: composeEnv, input: alterSql,
  })

  const ownerDsn = `postgresql+psycopg://researchhub:${ownerPw}@db:5432/${dbName}`
  const appDsn = `postgresql+psycopg://rh_app:${appPw}@db:5432/${dbName}`

  const runAsOwner = [
    ...composeBase, 'run', '--rm', '--no-deps',
    '-e', 'POSTGRES_USER=researchhub',
    '-e', `POSTGRES_PASSWORD=${ownerPw}`,
    '-e', `POSTGRES_DB=${dbName}`,
    '-e', `DATABASE_URL=${ownerDsn}`,
    'backend',
  ]

  run('docker', [...runAsOwner, 'alembic', '-c', '/opt/researchhub/database/alembic.ini', 'upgrade', 'head'], { env: composeEnv })
  const seedJson = run('docker', [...runAsOwner, 'python', '-m', 'app.seed', '--profile', 'demo', '--seed', '42', '--target', dbName], { env: composeEnv })
  if (demoSeedOut) {
    mkdirSync(dirname(resolve(demoSeedOut)), { recursive: true })
    writeFileSync(resolve(demoSeedOut), seedJson.trim() + '\n', 'utf8')
  }

  run('docker', [...composeBase, 'up', '-d', '--no-build', 'backend'], { env: composeEnv })

  let apiReady = false
  for (let i = 0; i < 30; i += 1) {
    const chk = spawnSync('docker', [
      ...composeBase, 'exec', '-T', 'backend', 'python', '-c',
      "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2).status)",
    ], { cwd: root, env: composeEnv, encoding: 'utf8' })
    if (chk.status === 0 && (chk.stdout ?? '').trim() === '200') { apiReady = true; break }
    sleep(1000)
  }
  if (!apiReady) throw new Error('Isolated FastAPI backend did not become ready')

  const leaderRow = run('docker', [
    ...composeBase, 'exec', '-T', 'db', 'psql', '-At', '-F', ',', '-U', 'researchhub', '-d', dbName, '-c',
    "SELECT pm.user_id, pm.project_id FROM public.project_members pm JOIN public.projects p ON p.id = pm.project_id JOIN public.users u ON u.id = pm.user_id WHERE pm.member_role = 'leader' AND u.is_active = true AND EXISTS (SELECT 1 FROM public.research_resources r WHERE r.project_id = pm.project_id) ORDER BY pm.project_id LIMIT 1;",
  ], { env: composeEnv }).trim().split(/\r?\n/).at(-1)
  const [leaderId, projectId] = leaderRow.split(',')

  const coordinatorId = run('docker', [
    ...composeBase, 'exec', '-T', 'db', 'psql', '-At', '-U', 'researchhub', '-d', dbName, '-c',
    "SELECT o.coordinator_id FROM public.opportunities o JOIN public.users u ON u.id = o.coordinator_id WHERE o.status = 'open' AND u.is_active = true ORDER BY o.id LIMIT 1;",
  ], { env: composeEnv }).trim().split(/\r?\n/).at(-1)

  const advisorId = run('docker', [
    ...composeBase, 'exec', '-T', 'db', 'psql', '-At', '-U', 'researchhub', '-d', dbName, '-c',
    "SELECT ms.advisor_id FROM public.mentor_sessions ms JOIN public.users u ON u.id = ms.advisor_id WHERE u.is_active = true ORDER BY ms.advisor_id LIMIT 1;",
  ], { env: composeEnv }).trim().split(/\r?\n/).at(-1)

  const token = run('docker', [
    ...composeBase, 'exec', '-T', 'backend', 'python', '-c',
    `import os; from app.auth.tokens import AccessTokens, signing_key; print(AccessTokens(signing_key(os.environ['AUTH_SIGNING_KEY'])).issue(int('${leaderId}')))`,
  ], { env: composeEnv }).trim().split(/\r?\n/).at(-1)

  const probeSource = readFileSync(join(root, 'backend', 'tools', 'rh025_runtime_perf.py'), 'utf8')
  const probeJson = run('docker', [
    ...composeBase, 'exec', '-T',
    '-e', `RH025_APP_DSN=${appDsn}`,
    '-e', `RH025_OWNER_DSN=${ownerDsn}`,
    '-e', `RH025_ACTOR_ID=${leaderId}`,
    '-e', `RH025_COORDINATOR_ACTOR_ID=${coordinatorId}`,
    '-e', `RH025_ADVISOR_ACTOR_ID=${advisorId}`,
    '-e', `RH025_PROJECT_ID=${projectId}`,
    '-e', 'RH025_API_URL=http://127.0.0.1:8000',
    '-e', `RH025_API_TOKEN=${token}`,
    '-e', `RH025_SOURCE_COMMIT=${sourceCommit}`,
    'backend', 'python', '-',
  ], { env: composeEnv, input: probeSource })

  const parsed = JSON.parse(probeJson)
  mkdirSync(dirname(resolve(outPath)), { recursive: true })
  writeFileSync(resolve(outPath), JSON.stringify(parsed, null, 2) + '\n', 'utf8')
  console.log(`RH025_RUNTIME_PERF commit=${sourceCommit} pg=${parsed.postgres_version.split(' ')[0]} revision=${parsed.alembic_revision} sql=${Object.keys(parsed.sql_queries).length} http=${parsed.http_endpoints.length} pass=${parsed.all_thresholds_passed}`)
  ok = parsed.all_thresholds_passed === true
} finally {
  spawnSync('docker', [...composeBase, 'down', '--volumes', '--remove-orphans'], {
    cwd: root, env: composeEnv, encoding: 'utf8',
  })
  rmSync(tempDir, { recursive: true, force: true })
}
if (!ok) process.exit(1)
