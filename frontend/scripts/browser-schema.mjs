import assert from 'node:assert/strict'

const inventories = {
  '0022_authentication_access': [71, 5],
  '0024_recommendation_scoring': [83, 7],
  '0025_team_builder_reads': [83, 7, 10, 1],
  '0026_team_builder_context': [83, 7, 10, 1],
  '0027_library_resource_commands': [87, 7, 10, 1, 7],
  '0028_mentor_session_commands': [91, 8, 10, 1, 11],
  '0029_library_version_read': [91, 8, 10, 1, 11],
  '0032_secure_administration': [98, 9, 10, 1, 14],
  '0031_observatory_revision_read': [91, 8, 10, 1, 11],
  '0030_library_runtime_contract': [91, 8, 10, 1, 11],
}

export function assertTeamBuilderRevision(revision) {
  assert.ok([
    '0026_team_builder_context', '0027_library_resource_commands', '0028_mentor_session_commands',
    '0029_library_version_read', '0030_library_runtime_contract', '0031_observatory_revision_read', '0032_secure_administration',
  ].includes(revision),
    'Unexpected Team Builder migration head')
}

export function browserRevision(revisionAndDrift) {
  const [head, drift, extra] = revisionAndDrift.trim().split(/\r?\n/)
  const revision = /^([0-9][a-z0-9_]+) \(head\)$/.exec(head)?.[1]
  assert.ok(Object.hasOwn(inventories, revision), 'Unexpected browser fixture migration head')
  assert.equal(drift, 'No new upgrade operations detected.')
  assert.equal(extra, undefined)
  return revision
}

export function checkBrowserCatalog(catalog, revision) {
  assert.ok(Object.hasOwn(inventories, revision), 'Unexpected browser catalog migration head')
  const [policies, functions, managedRoles, consentTables, procedures = 5] = inventories[revision]
  const lines = catalog.split(/\r?\n/)
  assert.match(catalog, /PostgreSQL 18\.6\b/)
  for (const role of ['rh_app', 'rh_credential_reader']) {
    assert.ok(lines.includes(`${role}|t|f|f|f|f|f|f`), role)
  }
  for (const [heading, value] of Object.entries({
    force_rls_tables: 20, policies, indexes: 33, business_procedures: procedures,
    reporting_views: 9, canonical_business_functions: functions,
    version_num: revision,
    ...(managedRoles === undefined ? {} : {
      managed_roles: managedRoles, protected_consent_tables: consentTables,
    }),
  })) {
    const index = lines.indexOf(heading)
    assert.ok(index >= 0, heading)
    assert.equal(lines[index + 1], String(value), heading)
  }
}
