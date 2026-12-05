import assert from 'node:assert/strict'
import test from 'node:test'
import { redactBrowserOutput, safeTestFailure } from './browser-safe-output.mjs'

test('failed acceptance retains test and HTTP diagnosis without private traceback', () => {
  const input = [
    'FAILED tests/core_api/test_observatory.py::test_observatory_role_revocation[very-private]',
    '  1) e2e/core-e2e.spec.ts:285:85 › core e2e @e2e-lifecycle',
    'FRH022_HTTP test=role_revocation status=503 code=evidence_unavailable',
    "E {'Authorization': 'Bearer cut-token-fragment",
    'E eyJhbGciOiJIUzI1NiIsInR5cCI6',
    'E postgresql://user:secret@db/example',
    'E password=sample-secret',
    '1 failed, 1 warning in 2.01s',
  ].join('\r\n')
  assert.equal(safeTestFailure(input), [
    'FAILED tests/core_api/test_observatory.py::test_observatory_role_revocation',
    'Browser test location e2e/core-e2e.spec.ts:285:85',
    'RH022_HTTP test=role_revocation status=503 code=evidence_unavailable',
    '1 failed, 1 warning in 2.01s',
  ].join('\n'))
})

test('acceptance output redacts credential-bearing lines and retains safe regression markers', () => {
  const input = 'Authorization: Bearer partial\npostgresql://user:pass@db\nsecret-value\nRH014_SECURITY history_bearer=false'
  assert.equal(redactBrowserOutput(input, ['secret-value']),
    '[redacted credential-bearing line]\n[redacted credential-bearing line]\n[redacted]\nRH014_SECURITY history_bearer=false')
})
