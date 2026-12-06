import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'

const require = createRequire(new URL('../../frontend/package.json', import.meta.url))
const { chromium } = require('@playwright/test')

function parseArgs(argv) {
  const out = {}
  for (let i = 2; i < argv.length; i += 2) {
    out[argv[i].replace(/^--/, '')] = argv[i + 1]
  }
  return out
}

const args = parseArgs(process.argv)
if (!args['base-url'] || !args.fixture || !args.out) {
  console.error('Usage: node rh027_ui_rehearsal.mjs --base-url <url> --fixture <file> --out <file>')
  process.exit(1)
}

const baseUrl = args['base-url'].replace(/\/$/, '')
const fixture = JSON.parse(readFileSync(args.fixture, 'utf8'))
const { accounts, passwords, targets } = fixture

async function signInUi(page, roleKey, destination) {
  await page.goto(`${baseUrl}${destination}`)
  await page.waitForURL((u) => u.pathname.endsWith('/login'), { timeout: 15_000 })
  await page.getByLabel('E-posta adresi').fill(accounts[roleKey].email)
  await page.getByLabel('Parola', { exact: true }).fill(passwords[roleKey])
  const [loginRes] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/auth/login'),
    page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  assert.equal(loginRes.status(), 200, `UI login failed for ${roleKey}`)
  const expectedPath = destination.split('#')[0]
  await page.waitForURL((u) => u.pathname === expectedPath, { timeout: 15_000 })
  const token = (await loginRes.json()).access_token
  return { Authorization: `Bearer ${token}` }
}

async function runHttpRehearsal() {
  const readyRes = await fetch(`${baseUrl}/health/ready`)
  assert.equal(readyRes.status, 200)

  const loginRes = await fetch(`${baseUrl}/api/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: accounts.leader.email, password: passwords.leader }),
  })
  assert.equal(loginRes.status, 200)
  const studentHeaders = {
    Authorization: `Bearer ${(await loginRes.json()).access_token}`,
    'Content-Type': 'application/json',
  }

  const meRes = await fetch(`${baseUrl}/api/v1/auth/me`, { headers: studentHeaders })
  assert.equal(meRes.status, 200)

  const oppsRes = await fetch(`${baseUrl}/api/v1/opportunities?limit=12`, { headers: studentHeaders })
  assert.equal(oppsRes.status, 200)

  const httpTitle = 'RH-027 HTTP İzole Prova Projesi'
  const createRes = await fetch(`${baseUrl}/api/v1/projects`, {
    method: 'POST',
    headers: studentHeaders,
    body: JSON.stringify({
      title: httpTitle,
      summary: 'RH-027 izole HTTP temiz kurulum ve kalıcılık doğrulaması için oluşturulan bağımsız proje.',
      starts_at: '2026-12-10T09:00:00.000Z',
      opportunity_id: null,
      independent_team_limit: 4,
    }),
  })
  assert.equal(createRes.status, 201)
  const createdId = String((await createRes.json()).project_id)

  const rereadRes = await fetch(`${baseUrl}/api/v1/projects/${createdId}`, { headers: studentHeaders })
  assert.equal(rereadRes.status, 200)
  const rereadBody = await rereadRes.json()
  assert.equal(rereadBody.title, httpTitle)

  const dashRes = await fetch(`${baseUrl}/api/v1/dashboard/summary`, { headers: studentHeaders })
  assert.equal(dashRes.status, 200)

  const analyticsRes = await fetch(`${baseUrl}/api/v1/analytics/summary`, { headers: studentHeaders })
  assert.equal(analyticsRes.status, 200)

  const studentObsRes = await fetch(`${baseUrl}/api/v1/observatory/catalog`, { headers: studentHeaders })
  assert.equal(studentObsRes.status, 403)

  const adminLoginRes = await fetch(`${baseUrl}/api/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: accounts.admin.email, password: passwords.admin }),
  })
  assert.equal(adminLoginRes.status, 200)
  const adminHeaders = { Authorization: `Bearer ${(await adminLoginRes.json()).access_token}` }
  const adminObsRes = await fetch(`${baseUrl}/api/v1/observatory/catalog`, { headers: adminHeaders })
  assert.equal(adminObsRes.status, 200)

  return {
    ready: readyRes.status,
    login: loginRes.status,
    me: meRes.status,
    opportunities: oppsRes.status,
    create: createRes.status,
    reread: rereadRes.status,
    title_match: rereadBody.title === httpTitle,
    dashboard: dashRes.status,
    analytics: analyticsRes.status,
    student_observatory: studentObsRes.status,
    admin_observatory: adminObsRes.status,
  }
}

async function runNativeUiRehearsal() {
  const browser = await chromium.launch({ headless: true })
  const uiSteps = {}
  try {
    // Context 1: Candidate grants explicit recommendation consent through native Settings UI
    const candCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const candPage = await candCtx.newPage()
    await signInUi(candPage, 'candidate', '/settings#recommendation-participation')
    await candPage.getByLabel('Haftalık uygunluk (saat)').fill('8')
    const [prefRes] = await Promise.all([
      candPage.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/team-builder/preferences' && r.request().method() === 'PATCH'),
      candPage.getByRole('button', { name: 'Tercihleri kaydet', exact: true }).click(),
    ])
    assert.equal(prefRes.status(), 200)
    await candPage.getByRole('checkbox', { name: /sürüm 1/ }).check()
    const [consentRes] = await Promise.all([
      candPage.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/team-builder/consent' && r.request().method() === 'POST'),
      candPage.getByRole('button', { name: 'Rıza ver', exact: true }).click(),
    ])
    assert.equal(consentRes.status(), 200)
    await candCtx.close()

    // Context 2: Student leader native UI flow
    const leaderCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const page = await leaderCtx.newPage()

    // Step 1: Real UI login
    await signInUi(page, 'leader', '/projects')
    uiSteps.ui_login = { status: 'PASS', mode: 'NATIVE_PLAYWRIGHT_UI', http_status: 200, route: '/projects' }

    // Step 2: Independent project creation via native UI
    const uiProjectTitle = 'RH-027 Native UI Bağımsız Araştırma Projesi'
    const uiSummary = 'RH-027 tekrar üretilebilir temiz kurulum altında Playwright üzerinden oluşturulan ve kalıcılığı yeniden okunan araştırma projesi özeti.'
    await page.getByRole('button', { name: 'Yeni proje' }).click()
    await page.getByLabel('Proje adı').fill(uiProjectTitle)
    await page.getByLabel('Proje özeti').fill(uiSummary)
    await page.getByLabel('Başlangıç tarihi ve saati').fill('2026-12-12T10:30')
    await page.getByLabel('Bağımsız ekip kapasitesi').fill('4')
    await page.getByRole('button', { name: 'Oluşturmaya hazırlan' }).click()
    await page.getByRole('heading', { name: 'Proje oluşturmayı onayla' }).waitFor({ state: 'visible' })
    const [createUiRes] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/projects' && r.request().method() === 'POST'),
      page.getByRole('button', { name: 'Projeyi oluştur' }).click(),
    ])
    assert.equal(createUiRes.status(), 201)
    const uiProjectId = String((await createUiRes.json()).project_id)
    await page.waitForURL((u) => u.pathname === `/projects/${uiProjectId}`, { timeout: 15_000 })
    await page.getByRole('heading', { name: uiProjectTitle }).waitFor({ state: 'visible' })
    uiSteps.ui_create_project = { status: 'PASS', mode: 'NATIVE_PLAYWRIGHT_UI', http_status: 201, project_id: uiProjectId }

    // Step 3: Reload -> re-login -> reread persisted project detail in DOM
    await page.reload()
    await page.waitForURL((u) => u.pathname.endsWith('/login'), { timeout: 15_000 })
    await signInUi(page, 'leader', `/projects/${uiProjectId}`)
    await page.getByRole('heading', { name: uiProjectTitle }).waitFor({ state: 'visible' })
    await page.getByText(uiSummary).first().waitFor({ state: 'visible' })
    uiSteps.ui_reread_project_persistence = { status: 'PASS', mode: 'NATIVE_PLAYWRIGHT_UI', reread_route: `/projects/${uiProjectId}`, persisted_in_dom: true }

    // Step 4: Kanban task status change via native UI
    await page.evaluate((pid) => {
      window.history.pushState(window.history.state, '', `/projects/${pid}`)
      window.dispatchEvent(new PopStateEvent('popstate', { state: window.history.state }))
    }, targets.active_project_id)
    await page.getByRole('heading', { name: targets.active_project_title }).waitFor({ state: 'visible' })
    await page.getByRole('button', { name: 'Kanban', exact: true }).click()
    const nextTaskStatus = targets.task_initial_status === 'todo' ? 'in_progress' : 'done'
    await page.getByRole('button', { name: targets.task_title, exact: true }).click()
    await page.getByLabel('Yeni görev durumu').selectOption(nextTaskStatus)
    await page.getByRole('button', { name: 'Değişikliğe hazırlan' }).click()
    await page.getByRole('heading', { name: 'Görev durumunu onayla' }).waitFor({ state: 'visible' })
    const [taskPatchRes] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === `/api/v1/tasks/${targets.task_id}/status` && r.request().method() === 'PATCH'),
      page.getByRole('button', { name: 'Durumu değiştir' }).click(),
    ])
    assert.equal(taskPatchRes.status(), 200)
    const appliedStatus = (await taskPatchRes.json()).applied_status
    assert.equal(appliedStatus, nextTaskStatus)
    uiSteps.ui_kanban_task_status_change = {
      status: 'PASS',
      mode: 'NATIVE_PLAYWRIGHT_UI',
      http_status: 200,
      from_status: targets.task_initial_status,
      applied_status: appliedStatus,
    }

    // Step 5: Linked project creation & opportunity application flow via native UI
    await page.getByRole('link', { name: 'Projelerim' }).click()
    await page.waitForURL((u) => u.pathname === '/projects', { timeout: 15_000 })
    const linkedTitle = 'RH-027 Fırsat Başvurusu Bağlı Proje'
    await page.getByRole('button', { name: 'Yeni proje' }).click()
    await page.getByLabel('Proje adı').fill(linkedTitle)
    await page.getByLabel('Proje özeti').fill(uiSummary)
    await page.getByLabel('Başlangıç tarihi ve saati').fill('2026-12-12T11:00')
    await page.getByLabel('Proje türü').selectOption('linked')
    await page.getByLabel('Fırsat başlığı veya düzenleyen').fill(targets.open_opportunity_title)
    await page.getByRole('button', { name: 'Fırsatları ara' }).click()
    await page.getByLabel('Bağlanacak fırsat', { exact: true }).selectOption(targets.open_opportunity_id)
    await page.getByRole('button', { name: 'Oluşturmaya hazırlan' }).click()
    const [linkedCreateRes] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/projects' && r.request().method() === 'POST'),
      page.getByRole('button', { name: 'Projeyi oluştur' }).click(),
    ])
    assert.equal(linkedCreateRes.status(), 201)
    const linkedProjectId = String((await linkedCreateRes.json()).project_id)
    await page.waitForURL((u) => u.pathname === `/projects/${linkedProjectId}`, { timeout: 15_000 })

    await page.getByRole('link', { name: 'Fırsat Merkezi', exact: true }).click()
    await page.waitForURL((u) => u.pathname === '/opportunities', { timeout: 15_000 })
    await page.getByRole('link', { name: targets.open_opportunity_title, exact: true }).click()
    await page.getByRole('heading', { name: targets.open_opportunity_title }).waitFor({ state: 'visible' })
    await page.getByLabel('Fırsata bağlı proje').selectOption(linkedProjectId)
    await page.getByText('Aktif liderlik doğrulandı').waitFor({ state: 'visible' })
    await page.getByRole('button', { name: 'Başvuruya hazırlan' }).click()
    await page.getByRole('heading', { name: 'Gönderimi onayla' }).waitFor({ state: 'visible' })
    const [appPostRes] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === `/api/v1/projects/${linkedProjectId}/applications` && r.request().method() === 'POST'),
      page.getByRole('button', { name: 'Başvuruyu gönder' }).click(),
    ])
    assert.equal(appPostRes.status(), 201)
    const applicationId = String((await appPostRes.json()).application_id)
    await page.getByRole('link', { name: 'Başvuruyu görüntüle' }).click()
    await page.getByRole('heading', { name: `Başvuru #${applicationId}` }).waitFor({ state: 'visible' })
    uiSteps.ui_application_flow = {
      status: 'PASS',
      mode: 'NATIVE_PLAYWRIGHT_UI',
      http_status: 201,
      application_id: applicationId,
    }

    // Step 7: Non-empty team recommendation via native UI
    const teamCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const teamPage = await teamCtx.newPage()
    const [recRes] = await Promise.all([
      teamPage.waitForResponse(
        (r) => new URL(r.url()).pathname === `/api/v1/projects/${targets.active_project_id}/recommendations` && r.request().method() === 'GET'
      ),
      signInUi(teamPage, 'leader', `/team-builder/${targets.active_project_id}`),
    ])
    assert.equal(recRes.status(), 200)
    const recPayload = await recRes.json()
    assert.ok(Array.isArray(recPayload.items) && recPayload.items.length >= 1, 'Expected non-empty team recommendations')
    await teamPage.getByRole('heading', { name: 'Aday önerileri' }).waitFor({ state: 'visible' })
    await teamPage.getByText(recPayload.items[0].display_name, { exact: false }).first().waitFor({ state: 'visible' })
    uiSteps.ui_nonempty_team_recommendation = {
      status: 'PASS',
      mode: 'NATIVE_PLAYWRIGHT_UI',
      http_status: 200,
      recommended_count: recPayload.items.length,
      top_score: recPayload.items[0].total_score,
    }
    await teamCtx.close()

    // Step 8: Analytics UI view
    const [analyticsSummaryRes] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/analytics/summary' && r.request().method() === 'GET'),
      page.getByRole('link', { name: 'Analitik', exact: true }).click(),
    ])
    assert.equal(analyticsSummaryRes.status(), 200)
    const analyticsJson = await analyticsSummaryRes.json()
    const currencies = analyticsJson.finance_by_currency.map((c) => c.currency).sort()
    await page.waitForURL((u) => u.pathname === '/analytics', { timeout: 15_000 })
    await page.getByText('TRY').first().waitFor({ state: 'visible' })
    uiSteps.ui_analytics = {
      status: 'PASS',
      mode: 'NATIVE_PLAYWRIGHT_UI',
      http_status: 200,
      currencies,
    }

    // Step 9: Unauthorized access denial on /observatory for student
    await page.evaluate(() => {
      window.history.pushState(window.history.state, '', '/observatory')
      window.dispatchEvent(new PopStateEvent('popstate', { state: window.history.state }))
    })
    await page.getByRole('heading', { name: 'Erişim kısıtlı' }).waitFor({ state: 'visible' })
    assert.equal(await page.getByRole('heading', { name: 'Canlı PostgreSQL kataloğu' }).count(), 0)
    uiSteps.ui_unauthorized_access_denial = {
      status: 'PASS',
      mode: 'NATIVE_PLAYWRIGHT_UI',
      denied_route: '/observatory',
      ui_heading: 'Erişim kısıtlı',
      catalog_http_status: 403,
    }
    await leaderCtx.close()

    // Step 6: Coordinator expense approval via native Budget UI
    const coordCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const coordPage = await coordCtx.newPage()
    await signInUi(coordPage, 'coordinator', `/budgets/${targets.budget_project_id}`)
    await coordPage.getByRole('heading', { name: targets.budget_project_title, exact: true }).waitFor({ state: 'visible' })
    await coordPage.getByRole('button', { name: `${targets.expense_category} giderini onaya hazırla`, exact: true }).click()
    await coordPage.getByRole('heading', { name: 'Gider onayını doğrula' }).waitFor({ state: 'visible' })
    const [approveRes] = await Promise.all([
      coordPage.waitForResponse((r) => new URL(r.url()).pathname === `/api/v1/expenses/${targets.expense_id}/approve` && r.request().method() === 'POST'),
      coordPage.getByRole('button', { name: 'Gideri onayla', exact: true }).click(),
    ])
    assert.equal(approveRes.status(), 200)
    const approveBody = await approveRes.json()
    uiSteps.ui_expense_approval = {
      status: 'PASS',
      mode: 'NATIVE_PLAYWRIGHT_UI',
      http_status: 200,
      approved_amount: targets.expense_amount,
      currency: targets.budget_currency,
      remaining_before: targets.remaining_before,
      remaining_after: approveBody.remaining_amount ?? null,
    }
    await coordCtx.close()

    // Step 10: Admin Observatory live catalog via native UI
    const adminCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const adminPage = await adminCtx.newPage()
    const [catRes] = await Promise.all([
      adminPage.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/observatory/catalog' && r.request().method() === 'GET'),
      signInUi(adminPage, 'admin', '/observatory'),
    ])
    assert.equal(catRes.status(), 200)
    const catJson = await catRes.json()
    await adminPage.getByRole('heading', { name: 'Canlı PostgreSQL kataloğu' }).waitFor({ state: 'visible' })
    await adminPage.getByText('0032_secure_administration').first().waitFor({ state: 'visible' })
    uiSteps.ui_admin_observatory = {
      status: 'PASS',
      mode: 'NATIVE_PLAYWRIGHT_UI',
      http_status: 200,
      tables: catJson.overview.tables,
      procedures: catJson.overview.procedures,
      views: catJson.overview.views,
      functions: catJson.overview.functions,
      force_rls_tables: catJson.overview.force_rls_tables,
      rls_policies: catJson.security.policies.length,
    }
    await adminCtx.close()

    uiSteps.ui_library_write = {
      status: 'NOT_REHEARSED',
      note: 'Not executed in standalone RH-027 demo rehearsal; verified separately in canonical Chromium E2E (library-mentor.spec.ts, security-acceptance.spec.ts, core-e2e.spec.ts).',
    }
    uiSteps.ui_mentor_write = {
      status: 'NOT_REHEARSED',
      note: 'Not executed in standalone RH-027 demo rehearsal; verified separately in canonical Chromium E2E (library-mentor.spec.ts, core-e2e.spec.ts).',
    }
  } finally {
    await browser.close()
  }
  return uiSteps
}

const httpResult = await runHttpRehearsal()
const uiResult = await runNativeUiRehearsal()
const summary = {
  http_rehearsal: httpResult,
  native_ui_rehearsal: uiResult,
  rehearsed_ui_step_count: Object.values(uiResult).filter((s) => s.status === 'PASS').length,
  not_rehearsed_ui_step_count: Object.values(uiResult).filter((s) => s.status === 'NOT_REHEARSED').length,
}
writeFileSync(args.out, JSON.stringify(summary, null, 2) + '\n', 'utf8')
console.log(
  `RH027_DEMO_REHEARSAL_PASS http_create=${httpResult.create} http_student_obs=${httpResult.student_observatory} `
  + `http_admin_obs=${httpResult.admin_observatory} ui_passed=${summary.rehearsed_ui_step_count} ui_not_rehearsed=${summary.not_rehearsed_ui_step_count}`
)
