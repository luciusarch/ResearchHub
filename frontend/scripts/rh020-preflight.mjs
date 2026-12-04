import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { join } from 'node:path'
import { readFileSync, writeFileSync } from 'node:fs'

const [base, state, evidence] = process.argv.slice(2)

async function request(path, options, status = 200) {
  const response = await fetch(new URL(path, base), { ...options, signal: AbortSignal.timeout(7000) })
  assert.equal(response.status, status, path)
  return response.json()
}

try {
  assert.deepEqual(await request('/health/live'), { status: 'alive' })
  assert.deepEqual(await request('/health/ready'), { status: 'ready' })
  const fixture = JSON.parse(readFileSync(state, 'utf8'))
  const actor = fixture.library ? 'library-leader' : 'mentor-leader'
  const login = await request('/api/v1/auth/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(fixture.actors[actor]),
  })
  assert.ok(login.access_token)
  const me = await request('/api/v1/auth/me', { headers: { Authorization: 'Bearer ' + login.access_token } })
  if (fixture.library) assert.equal(String(me.id), fixture.library.leader)
  assert.ok(Number.isSafeInteger(me.id) && me.id > 0)
  assert.ok(me.is_active && me.roles.includes('student'))
  const contract = await fetch(new URL('/openapi.json', base), { signal: AbortSignal.timeout(7000) })
  assert.equal(contract.status, 200)
  const raw = await contract.text()
  const schema = JSON.parse(raw)
  const snapshot = (name) => JSON.parse(readFileSync(new URL('../../docs/evidence/RH-020/' + name, import.meta.url), 'utf8'))
  const expected = snapshot('openapi.json')
  assert.deepEqual(schema, expected)
  const inventory = snapshot('endpoint-inventory.json')
  const operations = Object.values(schema.paths).flatMap((path) => Object.values(path)).filter((operation) => operation.operationId)
  assert.equal(operations.length, 51)
  assert.equal(inventory.product_operations, 46)
  const generated = inventory.operations.filter((entry) => entry.path.startsWith('/api/v1/')).length
  assert.equal(generated, 48)
  writeFileSync(join(evidence, 'openapi-live.json'), raw)
  const hash = createHash('sha256').update(raw).digest('hex')
  console.log('RH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true')
  console.log(`RH020_OPENAPI live=200 products=46 generated=48 operations=51 semantic_drift=0 sha256=${hash}`)
} catch (error) {
  console.error('RH020_TCP preflight failed (' + error.name + ')')
  process.exitCode = 1
}
