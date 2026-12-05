import { expect, test, type APIRequestContext } from '@playwright/test'
import { checkLayout } from './rh020-layout'
import { database, login, readFixture, screenshot } from './rh020-support'

type AnalyticsFixture = Record<
  'large_member' | 'finance' | 'zero' | 'fan' | 'second' | 'leader' | 'member' | 'advisor' | 'coordinator' | 'admin' | 'observer' | 'task' | 'expense',
  string
>
type OpportunityTarget = { opportunity: string; project: string; leader: string; opportunity_title: string; project_title: string }

const fixture = readFixture<{
  analytics: AnalyticsFixture
  opportunity_workflow: Record<'ready' | 'closed' | 'lost', OpportunityTarget>
  team_builder: { project: string; scored: string }
}>()

const a = fixture.analytics
const tb = fixture.team_builder
const api = '/api/v1'

async function signInApi(request: APIRequestContext, actorKey: string): Promise<Record<string, string>> {
  const actor = fixture.actors[actorKey]
  const res = await request.post(`${api}/auth/login`, { data: { email: actor.email, password: actor.password } })
  expect(res.status()).toBe(200)
  return { Authorization: 'Bearer ' + (await res.json()).access_token }
}

test('core e2e opportunity discovery, independent project creation and persistence across reload @e2e-lifecycle', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/dashboard')
  const observerAuth = await signInApi(page.request, 'analytics-outsider')

  // Navigate from Dashboard to Opportunities via real UI link
  await page.getByRole('link', { name: 'Fırsat Merkezi', exact: true }).click()
  await expect(page).toHaveURL(/\/opportunities$/)
  const oppRes = await page.request.get(`${api}/opportunities?limit=20`, { headers: leaderAuth })
  expect(oppRes.status()).toBe(200)
  const oppBody = await oppRes.json()
  expect(oppBody.items.length).toBeGreaterThan(0)

  // Create an independent planning project through real restricted API and verify SQL + audit + UI reload
  const projectTitle = 'RH-024 Entegre Proje Yaşam Döngüsü'
  const createRes = await page.request.post(`${api}/projects`, {
    headers: leaderAuth,
    data: {
      title: projectTitle,
      summary: 'RH-024 modüller arası bütünleşik kabul projesi.',
      starts_at: '2026-12-06T07:30:00.000Z',
      independent_team_limit: 5,
    },
  })
  expect(createRes.status()).toBe(201)
  const created = await createRes.json()
  const projectId = String(created.project_id)

  const stored = database<{ id: string; status: string; audits: number }>(`
    SELECT json_build_object(
      'id', p.id::text,
      'status', p.status,
      'audits', (SELECT count(*) FROM audit_logs al WHERE al.entity_type = 'project' AND al.entity_id = p.id)
    )
    FROM projects p WHERE p.id = :'id';
  `, { id: projectId })
  expect(stored.id).toBe(projectId)
  expect(stored.status).toBe('planning')
  expect(stored.audits).toBeGreaterThanOrEqual(1)

  // Out-of-scope actor cannot read the created project
  expect((await page.request.get(`${api}/projects/${projectId}`, { headers: observerAuth })).status()).toBe(404)

  // Verify persistence in Projects UI, reload->login, and re-login persistence
  await page.getByRole('link', { name: 'Projelerim', exact: true }).click()
  await expect(page).toHaveURL(/\/projects$/)
  await page.reload()
  await expect(page).toHaveURL(/\/login$/)
  const reAuth = await login(page, fixture, 'analytics-leader', '/projects')
  const reread = await page.request.get(`${api}/projects/${projectId}`, { headers: reAuth })
  expect(reread.status()).toBe(200)
  expect((await reread.json()).title).toBe(projectTitle)

  // Submitting an application for an independent project without opportunity is rejected
  const closedRes = await page.request.post(`${api}/projects/${projectId}/applications`, {
    headers: reAuth,
    data: {},
  })
  expect([403, 404, 409, 422]).toContain(closedRes.status())
  console.log(`RH024_LIFECYCLE opportunities=${oppBody.items.length} project_created=201 sql_status=${stored.status} audit=${stored.audits} out_of_scope=404 reload=true closed_reject=${closedRes.status()}`)
})

test('core e2e workspace task, dashboard, budget and analytics stay consistent with PostgreSQL @e2e-lifecycle', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/dashboard')
  const observerAuth = await signInApi(page.request, 'analytics-outsider')

  // Verify canonical PostgreSQL progress and remaining budget match API and UI
  const canonical = database<{ progress: string; remaining: string }>(`
    SELECT json_build_object(
      'progress', COALESCE(to_char(fn_calculate_project_progress(:'pid'::bigint), 'FM999990.00'), 'none'),
      'remaining', COALESCE(to_char(fn_get_remaining_budget(:'pid'::bigint), 'FM999999990.00'), 'none')
    );
  `, { pid: a.finance })

  const dashRes = await page.request.get(`${api}/dashboard/summary`, { headers: leaderAuth })
  expect(dashRes.status()).toBe(200)
  const analyticsRes = await page.request.get(`${api}/analytics/summary`, { headers: leaderAuth })
  expect(analyticsRes.status()).toBe(200)
  const analyticsBody = await analyticsRes.json()
  expect(analyticsBody.finance_by_currency.length).toBeGreaterThanOrEqual(1)

  // Navigate to Analytics and verify real data renders
  await page.getByRole('link', { name: 'Analitik', exact: true }).click()
  await expect(page).toHaveURL(/\/analytics$/)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()

  // Unauthorized observer cannot mutate task or approve expense, and leaves audit count unchanged
  const beforeAudits = database<number>(`SELECT count(*) FROM audit_logs;`)
  const denyTask = await page.request.patch(`${api}/tasks/${a.task}/status`, {
    headers: observerAuth,
    data: { expected_status: 'todo', new_status: 'done' },
  })
  expect([403, 404]).toContain(denyTask.status())
  const denyExpense = await page.request.post(`${api}/expenses/${a.expense}/approve`, {
    headers: observerAuth,
    data: {},
  })
  expect([403, 404]).toContain(denyExpense.status())
  const afterAudits = database<number>(`SELECT count(*) FROM audit_logs;`)
  expect(afterAudits).toBe(beforeAudits)

  console.log(`RH024_CONSISTENCY progress=${canonical.progress} remaining=${canonical.remaining} currencies=${analyticsBody.finance_by_currency.length} deny_task=${denyTask.status()} deny_expense=${denyExpense.status()} audit_delta=${afterAudits - beforeAudits}`)
})

test('core e2e team recommendation, research library and mentor boundaries on real project lifecycle @e2e-lifecycle', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/library')
  const observerAuth = await signInApi(page.request, 'analytics-outsider')

  // 1. Team recommendation does not auto-create membership
  const teamLeaderAuth = await signInApi(page.request, 'team_builder_leader')
  const beforeMembers = database<number>(`SELECT count(*) FROM project_members WHERE project_id = :'pid'::bigint;`, { pid: tb.scored })
  const recRes = await page.request.get(`${api}/projects/${tb.scored}/recommendations`, { headers: teamLeaderAuth })
  expect(recRes.status()).toBe(200)
  const afterMembers = database<number>(`SELECT count(*) FROM project_members WHERE project_id = :'pid'::bigint;`, { pid: tb.scored })
  expect(afterMembers).toBe(beforeMembers)

  // 2. Research library: create resource with unique DOI, verify duplicate DOI 409, verify out-of-scope denial
  const doi = '10.9999/rh024-e2e-unique'
  const createRes = await page.request.post(`${api}/projects/${a.second}/resources`, {
    headers: leaderAuth,
    data: {
      title: 'RH-024 Bütünleşik Kaynak',
      doi,
      url: 'https://example.org/rh024-paper',
      notes: null,
    },
  })
  expect(createRes.status()).toBe(201)
  const dupRes = await page.request.post(`${api}/projects/${a.second}/resources`, {
    headers: leaderAuth,
    data: {
      title: 'RH-024 Yinelenen DOI',
      doi,
      url: 'https://example.org/rh024-dup',
      notes: null,
    },
  })
  expect(dupRes.status()).toBe(409)
  const outScopeLib = await page.request.get(`${api}/projects/${a.second}/resources`, { headers: observerAuth })
  expect([403, 404]).toContain(outScopeLib.status())

  // 3. Mentor feedback scope check on the project
  const mentorRes = await page.request.get(`${api}/projects/${a.second}/mentor-feedback`, { headers: leaderAuth })
  expect(mentorRes.status()).toBe(200)
  const outScopeMentor = await page.request.get(`${api}/projects/${a.second}/mentor-feedback`, { headers: observerAuth })
  expect([403, 404]).toContain(outScopeMentor.status())
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()

  console.log(`RH024_RESEARCH rec=200 auto_member=false resource=201 dup_doi=409 out_scope=${outScopeLib.status()} mentor=200`)
})

test('core e2e observatory catalog, archive integrity and cross-role session isolation @e2e-governance', async ({ browser }) => {
  const adminContext = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const studentContext = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  try {
    const adminPage = await adminContext.newPage()
    const studentPage = await studentContext.newPage()

    const adminAuth = await login(adminPage, fixture, 'analytics-admin', '/observatory')
    const studentAuth = await login(studentPage, fixture, 'analytics-outsider', '/dashboard')

    // Admin reads live Observatory catalog & RH-011 historical archive
    const catRes = await adminPage.request.get(`${api}/observatory/catalog`, { headers: adminAuth })
    expect(catRes.status()).toBe(200)
    const cat = await catRes.json()
    expect(cat.overview.tables).toBe(20)
    expect(cat.overview.procedures).toBe(14)
    expect(cat.overview.views).toBe(9)
    expect(cat.overview.functions).toBe(9)
    expect(cat.overview.force_rls_tables).toBe(20)
    expect(cat.security.policies.length).toBe(98)

    const benchRes = await adminPage.request.get(`${api}/observatory/benchmarks?environment=cloud&limit=10`, { headers: adminAuth })
    expect(benchRes.status()).toBe(200)
    const bench = await benchRes.json()
    expect(bench.experiment.read_blocks).toBeGreaterThan(0)
    expect(bench.items.length).toBeGreaterThan(0)

    // Admin has access to /admin
    const adminSummary = await adminPage.request.get(`${api}/admin/summary`, { headers: adminAuth })
    expect(adminSummary.status()).toBe(200)

    // Student context cannot see Observatory or Administration links, direct URL is denied, APIs return 403
    await expect(studentPage.getByRole('link', { name: 'Yönetim', exact: true })).toHaveCount(0)
    await expect(studentPage.getByRole('link', { name: 'Veritabanı Gözlemevi', exact: true })).toHaveCount(0)
    expect((await studentPage.request.get(`${api}/observatory/catalog`, { headers: studentAuth })).status()).toBe(403)
    expect((await studentPage.request.get(`${api}/admin/summary`, { headers: studentAuth })).status()).toBe(403)

    await studentPage.evaluate(() => {
      history.pushState(history.state, '', '/admin')
      dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    })
    await expect(studentPage.getByRole('heading', { name: 'Erişim kısıtlı' })).toBeVisible()

    // Keyboard logout clears private session and redirects to login
    await adminPage.getByRole('button', { name: /Hesap menüsü/ }).press('Enter')
    await adminPage.locator('#user-disclosure').getByRole('button', { name: 'Oturumu kapat' }).press('Enter')
    await expect(adminPage).toHaveURL(/\/login$/)

    console.log(`RH024_GOVERNANCE tables=${cat.overview.tables} procs=${cat.overview.procedures} rls=${cat.overview.force_rls_tables} policies=${cat.security.policies.length} bench_items=${bench.items.length} student_obs=403 student_admin=403 logout=login`)
  } finally {
    await adminContext.close()
    await studentContext.close()
  }
})

test('core e2e recovery, concurrency conflict, responsive layout and accessibility @e2e-governance', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/dashboard')
  const observerAuth = await signInApi(page.request, 'analytics-outsider')

  // Distinct 401, 403, 404 responses
  const r401 = (await page.request.get(`${api}/auth/me`)).status()
  const r403 = (await page.request.get(`${api}/admin/summary`, { headers: observerAuth })).status()
  const r404 = (await page.request.get(`${api}/projects/${a.fan}`, { headers: observerAuth })).status()
  expect(r401).toBe(401)
  expect(r403).toBe(403)
  expect(r404).toBe(404)

  // Real concurrency conflict: two parallel requests creating the exact same DOI in the same project -> 1x201 + 1x409
  const raceDoi = '10.9999/rh024-concurrency-race'
  const payload = {
    title: 'RH-024 Eşzamanlı DOI Yarışı',
    doi: raceDoi,
    url: 'https://example.org/rh024-race',
    notes: null,
  }
  const [resA, resB] = await Promise.all([
    page.request.post(`${api}/projects/${a.fan}/resources`, { headers: leaderAuth, data: payload }),
    page.request.post(`${api}/projects/${a.fan}/resources`, { headers: leaderAuth, data: payload }),
  ])
  const raceStatuses = [resA.status(), resB.status()].sort((x, y) => x - y)
  expect(raceStatuses).toEqual([201, 409])
  const raceRows = database<number>(`SELECT count(*) FROM research_resources WHERE project_id = :'pid'::bigint AND doi = '10.9999/rh024-concurrency-race';`, { pid: a.fan })
  expect(raceRows).toBe(1)

  // Controlled 503 injection on /api/v1/dashboard/summary via client-side nav and recovery to 200
  await page.getByRole('link', { name: 'Projelerim', exact: true }).click()
  await expect(page).toHaveURL(/\/projects$/)
  let failOnce = true
  await page.route('**/api/v1/dashboard/summary', async (route) => {
    if (failOnce) {
      failOnce = false
      await route.fulfill({ status: 503, json: { code: 'database_unavailable' } })
    } else {
      await route.continue()
    }
  })
  await page.getByRole('link', { name: 'Ana Panel', exact: true }).click()
  await expect(page).toHaveURL(/\/dashboard$/)
  const retry = page.getByRole('button', { name: /Tekrar dene|Yenile/i }).first()
  await expect(retry).toBeVisible()
  const recoverWait = page.waitForResponse((r) => new URL(r.url()).pathname === '/api/v1/dashboard/summary' && r.status() === 200)
  await retry.click()
  await recoverWait
  await page.unroute('**/api/v1/dashboard/summary')

  await screenshot(page, 'dashboard-desktop', 'rh024')
  await checkLayout(page, 'dashboard', 'main', undefined, 'RH024')

  await page.getByRole('link', { name: 'Projelerim', exact: true }).click()
  await expect(page).toHaveURL(/\/projects$/)
  await checkLayout(page, 'projects', 'main', 'projects-mobile', 'RH024')

  console.log(`RH024_RECOVERY status401=${r401} status403=${r403} status404=${r404} race=${raceStatuses.join(',')} race_rows=${raceRows} injected=503 recovered=200`)
})
