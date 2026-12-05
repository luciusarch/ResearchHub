import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import test from 'node:test'

const checker = 'frontend/scripts/api-contract.mjs'
const artifact = 'frontend/src/api/generated.ts'
const openapi = 'docs/evidence/RH-023/openapi.json'
const inventory = 'docs/evidence/RH-023/endpoint-inventory.json'
const source = new URL('../../', import.meta.url)
const canonical = readFileSync(new URL(artifact, source), 'utf8').replaceAll('\r\n', '\n')
const drift = /Generated API contract differs/

function fixture(t) {
  const directory = mkdtempSync(join(tmpdir(), 'rh014-contract-'))
  t.after(() => rmSync(directory, { recursive: true, force: true }))
  for (const file of [checker, openapi, inventory]) {
    const target = join(directory, file)
    mkdirSync(dirname(target), { recursive: true })
    copyFileSync(new URL(file, source), target)
  }
  const target = join(directory, artifact)
  mkdirSync(dirname(target), { recursive: true })
  return {
    target,
    inventory: join(directory, inventory),
    openapi: join(directory, openapi),
    run(...args) {
      const result = spawnSync(process.execPath, [checker, ...args], {
        cwd: directory, timeout: 5000, encoding: 'utf8',
      })
      assert.ifError(result.error)
      assert.equal(result.signal, null)
      return result
    },
  }
}

function assertCheck(sample, content, expectedStatus, expectedMessage) {
  writeFileSync(sample.target, content, 'utf8')
  const result = sample.run('--check')
  assert.equal(result.status, expectedStatus, result.stderr)
  assert.match(result.stdout + result.stderr, expectedMessage)
  assert.deepEqual(readFileSync(sample.target), Buffer.from(content), '--check must preserve exact input bytes')
}

test('the committed LF contract passes without a rewrite', (t) => {
  assertCheck(fixture(t), canonical, 0, /drift=0/)
})

test('RH-021 adds two operations and preserves the original operations and schemas', () => {
  const load = path => JSON.parse(readFileSync(new URL(path, source), 'utf8'))
  const historical = load('docs/evidence/RH-020/openapi.json')
  const current = load('docs/evidence/RH-021/openapi.json')
  const operations = document => Object.values(document.paths).reduce((total, methods) =>
    total + Object.keys(methods).length, 0)
  assert.equal(operations(historical), 51)
  assert.equal(operations(current), 53)
  for (const [path, methods] of Object.entries(historical.paths)) {
    for (const [method, operation] of Object.entries(methods)) {
      assert.deepEqual(current.paths[path][method], operation, `${method} ${path}`)
    }
  }
  for (const [name, schema] of Object.entries(historical.components.schemas)) {
    assert.deepEqual(current.components.schemas[name], schema, name)
  }
  assert.deepEqual(current.components.securitySchemes, historical.components.securitySchemes)
})

test('RH-022 adds three read operations and preserves the RH-021 contract', () => {
  const before = JSON.parse(readFileSync(new URL('docs/evidence/RH-021/openapi.json', source)))
  const after = JSON.parse(readFileSync(new URL('docs/evidence/RH-022/openapi.json', source)))
  for (const [path, operations] of Object.entries(before.paths)) assert.deepEqual(after.paths[path], operations)
  for (const [name, schema] of Object.entries(before.components.schemas)) assert.deepEqual(after.components.schemas[name], schema)
  const additions = Object.keys(after.paths).filter((path) => !Object.hasOwn(before.paths, path))
  assert.deepEqual(additions, ['/api/v1/observatory/benchmarks', '/api/v1/observatory/catalog', '/api/v1/observatory/plans/{scenario_id}'])
  for (const path of additions) {
    assert.deepEqual(Object.keys(after.paths[path]), ['get'])
    assert.deepEqual(after.paths[path].get.security, [{ BearerAuth: [] }])
  }
})

test('the equivalent CRLF contract passes and preserves CRLF bytes', (t) => {
  const windows = canonical.replaceAll('\n', '\r\n')
  assert.notEqual(windows, canonical)
  assertCheck(fixture(t), windows, 0, /drift=0/)
})

const driftCases = {
  field: (content) => content.replace('display_name: string', 'display_title: string'),
  type: (content) => content.replace('id: number; is_active', 'id: string; is_active'),
  enum: (content) => content.replace('"planning" | "active"', '"draft" | "active"'),
  'missing operation': (content) => content.replace(/^  create_project: \["POST".*\n/m, ''),
  'operation metadata': (content) => content.replace('"/api/v1/dashboard/summary",200', '"/api/v1/dashboard/summary",201'),
  'trailing content': (content) => content + '// unexpected\n',
}

for (const [label, change] of Object.entries(driftCases)) {
  test(`rejects ${label} drift in a CRLF checkout without rewriting it`, (t) => {
    const changed = change(canonical)
    assert.notEqual(changed, canonical, 'The fixture must introduce drift')
    assertCheck(fixture(t), changed.replaceAll('\n', '\r\n'), 1, drift)
  })
}

test('rejects spaces, tabs, bare CR and trailing whitespace outside CRLF conversion', (t) => {
  const sample = fixture(t)
  for (const changed of [
    canonical.replace('  Identity:', '   Identity:'),
    canonical.replace('  Identity:', '\tIdentity:'),
    canonical.replace('\n', '\r'),
    canonical + ' \n',
  ]) {
    assert.notEqual(changed, canonical)
    assertCheck(sample, changed, 1, drift)
  }
})

test('rejects a source inventory mismatch even with an exact generated contract', (t) => {
  const sample = fixture(t)
  const fixtureInventory = JSON.parse(readFileSync(sample.inventory, 'utf8'))
  const entry = fixtureInventory.operations.find((item) => item.operation_id === 'get_dashboard_summary')
  assert.equal(entry.authenticated, true)
  entry.authenticated = false
  writeFileSync(sample.inventory, JSON.stringify(fixtureInventory), 'utf8')
  assertCheck(sample, canonical, 1, /Unexpected inventory of products or authentication operations/)
})

test('explicit generation still emits the committed canonical LF bytes', (t) => {
  const sample = fixture(t)
  writeFileSync(sample.target, canonical.replaceAll('\n', '\r\n'), 'utf8')
  const result = sample.run()
  assert.equal(result.status, 0, result.stderr)
  assert.deepEqual(readFileSync(sample.target), Buffer.from(canonical))
})

test('emits the finite sparse status dictionary type and runtime metadata', (t) => {
  const sample = fixture(t)
  assert.equal(sample.run().status, 0)
  const output = readFileSync(sample.target, 'utf8')
  assert.match(output, /visible_projects_by_status: Partial<Record<"planning" \| "active" \| "completed" \| "archived", number>>/)
  assert.ok(output.includes('["visible_projects_by_status",true,["dictionary",["planning","active","completed","archived"],["integer"]]]'))
  assert.ok(output.includes('["object",[["id",true,["string"]]]') || output.includes('["object",[["project_id",true,["string"]]]]'))
})

test('rejects an unbounded or mixed dictionary instead of silently emitting an empty object', (t) => {
  const sample = fixture(t)
  const document = JSON.parse(readFileSync(sample.openapi, 'utf8'))
  const status = document.components.schemas.Dashboard.properties.visible_projects_by_status
  for (const extra of [{ propertyNames: undefined }, { properties: { fixed: { type: 'integer' } } }]) {
    Object.assign(status, { propertyNames: { enum: ['active'] } }, extra)
    writeFileSync(sample.openapi, JSON.stringify(document))
    const result = sample.run('--check')
    assert.equal(result.status, 1)
    assert.match(result.stderr, /Unsupported OpenAPI dictionary shape/)
  }
})

test('RH-023 adds seven secured operations and extends only audit event metadata', () => {
  const before = JSON.parse(readFileSync(new URL('docs/evidence/RH-022/openapi.json', source)))
  const after = JSON.parse(readFileSync(new URL(openapi, source)))
  const eventPath = '/api/v1/admin/audit-events'
  const stripEnum = (value, previous) => {
    if (!value || typeof value !== 'object') return
    if (value.enum && previous?.enum) value.enum = value.enum.filter((item) => previous.enum.includes(item))
    for (const [key, child] of Object.entries(value)) stripEnum(child, previous?.[key])
  }
  stripEnum(after.paths[eventPath], before.paths[eventPath])
  stripEnum(after.components.schemas.AuditEvent, before.components.schemas.AuditEvent)
  for (const [path, operations] of Object.entries(before.paths)) assert.deepEqual(after.paths[path], operations)
  for (const [name, schema] of Object.entries(before.components.schemas)) assert.deepEqual(after.components.schemas[name], schema)
  const additions = Object.entries(after.paths).filter(([path]) => !Object.hasOwn(before.paths, path))
  assert.equal(additions.length, 7)
  for (const [, methods] of additions) {
    for (const operation of Object.values(methods)) assert.deepEqual(operation.security, [{ BearerAuth: [] }])
  }
})
