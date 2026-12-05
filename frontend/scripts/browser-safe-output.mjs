const ansi = /\x1b\[[\d;]*[A-Za-z]/g
const sensitive = /\bauthorization\b|\bbearer\b|\bjwt\b|eyJ[A-Za-z0-9_-]+|\bpassword\b|\bpasswd\b|signing.key|access.token|credentials|\bdsn\b|[a-z][a-z0-9+.-]*:\/\/[^\s/]+@/i

export function redactBrowserOutput(output, secrets) {
  let text = (output ?? '').replace(ansi, '')
  for (const secret of secrets.filter(Boolean)) text = text.split(secret).join('[redacted]')
  return text.split(/\r?\n/).map((line) => sensitive.test(line) ? '[redacted credential-bearing line]' : line).join('\n')
}

// Failed-process output is untrusted. Publish only a narrow set of controlled diagnostics.
export function safeTestFailure(output) {
  return (output ?? '').replace(ansi, '').split(/\r?\n/).flatMap((line) => {
    const pytest = /^FAILED tests\/core_api\/test_(observatory|administration|security_acceptance)\.py::(test_[a-z0-9_]+)/.exec(line)
    if (pytest) return [`FAILED tests/core_api/test_${pytest[1]}.py::${pytest[2]}`]
    const browser = /e2e[\\/]([a-z0-9-]+\.spec\.ts):(\d+):(\d+)/.exec(line)
    if (browser) return [`Browser test location e2e/${browser[1]}:${browser[2]}:${browser[3]}`]
    const http = /^[.FE]*(RH022_HTTP test=(?:role_revocation|archive_context) status=\d{3} code=(?:evidence_unavailable|unexpected_response))$/.exec(line)
    if (http) return [http[1]]
    if (/^\s*\d+ (failed|passed)(?:, \d+ (failed|passed|warnings?))*(?: in [0-9.]+s)?\s*$/.test(line)) return [line.trim()]
    return []
  }).filter((line, index, lines) => lines.indexOf(line) === index).join('\n')
}
