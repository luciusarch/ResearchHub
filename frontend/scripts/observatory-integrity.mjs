/** Read-only preflight shared by Windows acceptance and GitHub CI. */
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../..', import.meta.url))
const hash = (bytes) => createHash('sha256').update(bytes).digest('hex')
let checked = 0

function original(path) {
  const git = (...args) => execFileSync('git', args, { cwd: root, encoding: 'utf8' }).trim()
  assert.equal(git('hash-object', '--no-filters', '--', path), git('rev-parse', `HEAD:${path}`),
    `Working bytes differ from HEAD for ${path}; verify checkout attributes.`)
  checked++
  return readFileSync(new URL(path, new URL('../..', import.meta.url)))
}

function verify() {
  const packagePath = 'backend/app/api/product/observatory_evidence'
  const archived = original(packagePath + '.json')
  assert.equal(hash(archived), original(packagePath + '.sha256').toString('ascii').trim(),
    'Observatory package SHA-256 mismatch')
  assert.equal(JSON.parse(archived).cases.length, 480)

  for (const base of ['docs/evidence/RH-011/', 'docs/evidence/RH-011/windows/full/']) {
    const manifest = JSON.parse(original(base + 'manifest.json'))
    assert.equal(manifest.schema_version, 1)
    const seen = new Set()
    for (const { path, sha256 } of manifest.artifacts) {
      assert.match(path, /^[A-Za-z0-9][A-Za-z0-9_.-]*$/)
      assert.ok(!seen.has(path), `Duplicate manifest entry ${path}`)
      seen.add(path)
      if (base === 'docs/evidence/RH-011/' && path === 'progress.md') continue
      assert.equal(hash(original(base + path)), sha256, `Manifest SHA-256 mismatch for ${base + path}`)
    }
  }
  console.log(`RH022_INTEGRITY blobs=${checked} cases=480 package_sha256=${hash(archived)}`)
}

try {
  verify()
} catch (error) {
  console.error(`RH022_INTEGRITY failed: ${error.message.split('\n')[0]}`)
  process.exitCode = 1
}
