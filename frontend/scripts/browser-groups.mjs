import assert from 'node:assert/strict'

export const rh020BrowserCounts = [7, 3, 4, 2, 2, 2, 3, 2, 2]
export const rh020FocusedCounts = [3, 2, 2]

export const rh021FocusedCounts = [3, 3]
export const rh021BrowserCounts = [...rh020BrowserCounts, ...rh021FocusedCounts]

export const rh022BrowserCounts = [...rh021BrowserCounts, 4]

export const rh023BrowserCounts = [...rh022BrowserCounts, 3, 2]

export const rh024FocusedCounts = [3, 2]
export const rh024BrowserCounts = [...rh023BrowserCounts, ...rh024FocusedCounts]

export const rh025FocusedCounts = [2]
export const rh025BrowserCounts = [...rh024BrowserCounts, ...rh025FocusedCounts]

export function groupsOf(report) {
  const text = report.replaceAll('\r\n', '\n')
  return [...text.matchAll(/^Running (\d+) tests? using 1 worker\b[\s\S]*?(?=^Running \d+ tests? using 1 worker\b|(?![\s\S]))/gm)]
    .map(([body, count]) => ({ body, count: Number(count) }))
}

export function requireSuccessfulReport(report, counts) {
  assert.doesNotMatch(report, /^[ \t]+[1-9]\d* (?:failed|skipped|flaky|interrupted|did not run)\b/m)
  const groups = groupsOf(report)
  assert.deepEqual(groups.map((group) => group.count), counts, 'Unexpected browser groups')
  assert.deepEqual([...report.matchAll(/^[ \t]+(\d+) passed \(/gm)].map(([, count]) => Number(count)), counts)
  for (const { body, count } of groups) {
    assert.match(body, new RegExp(`^[ \\t]+${count} passed \\(`, 'm'))
  }
  return groups
}

export function requireRecords(body, specs, titles) {
  const records = [...body.matchAll(/^[ \t]*(?:✓|ok)[ \t]+(\d+)[ \t]+e2e[\\/]([\w-]+)\.spec\.ts:\d+:\d+[ \t]+›[ \t]+([^\r\n]+?)[ \t]+\([0-9.]+(?:ms|s|m)\)[ \t]*$/gm)]
  assert.deepEqual(records.map(([, number]) => Number(number)).sort(), titles.map((_, index) => index + 1), 'Distinct browser success records required')
  assert.ok(records.every(([, , spec]) => specs.includes(spec)), 'Unexpected browser spec')
  assert.deepEqual(records.map(([, , , title]) => title).sort(), [...titles].sort(), 'Unexpected successful browser test names')
}
