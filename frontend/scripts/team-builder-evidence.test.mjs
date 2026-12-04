import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'

const validator = fileURLToPath(new URL('./team-builder-evidence.mjs', import.meta.url))
const windows = fileURLToPath(new URL('../../docs/evidence/RH-019/windows/', import.meta.url))
const linux = fileURLToPath(new URL('../../docs/evidence/RH-019/final/', import.meta.url))
const success = /^[ \t]*(?:\u2713|ok)[ \t]+([12])[ \t]+e2e[\\/]team-builder\.spec\.ts:\d+:\d+[^\r\n]*$/gm
const validate = (folder, ...options) => spawnSync(process.execPath, [validator, folder, ...options], { encoding: 'utf8' })
function accepts(folder) {
  const result = validate(folder)
  assert.equal(result.status, 0, result.stderr || result.error?.message)
  assert.match(result.stdout, /RH019_EVIDENCE chromium_tests=2 responsive_checks=12 axe_scans=4 screenshots=3/)
}
function rejects(transform, expected) {
  const dir = mkdtempSync(join(tmpdir(), 'rh019-parser-test-'))
  try {
    for (const file of ['browser-results.txt', 'catalog.txt', 'revision.txt', 'services.txt', 'screenshots']) {
      cpSync(join(windows, file), join(dir, file), { recursive: true })
    }
    const log = join(dir, 'browser-results.txt')
    const original = readFileSync(log, 'utf8')
    const changed = transform(original)
    assert.notEqual(changed, original, 'Test mutation must change the fixture')
    writeFileSync(log, changed, 'utf8')
    const result = validate(dir)
    assert.equal(result.status, 1, result.stdout)
    assert.match(result.stderr, expected)
  } finally { rmSync(dir, { recursive: true, force: true }) }
}
test('RH-019 accepts the original Windows browser archive without changing its bytes', () => {
  const path = join(windows, 'browser-results.txt')
  const before = readFileSync(path)
  accepts(windows)
  assert.deepEqual(readFileSync(path), before)
})
test('RH-019 accepts original Linux browser evidence', () => accepts(linux))
test('RH-019 rejects missing, duplicate and wrong-spec success records', () => {
  const expected = /Two distinct Team Builder successes required/
  rejects(s => s.replace(success, (line, number) => number === '2' ? '' : line), expected)
  rejects(s => s.replace(success, (line, number) => number === '2' ? line.replace(/ok[ \t]+2/, 'ok 1') : line), expected)
  rejects(s => s.replace(success, (line, number) => number === '2' ? line.replace('team-builder.spec.ts', 'other.spec.ts') : line), expected)
})
test('RH-019 rejects failed or skipped runs and changed canonical score', () => {
  rejects(s => s.replace(/2 passed \([^\r\n]+\)(?![\s\S]*2 passed \()/, '2 failed (1s)'), /failed\|skipped/)
  rejects(s => s.replace(/2 passed \([^\r\n]+\)(?![\s\S]*2 passed \()/, '2 skipped (1s)'), /failed\|skipped/)
  rejects(s => s.replace('sql_http_ui=78.25', 'sql_http_ui=78.26'), /RH019_RECOMMENDATION/)
})


test('RH-019 selects the Team Builder spec even when three RH-020 groups follow it', () => {
  const dir = mkdtempSync(join(tmpdir(), 'rh020-team-builder-test-'))
  try {
    for (const file of ['catalog.txt', 'revision.txt', 'services.txt', 'screenshots']) {
      cpSync(join(windows, file), join(dir, file), { recursive: true })
    }
    const evidence = '../../docs/evidence/RH-020/'
    const extra = ['l61/browser-results.txt', 'l62/browser-results.txt']
      .map((name) => readFileSync(new URL(evidence + name, import.meta.url), 'utf8'))
      .map((log) => log.replaceAll('✓', 'ok').replaceAll('e2e/', 'e2e\\').replace(/\r?\n/g, '\r\n'))
    writeFileSync(join(dir, 'browser-results.txt'), [readFileSync(join(windows, 'browser-results.txt'), 'utf8'), ...extra].join('\r\n'))
    const result = validate(dir, '--with-rh020')
    assert.equal(result.status, 0, result.stderr)
    assert.match(result.stdout, /RH019_EVIDENCE chromium_tests=2/)
  } finally { rmSync(dir, { recursive: true, force: true }) }
})
