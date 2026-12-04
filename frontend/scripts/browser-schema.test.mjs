import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { assertTeamBuilderRevision, browserRevision, checkBrowserCatalog } from './browser-schema.mjs'

const contextRevision = '0026_team_builder_context'
const libraryRevision = '0027_library_resource_commands'
const drift = 'No new upgrade operations detected.'
const catalog = [
  'PostgreSQL 18.6',
  'rh_app|t|f|f|f|f|f|f',
  'rh_credential_reader|t|f|f|f|f|f|f',
  'version_num', contextRevision,
  'force_rls_tables', '20',
  'policies', '83',
  'indexes', '33',
  'business_procedures', '5',
  'reporting_views', '9',
  'canonical_business_functions', '7',
  'managed_roles', '10',
  'protected_consent_tables', '1',
].join('\n')

test('accepts current and historical browser revisions', () => {
  for (const revision of ['0022_authentication_access', '0024_recommendation_scoring',
    '0025_team_builder_reads', contextRevision, libraryRevision]) {
    assert.equal(browserRevision(`${revision} (head)\r\n${drift}\r\n`), revision)
  }
  checkBrowserCatalog(catalog, contextRevision)
  checkBrowserCatalog(catalog.replace(contextRevision, libraryRevision)
    .replace('policies\n83', 'policies\n87').replace('business_procedures\n5', 'business_procedures\n7'),
  libraryRevision)
  assertTeamBuilderRevision(contextRevision)
  assertTeamBuilderRevision(libraryRevision)
  assert.throws(() => assertTeamBuilderRevision('0025_team_builder_reads'), /migration head/)
  const archived = readFileSync(new URL('../../docs/evidence/RH-018/catalog.txt', import.meta.url), 'utf8')
  checkBrowserCatalog(archived, '0022_authentication_access')
})

test('rejects wrong revision, schema drift and changed catalog values', () => {
  assert.throws(() => browserRevision(`0027_unknown (head)\n${drift}`), /migration head/)
  assert.throws(() => browserRevision(`${contextRevision} (head)\nSchema drift`))
  for (const [heading, value] of [
    ['version_num', contextRevision], ['force_rls_tables', '20'], ['policies', '83'], ['indexes', '33'],
    ['business_procedures', '5'], ['reporting_views', '9'], ['canonical_business_functions', '7'],
    ['managed_roles', '10'], ['protected_consent_tables', '1'],
  ]) {
    assert.throws(() => checkBrowserCatalog(catalog.replace(`${heading}\n${value}`, `${heading}\n0`),
      contextRevision), new RegExp(heading))
  }
})
