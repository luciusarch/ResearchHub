import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import type { ApiSchemas } from '../src/api/generated'
import { formatCount, formatMoney, formatPercent } from '../src/utils/format'

type Actor = { email: string; password: string }
type Dashboard = ApiSchemas['Dashboard']

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Error(`Missing dashboard fixture setting ${name}`)
  return value
}

const fixture: { actors: Record<string, Actor>; dashboard: { project: string; task: string; leader: string } } =
  JSON.parse(readFileSync(required('RH014_FIXTURE_FILE'), 'utf8'))
const photos = join(required('RH014_EVIDENCE_DIR'), 'screenshots')
mkdirSync(photos, { recursive: true })

const capture = (page: Page, name: string) => page.screenshot({
  path: join(photos, `dashboard-${name}.png`), animations: 'disabled',
  fullPage: name === 'desktop' || name === 'member-no-budget',
})
const kpi = (page: Page, title: string) => page.getByTestId(title)
const projectTitle = 'Sürdürülebilir Kampüs Araştırma Altyapısı'
const targetTaskTitle = 'Pilot ölçüm sonuçlarını doğrula'

function summaryResponse(page: Page) {
  return page.waitForResponse((response) => response.url().endsWith('/api/v1/dashboard/summary') && response.status() === 200)
}

async function signIn(page: Page, actor: Actor) {
  await page.goto('/dashboard')
  await page.getByLabel('E-posta adresi').fill(actor.email)
  await page.getByLabel('Parola', { exact: true }).fill(actor.password)
  const [login, summary] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith('/auth/login')),
    summaryResponse(page),
    page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  expect(login.status()).toBe(200)
  await expect(kpi(page, 'Aktif projeler')).toBeVisible()
  const data: Dashboard = await summary.json()
  const { access_token: bearer }: ApiSchemas['AccessTokenResponse'] = await login.json()
  return { data, authorization: { Authorization: `Bearer ${bearer}` } }
}

async function assertMetrics(page: Page, data: Dashboard) {
  await expect(kpi(page, 'Aktif projeler')).toHaveText(formatCount(data.visible_active_project_count))
  await expect(kpi(page, 'Açık görevler')).toHaveText(formatCount(data.visible_open_task_count))
  await expect(kpi(page, 'Açık araştırma fırsatları')).toHaveText(formatCount(data.open_opportunity_count))
}

async function assertProjectProgress(page: Page, data: Dashboard) {
  const row = data.project_progress.find((result) => result.project_id === fixture.dashboard.project)
  if (!row) throw new Error('Canonical fixture project is outside the preview')
  const element = page.getByTestId(`progress-${row.project_id}`)
  await expect(element.getByRole('link', { name: projectTitle })).toHaveAttribute('href', `/projects/${row.project_id}`)
  await expect(element.getByRole('progressbar')).toHaveAttribute('aria-valuetext', formatPercent(row.progress_pct))
  await expect(element.getByText(`${row.done_count} / ${row.eligible_count} uygun görev tamamlandı`)).toBeVisible()
  return row.progress_pct
}

test('compares real leader and member scopes, exact currencies, charts and six widths', async ({ page, browser }) => {
  const opportunityResponse = page.waitForResponse((response) => {
    const url = new URL(response.url())
    return url.pathname === '/api/v1/opportunities' && url.searchParams.get('limit') === '3'
      && url.searchParams.get('scope') === 'published' && response.status() === 200
  })
  const { data } = await signIn(page, fixture.actors.dashboard_leader)
  await assertMetrics(page, data)
  expect(data.visible_projects_by_status).toEqual({ active: 2 })
  expect(data.visible_open_task_count).toBe(3)
  expect(data.upcoming_tasks).toHaveLength(3)
  expect(data.upcoming_tasks[0].title).toBe(targetTaskTitle)
  const progress = await assertProjectProgress(page, data)
  expect(progress).toBe('25.00')
  await expect(page.getByRole('table', { name: 'Proje durum grafiğinin sayısal karşılığı' })
    .getByRole('row', { name: 'Aktif 2' })).toBeVisible()
  const { items }: ApiSchemas['Page_Opportunity_'] = await (await opportunityResponse).json()
  expect(items).toHaveLength(3)
  await expect(page.locator('.dashboard-opportunities h3')).toHaveText(items.map(({ title }) => title))
  await expect(page.locator('.dashboard-task-main > strong')).toHaveText(data.upcoming_tasks.map(({ title }) => title))
  const finance = data.budgets_by_currency
  expect(finance.map((item) => item.currency)).toEqual(['TRY', 'USD'])
  const [tryBudget, usd] = finance
  expect(tryBudget).toEqual({
    currency: 'TRY', allocated_amount: '100.00', approved_amount: '57.75',
    remaining_amount: '42.25', pending_amount: '2000000000079.98',
  })
  const tryTable = page.getByRole('table', { name: 'TRY bütçe grafiğinin kesin tutarları' })
  await expect(tryTable.getByText(formatMoney(tryBudget.pending_amount, 'TRY'))).toBeVisible()
  await expect(kpi(page, 'Kalan araştırma bütçesi')).toHaveText(formatMoney(tryBudget.remaining_amount, 'TRY'))
  await expect(page.locator('.dashboard-status-chart svg.recharts-surface')).toBeVisible()
  await expect(page.locator('.dashboard-finance-chart svg.recharts-surface')).toBeVisible()
  await capture(page, 'desktop')

  const currencies = page.getByRole('combobox', { name: 'Para birimi' })
  await currencies.focus()
  await currencies.press('ArrowDown')
  await expect(currencies).toHaveValue('USD')
  await expect(kpi(page, 'Kalan araştırma bütçesi')).toHaveText(formatMoney(usd.remaining_amount, 'USD'))
  await expect(page.getByRole('table', { name: 'USD bütçe grafiğinin kesin tutarları' })).toBeVisible()
  expect(usd.remaining_amount).toBe('250.00')
  await capture(page, 'currency')
  await currencies.press('ArrowUp')
  await expect(currencies).toHaveValue('TRY')

  await page.getByRole('button', { name: 'Kenar menüsünü daralt' }).click()
  await expect(page.getByRole('button', { name: 'Kenar menüsünü genişlet' })).toBeVisible()
  await capture(page, 'collapsed')
  await page.getByRole('button', { name: 'Kenar menüsünü genişlet' }).click()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: width <= 390 ? 844 : 900 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    for (const selector of ['.dashboard-status-chart', '.dashboard-finance-chart']) {
      await expect.poll(() => page.locator(`${selector} svg.recharts-surface`).evaluate((svg, container) =>
        svg.getBoundingClientRect().width <= (svg.closest(container)?.getBoundingClientRect().width ?? 0) + 1, selector)).toBe(true)
    }
    console.log(`RH015_RESPONSIVE width=${width} scroll=${width} charts_fit=true`)
    if (width === 390) {
      await capture(page, 'mobile')
      await page.getByRole('button', { name: 'Gezinme menüsünü aç' }).click()
      const modal = page.getByRole('dialog', { name: 'Ana gezinme' })
      await expect(modal).toBeVisible()
      await page.keyboard.press('Escape')
      await expect(modal).not.toBeVisible()
    }
    if (width === 768) await capture(page, 'tablet')
  }
  const a11y = await new AxeBuilder({ page }).include('#content')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  const issues = a11y.violations.map(({ id, nodes }) => `${id}:${nodes.flatMap(({ target }) => target).join(',')}`)
  console.log(`RH015_A11Y view=dashboard violations=${issues.length} passes=${a11y.passes.length} incomplete=${a11y.incomplete.map(({ id }) => id).join(',') || '-'}`)
  expect(issues).toEqual([])

  await page.getByRole('button', { name: /Hesap menüsü/ }).click()
  await page.locator('#user-disclosure').getByRole('button', { name: 'Oturumu kapat' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText(projectTitle)).toHaveCount(0)
  const member = await signIn(page, fixture.actors.dashboard_member)
  await assertMetrics(page, member.data)
  expect(member.data.visible_projects_by_status).toEqual({ active: 1 })
  expect(member.data.visible_open_task_count).toBe(1)
  expect(member.data.upcoming_tasks.map((item) => item.title)).toEqual([targetTaskTitle])
  expect(await assertProjectProgress(page, member.data)).toBe(progress)
  expect(member.data.budgets_by_currency).toEqual([])
  await expect(kpi(page, 'Kalan araştırma bütçesi')).toHaveText('—')
  await expect(page.getByRole('combobox', { name: 'Para birimi' })).toHaveCount(0)
  await capture(page, 'member-no-budget')
  console.log(`RH015_BROWSER chromium=${browser.version()} dashboard=200 real_charts=true keyboard_currency=true mobile_drawer=true`)
  console.log(`RH015_KPI leader_active=2 leader_open_tasks=3 open_opportunities=${data.open_opportunity_count} published_preview=3`)
  console.log('RH015_PROGRESS leader=25.00 member=25.00 completed=1 eligible=4')
  console.log('RH015_FINANCE TRY_allocated=100.00 TRY_approved=57.75 TRY_pending=2000000000079.98 TRY_remaining=42.25 USD_remaining=250.00')
  console.log('RH015_AUTHZ leader_projects=2 member_projects=1 leader_tasks=3 member_tasks=1 member_budgets=0')
  console.log('RH015_SECURITY logout_clears_private=true next_actor_no_prior_finance=true')
})

function databaseSnapshot() {
  const project = required('RH014_PROJECT')
  const database = required('RH014_DATABASE')
  const { project: id, task, leader } = fixture.dashboard
  if (!/^rh014-[0-9a-f]{12}$/.test(project) || database !== `researchhub_seed_rh013_${project.slice(6)}`
    || ![id,task,leader].every((value) => /^[1-9][0-9]{0,18}$/.test(value))) throw new Error('Unexpected disposable proof target')
  const result = spawnSync('docker', [
    'exec', '-i', `${project}-db-1`, 'psql', '-X', '-tA', '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', database,
    '-v', `project=${id}`, '-v', `actor=${leader}`, '-v', `task=${task}`,
  ], { encoding: 'utf8', timeout: 10_000, input: `
    SELECT pg_catalog.set_config('researchhub.actor_id', :'actor', false) AS actor \\gset
    SELECT progress_pct, done_count, eligible_count,
      (SELECT count(*) FROM public.audit_logs WHERE action='task_status_changed' AND entity_id=:'task' AND actor_id=:'actor')
    FROM public.v_project_progress WHERE project_id=:'project';
  ` })
  if (result.status !== 0 || !/^\d+\.\d{2}\|\d+\|\d+\|\d+$/.test(result.stdout.trim())) {
    throw new Error('Could not read disposable canonical evidence')
  }
  return result.stdout.trim()
}

test('native task procedure commits and manual refresh displays the changed canonical value', async ({ page }) => {
  const initial = await signIn(page, fixture.actors.dashboard_leader)
  const before = await assertProjectProgress(page, initial.data)
  expect(before).toBe('25.00')
  expect(databaseSnapshot()).toBe('25.00|1|4|0')
  const { task } = fixture.dashboard
  const result = await page.request.patch(`/api/v1/tasks/${task}/status`, {
    headers: initial.authorization, data: { expected_status: 'review', new_status: 'done' },
  })
  expect(result.status()).toBe(200)
  expect(await result.json()).toEqual({ applied_status: 'done' })
  const after = databaseSnapshot()
  expect(after).toBe('50.00|2|4|1')
  const refresh = page.getByRole('button', { name: 'Yenile' })
  for (let step = 0; step < 24 && !await refresh.evaluate((button) => button.matches(':focus-visible')); step++) {
    await page.keyboard.press('Tab')
  }
  await expect(refresh).toBeFocused()
  expect(await refresh.evaluate((button) => button.matches(':focus-visible'))).toBe(true)
  await capture(page, 'keyboard')
  const [updated] = await Promise.all([summaryResponse(page), page.keyboard.press('Enter')])
  const final: Dashboard = await updated.json()
  expect(await assertProjectProgress(page, final)).toBe('50.00')
  expect(final.visible_open_task_count).toBe(2)
  await assertMetrics(page, final)
  console.log('RH015_CHANGE actor=project_leader mechanism=sp_update_task_status status=200 committed=true')
  console.log('RH015_CHANGE before_db=25.00 before_http=25.00 before_ui=25.00 after_db=50.00 after_http=50.00 after_ui=50.00 audit=1 refresh=keyboard')
})

test('labels stale data after a simulated API outage and recovers with real HTTP', async ({ page }) => {
  const { data } = await signIn(page, fixture.actors.dashboard_leader)
  await assertMetrics(page, data)
  const time = await page.locator('.dashboard-timestamp time').getAttribute('datetime')
  const path = '**/api/v1/dashboard/summary'
  await page.route(path, (route) => route.fulfill({
    status: 503, json: { code: 'database_unavailable', message: 'Synthetic private error detail' },
  }))
  await page.getByRole('button', { name: 'Yenile' }).click()
  await expect(page.getByText('Güncelleme başarısız. Son başarılı veriler gösteriliyor.')).toBeVisible()
  await expect(page.getByText('Synthetic private error detail')).toHaveCount(0)
  await expect(page.locator('.dashboard-timestamp time')).toHaveAttribute('datetime', time ?? '')
  await assertMetrics(page, data)
  await capture(page, 'mocked-refresh-error')
  await page.unroute(path)
  await Promise.all([summaryResponse(page), page.getByRole('button', { name: 'Yenile' }).click()])
  await expect(page.getByText('Güncelleme başarısız. Son başarılı veriler gösteriliyor.')).toHaveCount(0)
  console.log('RH015_BROWSER injected_503=mocked stale_label=true timestamp_preserved=true recovery=real_http_200')
})
