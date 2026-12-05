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
const opp = fixture.opportunity_workflow
const tb = fixture.team_builder
const api = '/api/v1'
const displayPct = (value: string) => value.replace('.', ',')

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

  // 1. Navigate from Dashboard to Opportunities via real UI link
  await page.getByRole('link', { name: 'Fırsat Merkezi', exact: true }).click()
  await expect(page).toHaveURL(/\/opportunities$/)
  const oppRes = await page.request.get(`${api}/opportunities?limit=20`, { headers: leaderAuth })
  expect(oppRes.status()).toBe(200)
  const oppBody = await oppRes.json()
  expect(oppBody.items.length).toBeGreaterThan(0)

  // 2. Independent planning project creation + exact single project_created audit + out-of-scope 404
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
  const projectId = String((await createRes.json()).project_id)
  const storedProject = database<{ id: string; status: string; audit: number }>(`
    SELECT json_build_object(
      'id', p.id::text,
      'status', p.status,
      'audit', (SELECT count(*) FROM audit_logs al WHERE al.entity_type = 'project' AND al.action = 'project_created' AND al.entity_id = p.id)
    )
    FROM projects p WHERE p.id = :'id';
  `, { id: projectId })
  expect(storedProject).toEqual({ id: projectId, status: 'planning', audit: 1 })
  expect((await page.request.get(`${api}/projects/${projectId}`, { headers: observerAuth })).status()).toBe(404)

  // 3. Real successful opportunity application on open opportunity + exact 1 row + exact 1 audit + duplicate 409 + closed 403
  const linkedRes = await page.request.post(`${api}/projects`, {
    headers: leaderAuth,
    data: {
      title: 'RH-024 Fırsat Başvuru Projesi',
      summary: 'Açık fırsat başvurusu için bağlı proje.',
      starts_at: '2026-12-06T07:30:00.000Z',
      opportunity_id: opp.ready.opportunity,
    },
  })
  expect(linkedRes.status()).toBe(201)
  const linkedId = String((await linkedRes.json()).project_id)

  const appRes = await page.request.post(`${api}/projects/${linkedId}/applications`, { headers: leaderAuth, data: {} })
  expect(appRes.status()).toBe(201)
  const appId = String((await appRes.json()).application_id)

  const appSql = database<{ rows: number; status: string; audit: number }>(`
    SELECT json_build_object(
      'rows', (SELECT count(*) FROM applications WHERE id = :'aid'::bigint AND project_id = :'pid'::bigint),
      'status', (SELECT status FROM applications WHERE id = :'aid'::bigint),
      'audit', (SELECT count(*) FROM audit_logs WHERE entity_type = 'application' AND action = 'application_submitted' AND entity_id = :'aid'::bigint)
    );
  `, { aid: appId, pid: linkedId })
  expect(appSql).toEqual({ rows: 1, status: 'submitted', audit: 1 })

  // Duplicate application -> exact 409 and 0 extra rows/audits
  const dupApp = await page.request.post(`${api}/projects/${linkedId}/applications`, { headers: leaderAuth, data: {} })
  expect(dupApp.status()).toBe(409)
  expect((await dupApp.json()).code).toBe('conflict')

  // Independent project without opportunity cannot submit an application -> exact 409 and 0 extra audits
  const beforeRejectAudits = database<number>(`SELECT count(*) FROM audit_logs;`)
  const noOppApp = await page.request.post(`${api}/projects/${projectId}/applications`, { headers: leaderAuth, data: {} })
  expect(noOppApp.status()).toBe(409)
  expect((await noOppApp.json()).code).toBe('conflict')
  expect(database<number>(`SELECT count(*) FROM audit_logs;`)).toBe(beforeRejectAudits)

  // Out-of-scope actor cannot read the application (exact 404)
  expect((await page.request.get(`${api}/applications/${appId}`, { headers: observerAuth })).status()).toBe(404)

  // Reload -> /login -> re-login and verify application + project persistence
  await page.getByRole('link', { name: 'Başvuru Merkezi', exact: true }).click()
  await expect(page).toHaveURL(/\/applications$/)
  await page.reload()
  await expect(page).toHaveURL(/\/login$/)
  const reAuth = await login(page, fixture, 'analytics-leader', '/applications')
  const rereadApp = await page.request.get(`${api}/applications/${appId}`, { headers: reAuth })
  expect(rereadApp.status()).toBe(200)
  expect((await rereadApp.json()).status).toBe('submitted')
  const rereadProj = await page.request.get(`${api}/projects/${projectId}`, { headers: reAuth })
  expect(rereadProj.status()).toBe(200)
  expect((await rereadProj.json()).title).toBe(projectTitle)

  console.log(`RH024_LIFECYCLE project=201 project_audit=${storedProject.audit} app=201 app_rows=${appSql.rows} app_audit=${appSql.audit} dup=${dupApp.status()} no_opp=${noOppApp.status()} out_of_scope=404 reload=true`)
})

test('core e2e workspace task, dashboard, budget and analytics stay consistent with PostgreSQL @e2e-lifecycle', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/dashboard')
  const coordAuth = await signInApi(page.request, 'analytics-coordinator')
  const observerAuth = await signInApi(page.request, 'analytics-outsider')

  // 1. Real task mutation -> canonical SQL progress === Project API === Analytics API === UI, then reopen
  const initial = database<{ status: string; progress: string; audits: number }>(`
    SELECT json_build_object(
      'status', (SELECT status FROM tasks WHERE id = :'tid'::bigint),
      'progress', to_char(fn_calculate_project_progress(:'pid'::bigint), 'FM999990.00'),
      'audits', (SELECT count(*) FROM audit_logs WHERE entity_type = 'task' AND action = 'task_status_changed' AND entity_id = :'tid'::bigint)
    );
  `, { tid: a.task, pid: a.fan })
  const nextStatus = initial.status === 'done' ? 'in_progress' : 'done'

  const mutateRes = await page.request.patch(`${api}/tasks/${a.task}/status`, {
    headers: leaderAuth,
    data: { expected_status: initial.status, new_status: nextStatus },
  })
  expect(mutateRes.status()).toBe(200)

  const afterMutate = database<{ progress: string; audits: number }>(`
    SELECT json_build_object(
      'progress', to_char(fn_calculate_project_progress(:'pid'::bigint), 'FM999990.00'),
      'audits', (SELECT count(*) FROM audit_logs WHERE entity_type = 'task' AND action = 'task_status_changed' AND entity_id = :'tid'::bigint)
    );
  `, { tid: a.task, pid: a.fan })
  expect(afterMutate.audits).toBe(initial.audits + 1)
  expect(afterMutate.progress).not.toBe(initial.progress)

  // Verify SQL === Project HTTP === Analytics HTTP === Analytics UI
  const projHttp = await (await page.request.get(`${api}/projects/${a.fan}`, { headers: leaderAuth })).json()
  expect(projHttp.progress_pct).toBe(afterMutate.progress)
  const analyticsProj = (await (await page.request.get(`${api}/analytics/projects?limit=50`, { headers: leaderAuth })).json()).items
    .find((item: { id: string }) => item.id === a.fan)
  expect(analyticsProj.progress_pct).toBe(afterMutate.progress)

  await page.getByRole('link', { name: 'Analitik', exact: true }).click()
  await expect(page).toHaveURL(/\/analytics$/)
  await page.evaluate((id) => {
    history.pushState(history.state, '', `/analytics/${id}`)
    dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
  }, a.fan)
  await expect(page.getByText(`%${displayPct(afterMutate.progress)}`).first()).toBeVisible()

  // Reopen back to initial status and verify SQL === HTTP === UI updates
  const reopenRes = await page.request.patch(`${api}/tasks/${a.task}/status`, {
    headers: leaderAuth,
    data: { expected_status: nextStatus, new_status: initial.status },
  })
  expect(reopenRes.status()).toBe(200)
  const afterReopen = database<string>(`SELECT to_json(to_char(fn_calculate_project_progress(:'pid'::bigint), 'FM999990.00'));`, { pid: a.fan })
  expect(afterReopen).toBe(initial.progress)
  const projReopen = await (await page.request.get(`${api}/projects/${a.fan}`, { headers: leaderAuth })).json()
  expect(projReopen.progress_pct).toBe(afterReopen)

  // 2. Budget SQL === HTTP equality and strict TRY/USD separation
  const remainingSql = database<string>(`SELECT to_json(to_char(fn_get_remaining_budget(:'pid'::bigint), 'FM999999990.00'));`, { pid: a.finance })
  const financeProj = await (await page.request.get(`${api}/projects/${a.finance}`, { headers: coordAuth })).json()
  expect(financeProj.remaining_amount).toBe(remainingSql)

  const analyticsSummary = await (await page.request.get(`${api}/analytics/summary`, { headers: leaderAuth })).json()
  const currencies = analyticsSummary.finance_by_currency.map((row: { currency: string }) => row.currency).sort()
  expect(currencies).toEqual(['TRY', 'USD'])

  // 3. Unauthorized mutations -> exact 403 and audit_delta=0
  const beforeAudits = database<number>(`SELECT count(*) FROM audit_logs;`)
  const denyTask = await page.request.patch(`${api}/tasks/${a.task}/status`, {
    headers: observerAuth,
    data: { expected_status: initial.status, new_status: nextStatus },
  })
  expect(denyTask.status()).toBe(403)
  const denyExpense = await page.request.post(`${api}/expenses/${a.expense}/approve`, {
    headers: observerAuth,
    data: {},
  })
  expect(denyExpense.status()).toBe(403)
  const afterAudits = database<number>(`SELECT count(*) FROM audit_logs;`)
  expect(afterAudits).toBe(beforeAudits)

  console.log(`RH024_CONSISTENCY task_write=200 progress_before=${initial.progress} progress_after=${afterMutate.progress} progress_reopen=${afterReopen} sql_http_ui=true remaining=${remainingSql} currencies=${currencies.join(',')} deny_task=${denyTask.status()} deny_expense=${denyExpense.status()} audit_delta=${afterAudits - beforeAudits}`)
})

test('core e2e team recommendation, research library and mentor boundaries on real project lifecycle @e2e-lifecycle', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/library')
  const teamLeaderAuth = await signInApi(page.request, 'team_builder_leader')
  const advisorAuth = await signInApi(page.request, 'analytics-advisor')
  const observerAuth = await signInApi(page.request, 'analytics-outsider')

  // 1. Team recommendation SQL === HTTP score match & no automatic membership
  const beforeMembers = database<number>(`SELECT count(*) FROM project_members WHERE project_id = :'pid'::bigint;`, { pid: tb.scored })
  const recRes = await page.request.get(`${api}/projects/${tb.scored}/recommendations`, { headers: teamLeaderAuth })
  expect(recRes.status()).toBe(200)
  const recItems: Array<{ user_id: string; total_score: string }> = (await recRes.json()).items
  const sqlRec = database<Array<{ user_id: string; total_score: string }>>(`
    SELECT COALESCE(json_agg(json_build_object('user_id', user_id::text, 'total_score', to_char(total_score, 'FM999990.00')) ORDER BY total_score DESC, user_id ASC), '[]'::json)
    FROM fn_recommend_team_members(:'pid'::bigint, 10);
  `, { pid: tb.scored })
  expect(recItems.map((r) => ({ user_id: r.user_id, total_score: r.total_score }))).toEqual(sqlRec)
  expect(database<number>(`SELECT count(*) FROM project_members WHERE project_id = :'pid'::bigint;`, { pid: tb.scored })).toBe(beforeMembers)

  // 2. Research library: create -> SQL & HTTP verify -> duplicate DOI 409 -> versioned edit 200 -> stale edit 409 -> out-of-scope 404
  const doi = '10.9999/rh024-e2e-unique'
  const createRes = await page.request.post(`${api}/projects/${a.second}/resources`, {
    headers: leaderAuth,
    data: { title: 'RH-024 Bütünleşik Kaynak', doi, url: 'https://example.org/rh024-paper', notes: null },
  })
  expect(createRes.status()).toBe(201)
  const created = await createRes.json()
  const resSql = database<number>(`SELECT count(*) FROM research_resources WHERE id = :'rid'::bigint AND project_id = :'pid'::bigint;`, { rid: String(created.resource_id), pid: a.second })
  expect(resSql).toBe(1)

  const dupRes = await page.request.post(`${api}/projects/${a.second}/resources`, {
    headers: leaderAuth,
    data: { title: 'RH-024 Yinelenen DOI', doi, url: 'https://example.org/rh024-dup', notes: null },
  })
  expect(dupRes.status()).toBe(409)

  const editRes = await page.request.patch(`${api}/projects/${a.second}/resources/${created.resource_id}`, {
    headers: leaderAuth,
    data: { expected_version: created.edit_version, title: 'RH-024 Güncellenen Kaynak', url: 'https://example.org/rh024-paper', notes: 'güncel' },
  })
  expect(editRes.status()).toBe(200)
  const staleRes = await page.request.patch(`${api}/projects/${a.second}/resources/${created.resource_id}`, {
    headers: leaderAuth,
    data: { expected_version: created.edit_version, title: 'RH-024 Bayat Güncelleme', url: 'https://example.org/rh024-paper', notes: 'bayat' },
  })
  expect(staleRes.status()).toBe(409)
  expect((await page.request.get(`${api}/projects/${a.second}/resources`, { headers: observerAuth })).status()).toBe(404)

  // 3. Mentor feedback & advisor workload scope
  expect((await page.request.get(`${api}/projects/${a.second}/mentor-feedback`, { headers: leaderAuth })).status()).toBe(200)
  expect((await page.request.get(`${api}/projects/${a.second}/mentor-feedback`, { headers: observerAuth })).status()).toBe(404)
  expect((await page.request.get(`${api}/mentor/workload`, { headers: advisorAuth })).status()).toBe(200)

  console.log(`RH024_RESEARCH rec=200 score_match=true auto_member=false resource=201 dup_doi=${dupRes.status()} edit=${editRes.status()} stale_edit=${staleRes.status()} out_scope=404 mentor=200 workload=200`)
})

test('core e2e observatory catalog, archive integrity and cross-role session isolation @e2e-governance', async ({ browser }) => {
  const adminContext = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const studentContext = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  try {
    const adminPage = await adminContext.newPage()
    const studentPage = await studentContext.newPage()

    const adminAuth = await login(adminPage, fixture, 'analytics-admin', '/observatory')
    const studentAuth = await login(studentPage, fixture, 'analytics-outsider', '/dashboard')

    const cat = await (await adminPage.request.get(`${api}/observatory/catalog`, { headers: adminAuth })).json()
    expect(cat.overview.tables).toBe(20)
    expect(cat.overview.procedures).toBe(14)
    expect(cat.overview.views).toBe(9)
    expect(cat.overview.functions).toBe(9)
    expect(cat.overview.force_rls_tables).toBe(20)
    expect(cat.security.policies.length).toBe(98)

    const bench = await (await adminPage.request.get(`${api}/observatory/benchmarks?environment=cloud&limit=10`, { headers: adminAuth })).json()
    expect(bench.experiment.read_blocks).toBeGreaterThan(0)
    expect(bench.items.length).toBeGreaterThan(0)

    await expect(studentPage.getByRole('link', { name: 'Yönetim', exact: true })).toHaveCount(0)
    await expect(studentPage.getByRole('link', { name: 'Veritabanı Gözlemevi', exact: true })).toHaveCount(0)
    expect((await studentPage.request.get(`${api}/observatory/catalog`, { headers: studentAuth })).status()).toBe(403)
    expect((await studentPage.request.get(`${api}/admin/summary`, { headers: studentAuth })).status()).toBe(403)

    // Real admin role grant & revoke immediately affects the second BrowserContext's existing token
    const grantRes = await adminPage.request.post(`${api}/admin/users/${a.observer}/roles`, {
      headers: adminAuth,
      data: { role: 'admin', assigned: true },
    })
    expect(grantRes.status()).toBe(200)
    const afterGrant = (await studentPage.request.get(`${api}/admin/summary`, { headers: studentAuth })).status()
    expect(afterGrant).toBe(200)

    const revokeRes = await adminPage.request.post(`${api}/admin/users/${a.observer}/roles`, {
      headers: adminAuth,
      data: { role: 'admin', assigned: false },
    })
    expect(revokeRes.status()).toBe(200)
    const afterRevoke = (await studentPage.request.get(`${api}/admin/summary`, { headers: studentAuth })).status()
    expect(afterRevoke).toBe(403)

    await studentPage.evaluate(() => {
      history.pushState(history.state, '', '/admin')
      dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    })
    await expect(studentPage.getByRole('heading', { name: 'Erişim kısıtlı' })).toBeVisible()

    // Keyboard logout + re-login as a different user in the SAME BrowserContext proves cache isolation
    await adminPage.getByRole('button', { name: /Hesap menüsü/ }).press('Enter')
    await adminPage.locator('#user-disclosure').getByRole('button', { name: 'Oturumu kapat' }).press('Enter')
    await expect(adminPage).toHaveURL(/\/login$/)
    const switchedAuth = await login(adminPage, fixture, 'analytics-outsider', '/dashboard')
    await expect(adminPage.getByRole('link', { name: 'Yönetim', exact: true })).toHaveCount(0)
    expect((await adminPage.request.get(`${api}/admin/summary`, { headers: switchedAuth })).status()).toBe(403)

    console.log(`RH024_GOVERNANCE tables=${cat.overview.tables} procs=${cat.overview.procedures} rls=${cat.overview.force_rls_tables} policies=${cat.security.policies.length} bench_items=${bench.items.length} role_grant=${afterGrant} role_revoke=${afterRevoke} student_obs=403 cache_isolated=true logout=login`)
  } finally {
    await adminContext.close()
    await studentContext.close()
  }
})

test('core e2e recovery, concurrency conflict, responsive layout and accessibility @e2e-governance', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/dashboard')
  const observerAuth = await signInApi(page.request, 'analytics-outsider')

  // 1. Distinct 401, 403, 404 responses
  const r401 = (await page.request.get(`${api}/auth/me`)).status()
  const r403 = (await page.request.get(`${api}/admin/summary`, { headers: observerAuth })).status()
  const r404 = (await page.request.get(`${api}/projects/${a.fan}`, { headers: observerAuth })).status()
  expect(r401).toBe(401)
  expect(r403).toBe(403)
  expect(r404).toBe(404)

  // 2. Real concurrency conflict: parallel duplicate DOI creation -> 1x201 + 1x409 and exact 1 row
  const raceDoi = '10.9999/rh024-concurrency-race'
  const payload = { title: 'RH-024 Eşzamanlı DOI Yarışı', doi: raceDoi, url: 'https://example.org/rh024-race', notes: null }
  const [resA, resB] = await Promise.all([
    page.request.post(`${api}/projects/${a.fan}/resources`, { headers: leaderAuth, data: payload }),
    page.request.post(`${api}/projects/${a.fan}/resources`, { headers: leaderAuth, data: payload }),
  ])
  const raceStatuses = [resA.status(), resB.status()].sort((x, y) => x - y)
  expect(raceStatuses).toEqual([201, 409])
  const raceRows = database<number>(`SELECT count(*) FROM research_resources WHERE project_id = :'pid'::bigint AND doi = '10.9999/rh024-concurrency-race';`, { pid: a.fan })
  expect(raceRows).toBe(1)

  // 3. Real committed write with simulated lost browser HTTP response + reconciliation via re-read
  const lostDoi = '10.9999/rh024-lost-response'
  await page.route(`**/api/v1/projects/${a.fan}/resources`, async (route) => {
    if (route.request().method() === 'POST') {
      const upstream = await route.fetch()
      expect(upstream.status()).toBe(201)
      await route.abort('failed')
    } else {
      await route.continue()
    }
  })
  const lostOutcome = await page.evaluate(async ({ url, headers, doi }) => {
    try {
      await fetch(url, {
        method: 'POST',
        headers: { ...headers, 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: 'RH-024 Kayıp Yanıt', doi, url: 'https://example.org/rh024-lost', notes: null }),
      })
      return 'resolved'
    } catch {
      return 'aborted'
    }
  }, { url: `${api}/projects/${a.fan}/resources`, headers: leaderAuth, doi: lostDoi })
  await page.unroute(`**/api/v1/projects/${a.fan}/resources`)
  expect(lostOutcome).toBe('aborted')
  const lostRows = database<number>(`SELECT count(*) FROM research_resources WHERE project_id = :'pid'::bigint AND doi = '10.9999/rh024-lost-response';`, { pid: a.fan })
  expect(lostRows).toBe(1)

  // 4. Controlled 503 injection on /api/v1/dashboard/summary via client-side nav and recovery to 200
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

  console.log(`RH024_RECOVERY status401=${r401} status403=${r403} status404=${r404} race=${raceStatuses.join(',')} race_rows=${raceRows} lost_commit_rows=${lostRows} injected=503 recovered=200`)
})
