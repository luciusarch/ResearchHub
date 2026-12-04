import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const [base, state] = process.argv.slice(2)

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
  console.log('RH020_TCP live=200 ready=200 login=200 auth_me=200 restricted_actor_verified=true')
} catch (error) {
  console.error('RH020_TCP preflight failed (' + error.name + ')')
  process.exitCode = 1
}
