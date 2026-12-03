import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'
import { spawn, spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import type { ApiSchemas } from '../src/api/generated'
import { formatMoney } from '../src/utils/format'

type Actor = 'owner' | 'leader' | 'member' | 'advisor' | 'unrelated' | 'admin'
type Case = { project: string; title: string; budget: string; baseline: string; target: string; other: string;
  rejected: string; self: string; own: string }
type CaseName = 'primary' | 'precision' | 'insufficient' | 'exact' | 'race' | 'lost' | 'zero' | 'empty' | 'independent' | 'missing'
type Headers = { Authorization: string }
type Budget = ApiSchemas['Budget']
type Expense = ApiSchemas['Expense']
const required = (key: string) => {
  const value = process.env[key]
  if (!value) throw new Error('Missing isolated browser setting')
  return value
}
const fixture: { actors: Record<string, { email: string; password: string }>; finance: {
  opportunity: string; actors: Record<Actor, string>; cases: Record<CaseName, Case>;
} } = JSON.parse(readFileSync(required('RH014_FIXTURE_FILE'), 'utf8'))
const { cases: c, actors } = fixture.finance
const screenshots = join(required('RH014_EVIDENCE_DIR'), 'screenshots')
mkdirSync(screenshots, { recursive: true })

const api = '/api/v1'
const approval = (id: string) => `${api}/expenses/${id}/approve`
const project = (projectId: string) => `${api}/projects/${projectId}`
const targetCategory = 'Kurgu saha ölçüm düzeneği'
const report = (page: Page) => page.locator('.budget-report')
const amount = (page: Page, label: string) => report(page).getByText(label, { exact: true }).locator('..').locator('dd')
const photo = (page: Page, key: string, fullPage = false) =>
  page.screenshot({ path: join(screenshots, `rh018-${key}.png`), animations: 'disabled', fullPage })
const exactMoney = (value: string) => BigInt(value.replace('.', ''))

function psqlArgs(params: Record<string, string>) {
  const prefix = required('RH014_PROJECT')
  const database = required('RH014_DATABASE')
  if (!/^rh014-[0-9a-f]{12}$/.test(prefix) || database !== `researchhub_seed_rh013_${prefix.slice(6)}`
    || Object.values(params).some((value) => !/^[1-9][0-9]{0,18}$/.test(value))) {
    throw new Error('Unexpected isolated observer target')
  }
  return ['exec', '-i', `${prefix}-db-1`, 'psql', '-X', '-qAt', '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', database,
    ...Object.entries(params).flatMap(([name, value]) => ['-v', `${name}=${value}`])]
}

function observe<T>(sql: string, params: Record<string, string>): T {
  const result = spawnSync('docker', psqlArgs(params), { input: sql + '\n', encoding: 'utf8', timeout: 8_000 })
  if (result.status !== 0) throw new Error('Disposable database observation failed')
  return JSON.parse(result.stdout)
}

function databaseBudget(item: Case) {
  return observe<Pick<Budget, 'allocated_amount' | 'approved_amount' | 'remaining_amount' | 'pending_amount' | 'utilization_pct' | 'currency'>>(`
    SELECT set_config('researchhub.actor_id', :'actor', false) AS actor \\gset
    SELECT json_build_object('allocated_amount',allocated_amount::text,'approved_amount',approved_amount::text,
      'remaining_amount',remaining_amount::text,'pending_amount',pending_amount::text,'utilization_pct',utilization_pct::text,'currency',currency)
    FROM public.v_project_budget_summary WHERE project_id=:'project';
  `, { actor: actors.owner, project: item.project })
}

function databaseExpense(id: string) {
  return observe<{ status: string; requester: string; decider: string | null; decided: string | null; submitted: string; audit: number; matched: number }>(`
    SELECT json_build_object('status',e.status,'requester',e.requester_id::text,'decider',e.decided_by::text,
      'decided',e.decided_at,'submitted',e.submitted_at,
      'audit',(SELECT count(*) FROM public.audit_logs a WHERE a.entity_type='expense' AND a.action='expense_approved' AND a.entity_id=e.id),
      'matched',(SELECT count(*) FROM public.audit_logs a WHERE a.entity_type='expense' AND a.action='expense_approved'
        AND a.entity_id=e.id AND a.actor_id=e.decided_by AND a.occurred_at=e.decided_at
        AND a.old_data->>'status'='pending' AND a.new_data->>'status'='approved' AND a.new_data->>'budget_id'=e.budget_id::text))
    FROM public.expenses e WHERE e.id=:'id';
  `, { id })
}

async function authenticate(page: Page, actor: Actor, destination: string): Promise<Headers> {
  if (!new URL(page.url()).pathname.endsWith('/login')) await page.goto(destination)
  const user = fixture.actors[`finance_${actor}`]
  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('E-posta adresi').fill(user.email)
  await page.getByLabel('Parola', { exact: true }).fill(user.password)
  const [response] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === `${api}/auth/login`),
    page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  expect(response.status()).toBe(200)
  await expect(page).toHaveURL((url) => url.pathname === destination)
  return { Authorization: `Bearer ${(await response.json()).access_token}` }
}

async function apiLogin(request: APIRequestContext, actor: Actor): Promise<Headers> {
  const reply = await request.post(`${api}/auth/login`, { data: fixture.actors[`finance_${actor}`] })
  expect(reply.status()).toBe(200)
  return { Authorization: `Bearer ${(await reply.json()).access_token}` }
}

async function readBudget(request: APIRequestContext, headers: Headers, item: Case): Promise<Budget> {
  const result = await request.get(`${project(item.project)}/budget`, { headers })
  expect(result.status()).toBe(200)
  return result.json()
}

async function readExpenses(request: APIRequestContext, headers: Headers, item: Case, params: Record<string, string | number> = {}) {
  const result = await request.get(`${project(item.project)}/expenses`, { headers, params })
  expect(result.status()).toBe(200)
  return await result.json() as ApiSchemas['Page_Expense_']
}

async function openCase(page: Page, item: Case) {
  if (new URL(page.url()).pathname !== '/budgets') {
    await page.getByRole('link', { name: 'Bütçe projelerine dön' }).click()
  }
  await page.getByRole('link', { name: item.title, exact: true }).click()
  await expect(page.getByRole('heading', { name: item.title, exact: true })).toBeVisible()
}

async function widths(page: Page, view: string, mobilePhoto?: string) {
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    if (width === 390 && mobilePhoto) await photo(page, mobilePhoto)
    console.log(`RH018_RESPONSIVE view=${view} width=${width} scroll=${width}`)
  }
}

async function axe(page: Page, view: string) {
  const result = await new AxeBuilder({ page }).include('.budget-center').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  const findings = result.violations.map(({ id, nodes }) => `${id}:${nodes.flatMap(({ target }) => target).join(',')}`)
  expect(findings).toEqual([])
  console.log(`RH018_A11Y view=${view} violations=0 passes=${result.passes.length} incomplete=${result.incomplete.map(({ id }) => id).join(',') || '-'}`)
}

async function prepare(page: Page, category: string) {
  await page.getByRole('button', { name: `${category} giderini onaya hazırla`, exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Gider onayını doğrula' })).toBeFocused()
  return page.getByRole('region', { name: 'Gider onayını doğrula' })
}

async function keyboardApprove(page: Page, id: string) {
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Gideri onayla', exact: true })).toBeFocused()
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.request().method() === 'POST' && new URL(r.url()).pathname === approval(id)),
    page.keyboard.press('Enter'),
  ])
  expect(response.request().postDataJSON()).toEqual({})
  return response
}

test('discovers authorized budgets, separates exact currencies and paginates scoped expenses @budget-browser', async ({ page }) => {
  test.setTimeout(60_000)
  const owner = await authenticate(page, 'owner', '/budgets')
  await expect(page.getByRole('link', { name: c.primary.title })).toBeVisible()
  await photo(page, 'center')
  await widths(page, 'center', 'mobile')
  await page.getByLabel('Proje başlığı').fill('Hassasiyet')
  const [filtered] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === `${api}/projects` && new URL(r.url()).searchParams.get('q') === 'Hassasiyet'),
    page.getByRole('button', { name: 'Ara', exact: true }).click(),
  ])
  expect(filtered.status()).toBe(200)
  expect((await filtered.json()).items.map((row: ApiSchemas['Project']) => row.id)).toEqual([c.precision.project])
  await openCase(page, c.precision)
  await expect(amount(page, 'Bekleyen giderler')).toHaveText(formatMoney('2000000000079.98', 'TRY'))
  expect(await readBudget(page.request, owner, c.precision)).toMatchObject({ currency: 'TRY', pending_amount: '2000000000079.98', remaining_amount: '42.25' })
  expect(await page.getByRole('progressbar').getAttribute('value')).toBe('5775')
  const colors = await page.locator('.budget-track span').evaluate((bar) => ({
    forced: matchMedia('(forced-colors: active)').matches, fill: getComputedStyle(bar).backgroundColor,
  }))
  if (!colors.forced) expect(colors.fill).toBe('rgb(11, 107, 98)')
  await widths(page, 'summary')
  await axe(page, 'summary')
  await openCase(page, c.zero)
  await expect(page.getByText('Tahsis edilen tutar sıfır.')).toBeVisible()
  await expect(amount(page, 'Kalan bütçe')).toHaveText(formatMoney('0.00', 'USD'))
  await expect(page.getByRole('progressbar')).toHaveCount(0)
  await expect(page.getByText('Bu sayfada görüntülenebilir gider bulunmuyor.')).toBeVisible()
  expect(await readBudget(page.request, owner, c.zero)).toMatchObject({ allocated_amount: '0.00', utilization_pct: '0.00', currency: 'USD' })
  await openCase(page, c.empty)
  await expect(amount(page, 'Kalan bütçe')).toHaveText(formatMoney('250.00', 'USD'))
  await expect(report(page).getByText('TRY')).toHaveCount(0)
  expect(await readExpenses(page.request, owner, c.empty)).toMatchObject({ items: [], has_more: false })
  await photo(page, 'currency')
  await openCase(page, c.missing)
  await expect(page.getByText('Bu proje için erişilebilir bütçe bilgisi bulunmuyor.')).toBeVisible()
  await expect(report(page)).toHaveCount(0)
  await widths(page, 'unavailable')
  await openCase(page, c.primary)
  const first = await readExpenses(page.request, owner, c.primary, { offset: 0, limit: 12 })
  expect(first).toMatchObject({ has_more: true, next_offset: 12 })
  for (const item of first.items) {
    expect(Object.keys(item).sort()).toEqual(['amount', 'category', 'currency', 'decided_at', 'id', 'status', 'submitted_at'])
  }
  await expect(page.getByText('Bu sayfada 12 gider')).toBeVisible()
  await page.getByRole('heading', { name: 'Gider kayıtları' }).evaluate((heading) => heading.scrollIntoView({ block: 'start' }))
  await photo(page, 'expenses')
  await widths(page, 'expenses')
  const [next] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === `${project(c.primary.project)}/expenses` && new URL(r.url()).searchParams.get('offset') === '12'),
    page.getByRole('button', { name: 'Sonraki', exact: true }).click(),
  ])
  const second: ApiSchemas['Page_Expense_'] = await next.json()
  expect(second.items).toHaveLength(5)
  const ids = [...first.items, ...second.items].map(({ id }) => id)
  expect(new Set(ids).size).toBe(17)
  expect(ids).toEqual([...ids].sort((a, b) => BigInt(a) > BigInt(b) ? -1 : 1))
  await page.getByLabel('Gider durumu').selectOption('rejected')
  await expect(page.getByText('Kurgu reddedilen gider', { exact: true })).toBeVisible()
  await expect(page.locator('.budget-expenses').getByText('Reddedildi', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /onaya hazırla/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Önceki', exact: true })).toBeDisabled()

  const leader = await apiLogin(page.request, 'leader')
  const leaderBudget = await readBudget(page.request, leader, c.primary)
  expect(leaderBudget).toEqual(await readBudget(page.request, owner, c.primary))
  expect((await readExpenses(page.request, leader, c.primary)).items.map(({ id }) => id)).toEqual([c.primary.own])
  const ordinary = await apiLogin(page.request, 'member')
  expect((await page.request.get(`${project(c.primary.project)}/budget`, { headers: ordinary })).status()).toBe(404)
  expect((await page.request.get(`${project(c.primary.project)}/expenses`, { headers: ordinary })).status()).toBe(404)

  await page.getByRole('button', { name: /Hesap menüsü/ }).click()
  await page.getByRole('button', { name: 'Oturumu kapat' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.goto(`/budgets/${c.primary.project}`)
  await authenticate(page, 'member', `/budgets/${c.primary.project}`)
  await expect(page.getByText('Bu proje için erişilebilir bütçe bilgisi bulunmuyor.')).toBeVisible()
  await expect(report(page)).toHaveCount(0)
  await expect(page.getByRole('button', { name: /onaya hazırla/ })).toHaveCount(0)
  await photo(page, 'restricted')
  console.log('RH018_BUDGET project_filter=200 title_match=true authorized_report=200 missing_distinct=true')
  console.log('RH018_CURRENCY primary=TRY separate=USD fx=false')
  console.log('RH018_PRECISION pending=2000000000079.98 remaining=42.25 ratio=57.75')
  console.log('RH018_ZERO currency=USD allocated=0.00 utilization=0.00 chart=absent')
  console.log('RH018_EMPTY currency=USD allocated=250.00 pending=0.00 rows=0')
  console.log('RH018_EXPENSE_PAGE first=12 next_offset=12 second=5 unique=17 ordered=true status=rejected reset=true')
  console.log('RH018_SCOPE coordinator_rows=17 leader_rows=1 canonical_equal=true member_budget=404 member_expenses=404')
  console.log('RH018_SECURITY logout_clears_finance=true next_actor_budget=404 approval_hidden=true requester_projection=false')
})

test('approves by keyboard, verifies commit and refreshed reads, and exercises exact and insufficient balances @budget-browser', async ({ page }) => {
  test.setTimeout(75_000)
  const headers = await authenticate(page, 'owner', `/budgets/${c.primary.project}`)
  const before = databaseBudget(c.primary)
  expect(before).toMatchObject({ allocated_amount: '100.00', approved_amount: '57.75', pending_amount: '26.00', remaining_amount: '42.25' })
  const initial = databaseExpense(c.primary.target)
  expect(initial).toMatchObject({ status: 'pending', requester: actors.member, decider: null, decided: null, audit: 0 })
  expect(observe<string>(`SELECT to_json(coordinator_id::text) FROM public.opportunities WHERE id=:'opportunity';`,
    { opportunity: fixture.finance.opportunity })).toBe(actors.owner)
  await expect(amount(page, 'Kalan bütçe')).toHaveText('₺42,25')
  const beforeDashboard: ApiSchemas['Dashboard'] = await (await page.request.get(`${api}/dashboard/summary`, { headers })).json()
  await page.getByLabel('Gider durumu').selectOption('pending')
  const confirmation = await prepare(page, targetCategory)
  await expect(confirmation.getByText('₺22,25', { exact: true })).toBeVisible()
  await expect(confirmation.getByText(`#${c.primary.target} · ${targetCategory}`)).toBeVisible()
  await photo(page, 'confirmation', true)
  await widths(page, 'confirmation')
  await axe(page, 'confirmation')
  const response = await keyboardApprove(page, c.primary.target)
  expect(response.status()).toBe(200)
  expect(await response.json()).toEqual({ expense_status: 'approved', remaining_amount: '22.25' })
  const after = databaseBudget(c.primary)
  expect(after).toMatchObject({ allocated_amount: '100.00', approved_amount: '77.75', remaining_amount: '22.25', pending_amount: '6.00' })
  expect(await readBudget(page.request, headers, c.primary)).toMatchObject(after)
  const expense = databaseExpense(c.primary.target)
  expect(expense).toMatchObject({ status: 'approved', decider: actors.owner, audit: 1, matched: 1, requester: actors.member })
  expect(expense.decided).not.toBeNull()
  expect(Date.parse(expense.decided!)).toBeGreaterThan(Date.parse(expense.submitted))
  await expect(amount(page, 'Kalan bütçe')).toHaveText('₺22,25')
  await expect(page.getByText(/Güncel gider durumu Onaylandı/)).toBeVisible()
  await page.getByLabel('Gider durumu').selectOption('approved')
  await expect(page.getByText(targetCategory, { exact: true })).toBeVisible()
  const filtered = await readExpenses(page.request, headers, c.primary, { status: 'approved' })
  const decision = filtered.items.find((row) => row.id === c.primary.target)?.decided_at
  expect(decision).toBeTruthy()
  expect(Date.parse(decision!)).toBe(Date.parse(expense.decided!))
  await photo(page, 'approved', true)
  await page.getByRole('link', { name: 'Proje çalışma alanı' }).click()
  await expect(page.getByRole('link', { name: 'Proje bütçesini görüntüle' })).toHaveAttribute('href', `/budgets/${c.primary.project}`)
  expect((await (await page.request.get(project(c.primary.project), { headers })).json()).remaining_amount).toBe('22.25')
  await page.getByRole('link', { name: 'Ana Panel', exact: true }).click()
  const current: ApiSchemas['Dashboard'] = await (await page.request.get(`${api}/dashboard/summary`, { headers })).json()
  const previousTry = beforeDashboard.budgets_by_currency.find((row) => row.currency === 'TRY')!
  const updatedTry = current.budgets_by_currency.find((row) => row.currency === 'TRY')!
  expect(exactMoney(previousTry.remaining_amount) - exactMoney(updatedTry.remaining_amount)).toBe(2000n)
  expect(current.budgets_by_currency.find((row) => row.currency === 'USD')).toEqual(beforeDashboard.budgets_by_currency.find((row) => row.currency === 'USD'))
  await expect(page.getByTestId('Kalan araştırma bütçesi')).toHaveText(formatMoney(updatedTry.remaining_amount, 'TRY'))
  await page.getByRole('link', { name: 'Bütçe Yönetimine git' }).click()
  await openCase(page, c.insufficient)
  const beforeInsufficient = databaseExpense(c.insufficient.target)
  const budgetBeforeInsufficient = databaseBudget(c.insufficient)
  const warning = await prepare(page, 'Kurgu deney gideri')
  await expect(warning.getByText('Bu gider son okunan bakiyeyi aşıyor.')).toBeVisible()
  const denied = await keyboardApprove(page, c.insufficient.target)
  expect(denied.status()).toBe(409)
  expect((await denied.json()).code).toBe('conflict')
  await expect(page.getByText('Gider mevcut durum nedeniyle onaylanamadı.')).toBeVisible()
  await expect(amount(page, 'Kalan bütçe')).toHaveText('₺42,25')
  expect(databaseExpense(c.insufficient.target)).toEqual(beforeInsufficient)
  expect(databaseBudget(c.insufficient)).toEqual(budgetBeforeInsufficient)
  await photo(page, 'insufficient')
  await widths(page, 'conflict')
  await openCase(page, c.exact)
  await prepare(page, 'Kurgu deney gideri')
  const exact = await keyboardApprove(page, c.exact.target)
  expect(exact.status()).toBe(200)
  expect(await exact.json()).toEqual({ expense_status: 'approved', remaining_amount: '0.00' })
  await expect(amount(page, 'Kalan bütçe')).toHaveText('₺0,00')
  await expect(page.getByRole('progressbar')).toHaveAttribute('aria-valuetext', '%100,00')
  expect(databaseBudget(c.exact)).toMatchObject({ approved_amount: '100.00', allocated_amount: '100.00',
    remaining_amount: '0.00', pending_amount: '0.00', utilization_pct: '100.00' })
  expect(databaseExpense(c.exact.target)).toMatchObject({ audit: 1, matched: 1 })
  await photo(page, 'fully-consumed')

  console.log('RH018_APPROVAL http=200 procedure=sp_approve_expense amount=20.00 currency=TRY keyboard=true')
  console.log('RH018_DATABASE status=approved decided_by_match=true decided_at_present=true audit_delta=1 audit_timestamp_match=true')
  console.log('RH018_BALANCE allocated=100.00 before_approved=57.75 after_approved=77.75 before_remaining=42.25 after_remaining=22.25 before_pending=26.00 after_pending=6.00')
  console.log('RH018_READBACK response=22.25 database=22.25 http=22.25 ui=22.25 approved_filter=true')
  console.log('RH018_DASHBOARD try_remaining_delta=-20.00 usd_unchanged=true workspace_remaining=22.25')
  console.log('RH018_INSUFFICIENT http=409 amount=60.00 remaining=42.25 status=pending audit_delta=0')
  console.log('RH018_EXACT_BALANCE http=200 amount=42.25 remaining=0.00 utilization=100.00 pending=0.00 audit_delta=1')
})

async function expectRejection(request: APIRequestContext, id: string, headers: Headers, status: 403 | 409) {
  const response = await request.post(approval(id), { headers, data: {} })
  expect(response.status()).toBe(status)
  expect((await response.json()).code).toBe(status === 403 ? 'forbidden' : 'conflict')
}

test('rejects duplicates, nonpending, self approval and actors without scope @budget-integrity', async ({ request }) => {
  test.setTimeout(50_000)
  const owner = await apiLogin(request, 'owner')
  const primary = databaseBudget(c.primary)
  const independent = databaseBudget(c.independent)
  const observed = [c.primary.baseline, c.primary.rejected, c.primary.self, c.primary.own, c.independent.target]
    .map((id) => [id, databaseExpense(id)] as const)
  await expectRejection(request, c.primary.baseline, owner, 409)
  await expectRejection(request, c.primary.rejected, owner, 409)
  expect(databaseExpense(c.primary.self)).toMatchObject({ requester: actors.owner, status: 'pending', audit: 0 })
  await expectRejection(request, c.primary.self, owner, 403)
  await expectRejection(request, c.independent.target, owner, 403)
  await expectRejection(request, '9223372036854775807', owner, 403)
  for (const role of ['leader', 'member', 'advisor', 'unrelated', 'admin'] as const) {
    const headers = await apiLogin(request, role)
    await expectRejection(request, c.primary.own, headers, 403)
    const result = await request.get(`${project(c.primary.project)}/budget`, { headers })
    expect(result.status()).toBe(role === 'leader' ? 200 : 404)
  }
  for (const [id, before] of observed) expect(databaseExpense(id)).toEqual(before)
  expect(databaseBudget(c.primary)).toEqual(primary)
  expect(databaseBudget(c.independent)).toEqual(independent)
  console.log('RH018_DUPLICATE http=409 audit_delta=0 metadata_unchanged=true')
  console.log('RH018_NONPENDING rejected=409 audit_delta=0')
  console.log('RH018_SELF_APPROVAL http=403 status=pending audit_delta=0')
  console.log('RH018_AUTHZ leader=403 member=403 advisor=403 unrelated_coordinator=403 admin=403 missing=403 unauthorized_reads=404 audit_delta=0')
  console.log('RH018_INDEPENDENT http=403 status=pending audit_delta=0 balance_unchanged=true')
})

async function holdBudget(budget: string) {
  const process = spawn('docker', psqlArgs({ budget }), { stdio: ['pipe', 'pipe', 'ignore'] })
  let output = ''
  process.stdout.setEncoding('utf8')
  process.stdout.on('data', (chunk: string) => { output += chunk })
  const stopped = new Promise<number | null>((resolve) => {
    process.once('close', resolve)
    process.once('error', () => resolve(null))
  })
  process.stdin.on('error', () => {})
  process.stdin.write(`
    BEGIN;
    SET LOCAL idle_in_transaction_session_timeout = '15s';
    SELECT pg_backend_pid();
    SELECT id FROM public.budgets WHERE id = :'budget' FOR NO KEY UPDATE;
    SELECT 'held';
  `)
  async function release() {
    process.stdin.end('ROLLBACK;\n')
    return stopped
  }
  try {
    await expect.poll(() => /^\d+\n\d+\nheld\n$/.test(output.replaceAll('\r\n', '\n')), { timeout: 5000 }).toBe(true)
    return { pid: output.trim().split(/\r?\n/)[0], release }
  } catch (error) {
    await release()
    throw error
  }
}

test('observes two real budget lock waiters and reconciles an injected lost approval response @budget-integrity', async ({ page, browser }) => {
  test.setTimeout(65_000)
  const owner = await authenticate(page, 'owner', '/budgets')
  const before = databaseBudget(c.race)
  const raceCases = [c.race.target, c.race.other]
  expect(before).toMatchObject({ approved_amount: '57.75', remaining_amount: '42.25', pending_amount: '60.00' })
  const held = await holdBudget(c.race.budget)
  const requests = Promise.all(raceCases.map((id) => page.request.post(approval(id), { headers: owner, data: {}, timeout: 12_000 })))
  let writerPids: number[] = []
  try {
    await expect.poll(() => {
      writerPids = observe<number[]>(`
        WITH RECURSIVE waiters(pid) AS (
          SELECT :'holder'::integer
          UNION
          SELECT a.pid FROM pg_catalog.pg_stat_activity a
          JOIN waiters w ON w.pid=ANY(pg_catalog.pg_blocking_pids(a.pid))
          WHERE a.datname=current_database() AND a.usename='rh_app' AND a.wait_event_type='Lock'
            AND a.query LIKE '%CALL public.sp_approve_expense%'
        )
        SELECT coalesce(json_agg(pid ORDER BY pid),'[]'::json) FROM waiters WHERE pid<>:'holder'::integer;
      `, { holder: held.pid })
      return writerPids.length
    }, { timeout: 6500, intervals: [25, 75, 125, 225] }).toBe(2)
    expect(new Set(writerPids).size).toBe(2)
  } finally {
    expect(await held.release()).toBe(0)
  }
  const responses = await requests
  expect(responses.map((r) => r.status()).sort()).toEqual([200, 409])
  const winner = responses.findIndex((r) => r.status() === 200)
  expect(await responses[winner].json()).toEqual({ expense_status: 'approved', remaining_amount: '12.25' })
  expect((await responses[1 - winner].json()).code).toBe('conflict')
  expect(databaseExpense(raceCases[winner])).toMatchObject({ status: 'approved', decider: actors.owner, audit: 1, matched: 1 })
  expect(databaseExpense(raceCases[1 - winner])).toMatchObject({ status: 'pending', decider: null, decided: null, audit: 0 })
  expect(databaseBudget(c.race)).toMatchObject({ allocated_amount: '100.00', approved_amount: '87.75', remaining_amount: '12.25', pending_amount: '30.00' })
  console.log(`RH018_CONCURRENCY requests=2 pids=${writerPids.join(',')} blocking=budget_lock_chain http=200,409 approved=1 pending=1 total=87.75 remaining=12.25 audit=1`)

  await openCase(page, c.lost)
  expect(databaseExpense(c.lost.target).audit).toBe(0)
  await page.getByLabel('Gider durumu').selectOption('pending')
  await prepare(page, 'Kurgu deney gideri')
  let dispatched = 0
  let upstream = 0
  await page.route(`**${approval(c.lost.target)}`, async (route) => {
    dispatched++
    upstream = (await route.fetch({ maxRetries: 0 })).status()
    await route.abort('failed')
  })
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Gideri onayla', exact: true })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByText(/Onay sonucu doğrulanamadı/)).toBeVisible()
  await photo(page, 'uncertain')
  await page.getByRole('button', { name: 'Gider ve bütçe kayıtlarını kontrol et' }).click()
  await expect(page.getByText(/Yetkili kayıtta gider onaylandı/)).toBeVisible()
  await expect(amount(page, 'Kalan bütçe')).toHaveText('₺22,25')
  expect(upstream).toBe(200)
  expect(dispatched).toBe(1)
  expect(databaseExpense(c.lost.target)).toMatchObject({ status: 'approved', audit: 1, matched: 1 })
  expect(databaseBudget(c.lost)).toMatchObject({ remaining_amount: '22.25', pending_amount: '0.00' })
  await photo(page, 'reconciled')
  console.log('RH018_RECONCILE injected=true upstream=200 attempts=1 authorized_status=approved remaining=22.25 audit=1 attribution=uncertain')
  console.log(`RH018_BROWSER chromium=${browser.version()} tcp=true restricted_roles=true`)
})
