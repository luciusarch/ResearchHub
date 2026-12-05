import { writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { expect, test, type Page } from '@playwright/test'
import type { ApiSchemas } from '../src/api/generated'
import { checkLayout } from './rh020-layout'
import { database, login, readFixture, screenshot, setting } from './rh020-support'

const fixture = readFixture()
const api = '/api/v1/observatory'
const output = (name: string, data: unknown) =>
  writeFileSync(join(setting('RH014_EVIDENCE_DIR'), name), JSON.stringify(data, null, 2) + '\n')

async function section(page: Page, name: string) {
  await page.getByRole('navigation', { name: 'Gözlemevi bölümleri' }).getByRole('button', { name, exact: true }).press('Enter')
  await expect(page.getByRole('heading', { name, exact: false })).toBeVisible()
}

test('administrator navigation and live schema, ER, indexes, SQL objects and RLS', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const auth = await login(page, fixture, 'analytics-admin', '/dashboard')
  await page.getByRole('link', { name: 'Veritabanı Gözlemevi' }).click()
  await expect(page).toHaveURL(/\/observatory$/)
  const response = await page.request.get(api + '/catalog', { headers: auth })
  expect(response.status()).toBe(200)
  expect(response.headers()['cache-control']).toBe('no-store')
  const data: ApiSchemas['CatalogSnapshot'] = await response.json()
  const sql = database<Record<string, unknown>>(`
    SELECT json_build_object('postgres',current_setting('server_version'),'revision',(SELECT version_num FROM public.alembic_version),
      'tables', (SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='r' AND relname <> 'alembic_version'),
      'foreign_keys',(SELECT count(*) FROM pg_constraint WHERE connamespace='public'::regnamespace AND contype='f'),
      'indexes',(SELECT count(*) FROM pg_indexes WHERE schemaname='public' AND tablename <> 'alembic_version'),
      'force_rls_tables',(SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relforcerowsecurity));
  `)
  expect(data.overview).toMatchObject(sql)
  await expect(page.getByText(data.overview.revision, { exact: true }).first()).toBeVisible()
  await expect(page.locator('dl').filter({ hasText: 'Tablolar' }).getByText(String(data.overview.tables), { exact: true }).first()).toBeVisible()
  output('rh022-catalog.json', data)
  await screenshot(page, 'overview', 'rh022')

  await section(page, 'Şema ve ER')
  await page.getByLabel('Tablo ara').fill('tasks')
  await page.getByRole('navigation', { name: 'Tablolar' }).getByRole('button', { name: 'tasks' }).press('Enter')
  await expect(page.getByRole('heading', { name: 'public.tasks' })).toBeVisible()
  await expect(page.getByRole('row', { name: /project_id.*FK/ })).toBeVisible()
  const diagram = page.getByLabel('Seçili tablonun dış anahtar diyagramı')
  await expect(diagram.getByRole('button', { name: 'projects', exact: true }).first()).toBeVisible()
  await page.getByText('Metinsel ilişki listesi').click()
  await expect(page.getByText(/public\.tasks \(project_id\) → public\.projects/)).toBeVisible()
  await page.getByLabel('Yakınlaştır').selectOption('125')
  await screenshot(page, 'schema-er', 'rh022')
  await diagram.getByRole('button', { name: 'projects', exact: true }).first().press('Enter')
  await expect(page.getByRole('heading', { name: 'public.projects' })).toBeVisible()

  await section(page, 'Kısıtlar ve indeksler')
  await page.getByLabel('Kısıt türü').selectOption('FOREIGN KEY')
  await page.getByLabel('İndeks filtresi').selectOption('benchmark')
  await expect(page.getByText('ix_rh011_tasks_project_updated', { exact: true })).toBeVisible()
  await screenshot(page, 'constraints-indexes', 'rh022')

  await section(page, 'SQL nesneleri')
  for (const [value, name] of [
    ['procedure', 'sp_create_project'], ['view', 'v_project_progress'], ['function', 'fn_completed_mentor_feedback'],
  ]) {
    await page.getByLabel('Nesne türü').selectOption(value)
    await expect(page.getByText('public.' + name, { exact: true })).toBeVisible()
    await screenshot(page, value, 'rh022')
  }
  await section(page, 'Güvenlik ve RLS')
  await page.getByLabel('Politika tablosu').selectOption('tasks')
  await expect(page.getByText('rh_app · LOGIN · NOBYPASSRLS')).toBeVisible()
  await screenshot(page, 'security', 'rh022')
  console.log(`RH022_CATALOG tables=${data.overview.tables} fk=${data.overview.foreign_keys} indexes=${data.overview.indexes} force_rls=${data.overview.force_rls_tables} sql_http_ui=true`)
})

test('archived environment, scale, medians, negative effect and bounded clean plan', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const auth = await login(page, fixture, 'analytics-admin', '/observatory')
  await section(page, 'Performans laboratuvarı')
  const caseResponse = await page.request.get(api + '/benchmarks?scale=small&distribution=balanced&workload=Q07&configuration=application', { headers: auth })
  expect(caseResponse.status()).toBe(200)
  const data: ApiSchemas['BenchPage'] = await caseResponse.json()
  const item = data.items[0]
  expect(item).toMatchObject({ baseline_ms: 0.177, median_ms: 0.183, equivalent: true })
  expect(item.reduction_percent).toBeLessThan(0)
  await expect(page.getByRole('cell', { name: '0,183' })).toBeVisible()
  await expect(page.getByText(/Süre azalması %-3,39.*Sonuçlar eşdeğer/)).toBeVisible()
  await screenshot(page, 'performance-cloud', 'rh022')
  await page.getByRole('button', { name: 'Sorgu planını aç' }).press('Enter')
  await expect(page.getByRole('heading', { name: 'Sorgu planı' })).toBeVisible()
  const planResponse = await page.request.get(api + '/plans/' + item.scenario_key, { headers: auth })
  expect(planResponse.status()).toBe(200)
  const plan = await planResponse.json()
  expect(plan.case).toEqual(item)
  expect(JSON.stringify(plan.root)).not.toMatch(/Index Cond|Filter|Query Text|Output/)
  await expect(page.locator('.observatory-plan-section summary').first()).toContainText(plan.root.node_type)
  await screenshot(page, 'plan', 'rh022')
  await page.getByLabel('Ortam').selectOption('windows')
  await expect(page.getByRole('cell', { name: '0,117' })).toBeVisible()
  await page.getByLabel('Ölçek').selectOption('medium')
  await page.getByLabel('Dağılım').selectOption('skewed')
  await expect(page.locator('.observatory-measurement')).toContainText('10.000 görev · Çarpık')
  await screenshot(page, 'performance-windows', 'rh022')
  await page.getByLabel('Ölçek').selectOption('large')
  await expect(page.locator('.observatory-measurement')).toContainText('100.000 görev')
  const unknown = await page.request.get(api + '/plans/nonexistent-case-000', { headers: auth })
  expect(unknown.status()).toBe(404)
  output('rh022-benchmark.json', data)
  output('rh022-plan.json', plan)
  console.log('RH022_BENCH cloud_baseline=0.177 cloud_case=0.183 windows_baseline=0.117 negative=true equivalent=true clean=true unknown=404')
})

test('isolated sessions deny direct catalog and archive access to ordinary members', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await login(page, fixture, 'analytics-admin', '/observatory')
  await expect(page.getByRole('heading', { name: 'Canlı PostgreSQL kataloğu' })).toBeVisible()
  await page.getByRole('button', { name: /Hesap menüsü/ }).click()
  await page.getByRole('button', { name: 'Oturumu kapat' }).click()
  const auth = await login(page, fixture, 'analytics-member', '/dashboard')
  // Resolve the restricted route inside the signed-in SPA; a document reload clears its in-memory token.
  await page.evaluate(() => {
    window.history.pushState(window.history.state, '', '/observatory')
    window.dispatchEvent(new PopStateEvent('popstate', { state: window.history.state }))
  })
  await expect(page).toHaveURL(/\/observatory$/)
  await expect(page.getByRole('heading', { name: 'Erişim kısıtlı' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Veritabanı Gözlemevi' })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Canlı PostgreSQL kataloğu' })).toHaveCount(0)
  for (const path of ['/catalog', '/benchmarks', '/plans/cloud-small-balanced-q07-application']) {
    expect((await page.request.get(api + path, { headers: auth })).status()).toBe(403)
    expect((await page.request.get(api + path)).status()).toBe(401)
  }
  await screenshot(page, 'denied', 'rh022')
  console.log('RH022_SECURITY member=403 anonymous=401 direct_url=denied cache_isolated=true')
})

test('catalog error recovery, keyboard controls, responsive and axe checks', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.route('**/api/v1/observatory/catalog', (route) => route.fulfill({
    status: 503, json: { code: 'database_unavailable', message: 'Synthetic transient failure.' },
  }))
  await login(page, fixture, 'analytics-admin', '/observatory')
  const retry = page.getByRole('button', { name: 'Tekrar dene' })
  await expect(retry).toBeVisible()
  await screenshot(page, 'catalog-error', 'rh022')
  await page.unroute('**/api/v1/observatory/catalog')
  const real = page.waitForResponse((response) => new URL(response.url()).pathname === api + '/catalog')
  await retry.press('Enter')
  expect((await real).status()).toBe(200)
  await expect(page.getByRole('heading', { name: 'Canlı PostgreSQL kataloğu' })).toBeVisible()
  await checkLayout(page, 'overview', '.observatory', 'overview-mobile', 'RH022')
  await section(page, 'Şema ve ER')
  await checkLayout(page, 'schema', '.observatory', 'schema-mobile', 'RH022')
  await section(page, 'Performans laboratuvarı')
  await expect(page.getByRole('cell', { name: '0,183' })).toBeVisible()
  await checkLayout(page, 'performance', '.observatory', 'performance-mobile', 'RH022')
  console.log('RH022_RECOVERY injected=503 reread=200 keyboard=true')
})
