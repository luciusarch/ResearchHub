import { expect, test, type APIRequestContext } from '@playwright/test'
import { formatMoney } from '../src/utils/format'
import { database, login, readFixture, screenshot } from './rh020-support'

type AnalyticsFixture = Record<
  'large_member' | 'finance' | 'zero' | 'fan' | 'second' | 'leader' | 'member' | 'advisor' | 'coordinator' | 'admin' | 'observer' | 'task' | 'expense',
  string
>

const fixture = readFixture<{
  analytics: AnalyticsFixture
  team_builder: { leader: string; project: string; scored: string; scorer: string }
  finance: { actors: Record<'owner' | 'member', string>; cases: { empty: { project: string; budget: string; title: string } } }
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

test('rh025 private project cache isolation across same-context user switch and XSS safe rendering @rh025-security', async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  try {
    const page = await context.newPage()
    const leaderAuth = await login(page, fixture, 'analytics-leader', '/projects')

    // 1. User A creates a private project containing an XSS-like payload and loads BOTH list and detail UI
    const privateTitle = 'RH-025 Gizli Proje <img src=x onerror=window.__rh025Xss=1>'
    const created = await page.request.post(`${api}/projects`, {
      headers: leaderAuth,
      data: {
        title: privateTitle,
        summary: '<script>window.__rh025Xss=2</script>Sentetik güvenlik özeti',
        starts_at: '2026-12-06T07:30:00.000Z',
        independent_team_limit: 4,
      },
    })
    expect(created.status()).toBe(201)
    const projectId = String((await created.json()).project_id)

    await page.getByRole('link', { name: 'Ana Panel', exact: true }).click()
    await page.getByRole('link', { name: 'Projelerim', exact: true }).click()
    await expect(page.getByText(privateTitle).first()).toBeVisible()
    await page.getByText(privateTitle).first().click()
    await expect(page).toHaveURL(new RegExp(`/projects/${projectId}$`))
    await expect(page.getByRole('heading', { name: privateTitle })).toBeVisible()
    const xssFlag = await page.evaluate(() => (window as unknown as { __rh025Xss?: number }).__rh025Xss ?? 0)
    expect(xssFlag).toBe(0)
    await screenshot(page, 'private-project-desktop', 'rh025')

    // 2. Keyboard logout on the SAME BrowserContext and login as User B (outsider)
    await page.getByRole('button', { name: /Hesap menüsü/ }).press('Enter')
    await page.locator('#user-disclosure').getByRole('button', { name: 'Oturumu kapat' }).press('Enter')
    await expect(page).toHaveURL(/\/login$/)

    const outsiderAuth = await login(page, fixture, 'analytics-outsider', '/projects')
    // User B creates their own project so we prove User B's real data loads cleanly (not just an empty page)
    const userBTitle = 'RH-025 Kullanici B Ozel Projesi'
    const userBCreated = await page.request.post(`${api}/projects`, {
      headers: outsiderAuth,
      data: {
        title: userBTitle,
        summary: 'Kullanıcı B kapsam doğrulaması.',
        starts_at: '2026-12-06T07:30:00.000Z',
        independent_team_limit: 4,
      },
    })
    expect(userBCreated.status()).toBe(201)
    await page.getByRole('link', { name: 'Ana Panel', exact: true }).click()
    await page.getByRole('link', { name: 'Projelerim', exact: true }).click()
    await expect(page.getByText(userBTitle).first()).toBeVisible()
    await expect(page.getByText(privateTitle)).toHaveCount(0)

    // Direct detail route to User A's project must not expose User A's title and HTTP must be 404
    await page.evaluate((id) => {
      history.pushState(history.state, '', `/projects/${id}`)
      dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    }, projectId)
    await expect(page.getByText(privateTitle)).toHaveCount(0)
    const directRead = (await page.request.get(`${api}/projects/${projectId}`, { headers: outsiderAuth })).status()
    expect(directRead).toBe(404)

    console.log(`RH025_CACHE_ISOLATION created=201 detail_loaded=true xss_executed=${xssFlag} leaked_project_ui=0 direct_read=${directRead} user_b_own_loaded=true`)
  } finally {
    await context.close()
  }
})

test('rh025 non-empty recommendation consent, DOI concurrency audit and UI library reconciliation @rh025-security', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/library')
  const teamLeaderAuth = await signInApi(page.request, 'team_builder_leader')
  const scorerAuth = await signInApi(page.request, 'team_builder_scorer')

  // 1. Non-empty consenting candidate recommendation + real consent withdrawal effect + re-grant
  expect((await page.request.patch(`${api}/team-builder/preferences`, {
    headers: scorerAuth,
    data: { availability_hours: '8', interest_category: 'Computing', experience_count: 3 },
  })).status()).toBe(200)
  expect((await page.request.post(`${api}/team-builder/consent`, { headers: scorerAuth, data: { version: 1 } })).status()).toBe(200)

  const recRes = await page.request.get(`${api}/projects/${tb.project}/recommendations`, { headers: teamLeaderAuth })
  expect(recRes.status()).toBe(200)
  const recItems: Array<{ user_id: string; total_score: string }> = (await recRes.json()).items
  expect(recItems.length).toBeGreaterThanOrEqual(1)
  expect(recItems.some((item) => item.user_id === tb.scorer)).toBe(true)

  const sqlRec = database<Array<{ user_id: string; total_score: string }>>(`
    SET LOCAL ROLE rh_app;
    SELECT set_config('researchhub.actor_id', :'actor', true) AS actor \\gset
    SELECT COALESCE(json_agg(json_build_object('user_id', user_id::text, 'total_score', total_score::text) ORDER BY total_score DESC, user_id ASC), '[]'::json)
    FROM public.fn_recommend_team_members(:'pid'::bigint, 10);
  `, { actor: tb.leader, pid: tb.project })
  expect(recItems.map((r) => ({ user_id: r.user_id, total_score: r.total_score }))).toEqual(sqlRec)

  // Real consent withdrawal removes scorer from recommendations, then re-grant restores clean state
  expect((await page.request.post(`${api}/team-builder/withdrawal`, { headers: scorerAuth, data: {} })).status()).toBe(200)
  const recAfterWithdraw: Array<{ user_id: string }> = (await (await page.request.get(`${api}/projects/${tb.project}/recommendations`, { headers: teamLeaderAuth })).json()).items
  expect(recAfterWithdraw.some((item) => item.user_id === tb.scorer)).toBe(false)
  expect((await page.request.post(`${api}/team-builder/consent`, { headers: scorerAuth, data: { version: 1 } })).status()).toBe(200)

  // 2. Real DOI concurrency race -> 1x201 + 1x409, exact 1 resource row AND exact 1 research_resource_created audit row
  const raceDoi = '10.9999/rh025-security-doi-race'
  const racePayload = { title: 'RH-025 Eşzamanlı DOI', doi: raceDoi, url: 'https://example.invalid/rh025-race', notes: null }
  const [r1, r2] = await Promise.all([
    page.request.post(`${api}/projects/${a.second}/resources`, { headers: leaderAuth, data: racePayload }),
    page.request.post(`${api}/projects/${a.second}/resources`, { headers: leaderAuth, data: racePayload }),
  ])
  const raceStatuses = [r1.status(), r2.status()].sort((x, y) => x - y)
  expect(raceStatuses).toEqual([201, 409])
  const raceCheck = database<{ rows: number; audits: number }>(`
    SELECT json_build_object(
      'rows', (SELECT count(*) FROM public.research_resources WHERE project_id = :'pid'::bigint AND doi = '10.9999/rh025-security-doi-race'),
      'audits', (SELECT count(*) FROM public.audit_logs a JOIN public.research_resources r ON r.id = a.entity_id
                 WHERE a.entity_type = 'research_resource' AND a.action = 'research_resource_created'
                   AND r.project_id = :'pid'::bigint AND r.doi = '10.9999/rh025-security-doi-race')
    );
  `, { pid: a.second })
  expect(raceCheck).toEqual({ rows: 1, audits: 1 })

  // 3. Real Library UI form lost-response reconciliation -> 1 SQL row + 1 audit + visible in UI after re-read
  await page.evaluate((id) => {
    history.pushState(history.state, '', `/library/${id}`)
    dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
  }, a.second)
  await expect(page.getByRole('button', { name: 'Kaynak ekle' })).toBeVisible()
  const lostTitle = 'RH-025 UI Kayip Yanit Kaynagi'
  const lostDoi = '10.9999/rh025-ui-lost-reconcile'
  let abortedOnce = false
  await page.route(`**/api/v1/projects/${a.second}/resources`, async (route) => {
    if (route.request().method() === 'POST' && !abortedOnce) {
      abortedOnce = true
      const upstream = await route.fetch()
      expect(upstream.status()).toBe(201)
      await route.abort('failed')
    } else {
      await route.continue()
    }
  })
  await page.getByRole('button', { name: 'Kaynak ekle' }).click()
  const dialog = page.getByRole('dialog', { name: 'Kaynak ekle' })
  await dialog.getByLabel('Başlık').fill(lostTitle)
  await dialog.getByLabel('DOI').fill(lostDoi)
  await dialog.getByLabel('Kaynak bağlantısı').fill('https://example.invalid/rh025-ui-lost')
  await dialog.getByRole('button', { name: 'Kaydet' }).click()
  await expect.poll(() => abortedOnce).toBe(true)
  await page.unroute(`**/api/v1/projects/${a.second}/resources`)
  await dialog.getByRole('button', { name: 'Vazgeç' }).click()
  await page.getByRole('searchbox', { name: 'Başlık veya DOI ara' }).fill(lostDoi)
  await page.getByRole('button', { name: 'Ara', exact: true }).click()
  await expect(page.getByRole('heading', { name: lostTitle })).toBeVisible()

  const lostCheck = database<{ rows: number; audits: number }>(`
    SELECT json_build_object(
      'rows', (SELECT count(*) FROM public.research_resources WHERE project_id = :'pid'::bigint AND doi = '10.9999/rh025-ui-lost-reconcile'),
      'audits', (SELECT count(*) FROM public.audit_logs a JOIN public.research_resources r ON r.id = a.entity_id
                 WHERE a.entity_type = 'research_resource' AND a.action = 'research_resource_created'
                   AND r.project_id = :'pid'::bigint AND r.doi = '10.9999/rh025-ui-lost-reconcile')
    );
  `, { pid: a.second })
  expect(lostCheck).toEqual({ rows: 1, audits: 1 })

  // 4. Anonymous & invalid input rejections
  const anonStatus = (await page.request.get(`${api}/auth/me`)).status()
  const badLimitStatus = (await page.request.get(`${api}/opportunities?limit=9999`, { headers: leaderAuth })).status()
  expect(anonStatus).toBe(401)
  expect(badLimitStatus).toBe(422)
  await screenshot(page, 'library-security-desktop', 'rh025')

  console.log(`RH025_SECURITY_E2E rec_count=${recItems.length} rec_sql_match=true withdraw_excluded=true doi_race=${raceStatuses.join(',')} doi_rows=${raceCheck.rows} doi_audit=${raceCheck.audits} lost_ui_reconciled=true lost_rows=${lostCheck.rows} lost_audit=${lostCheck.audits} anon=${anonStatus} bad_limit=${badLimitStatus}`)
})

test('rh025 integrated financial UI approval consistency across SQL, Budget, Dashboard and Analytics @rh025-security', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const fin = fixture.finance
  const emptyCase = fin.cases.empty
  const category = 'RH-025 Bütünleşik Finans Gideri'
  const deltaCents = 1500n
  const exactMoney = (v: string) => BigInt(v.replace('.', ''))

  // Insert one isolated pending expense into the untouched empty USD case (250.00 USD remaining)
  const inserted = database<{ id: string }>(`
    INSERT INTO public.expenses (budget_id, requester_id, category, amount, status, submitted_at)
    VALUES (:'budget'::bigint, :'requester'::bigint, 'RH-025 Bütünleşik Finans Gideri', 15.00, 'pending', now() - interval '1 minute')
    RETURNING json_build_object('id', id::text);
  `, { budget: emptyCase.budget, requester: fin.actors.member }, true)
  const expenseId = inserted.id

  const sqlBudget = () => database<{ allocated_amount: string; approved_amount: string; remaining_amount: string; currency: string }>(`
    SELECT set_config('researchhub.actor_id', :'actor', false) AS actor \\gset
    SELECT json_build_object('allocated_amount', allocated_amount::text, 'approved_amount', approved_amount::text,
      'remaining_amount', remaining_amount::text, 'currency', currency)
    FROM public.v_project_budget_summary WHERE project_id = :'pid'::bigint;
  `, { actor: fin.actors.owner, pid: emptyCase.project })

  const beforeSql = sqlBudget()
  const ownerAuth = await login(page, fixture, 'finance_owner', `/budgets/${emptyCase.project}`)
  const beforeDash: { budgets_by_currency: Array<{ currency: string; remaining_amount: string }> } =
    await (await page.request.get(`${api}/dashboard/summary`, { headers: ownerAuth })).json()
  const beforeUsd = beforeDash.budgets_by_currency.find((r) => r.currency === 'USD')!

  await expect(page.locator('.budget-report').getByText('Kalan bütçe', { exact: true }).locator('..').locator('dd'))
    .toHaveText(formatMoney(beforeSql.remaining_amount, 'USD'))

  // Approve expense through the native Budget UI
  await page.getByLabel('Gider durumu').selectOption('pending')
  await page.getByRole('button', { name: `${category} giderini onaya hazırla`, exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Gider onayını doğrula' })).toBeVisible()
  const [approveRes] = await Promise.all([
    page.waitForResponse((r) => r.request().method() === 'POST' && new URL(r.url()).pathname === `${api}/expenses/${expenseId}/approve`),
    page.getByRole('button', { name: 'Gideri onayla', exact: true }).click(),
  ])
  expect(approveRes.status()).toBe(200)

  // Verify canonical SQL + exact 1 expense_approved audit
  const afterSql = sqlBudget()
  expect(exactMoney(afterSql.approved_amount) - exactMoney(beforeSql.approved_amount)).toBe(deltaCents)
  expect(exactMoney(beforeSql.remaining_amount) - exactMoney(afterSql.remaining_amount)).toBe(deltaCents)
  const auditCount = database<number>(`
    SELECT count(*) FROM public.audit_logs
    WHERE entity_type = 'expense' AND action = 'expense_approved' AND entity_id = :'eid'::bigint;
  `, { eid: expenseId })
  expect(auditCount).toBe(1)

  // Verify Budget API and Budget UI
  const afterBudgetApi = await (await page.request.get(`${api}/projects/${emptyCase.project}/budget`, { headers: ownerAuth })).json()
  expect(afterBudgetApi).toMatchObject(afterSql)
  await expect(page.locator('.budget-report').getByText('Kalan bütçe', { exact: true }).locator('..').locator('dd'))
    .toHaveText(formatMoney(afterSql.remaining_amount, 'USD'))

  // Verify Dashboard API
  const afterDash: { budgets_by_currency: Array<{ currency: string; remaining_amount: string }> } =
    await (await page.request.get(`${api}/dashboard/summary`, { headers: ownerAuth })).json()
  const afterUsd = afterDash.budgets_by_currency.find((r) => r.currency === 'USD')!
  expect(exactMoney(beforeUsd.remaining_amount) - exactMoney(afterUsd.remaining_amount)).toBe(deltaCents)

  // Verify Analytics API and Analytics UI
  const analyticsProjects: { items: Array<{ id: string; approved_amount: string; remaining_amount: string }> } =
    await (await page.request.get(`${api}/analytics/projects?limit=100`, { headers: ownerAuth })).json()
  const projAnalytics = analyticsProjects.items.find((p) => p.id === emptyCase.project)!
  expect(projAnalytics.approved_amount).toBe(afterSql.approved_amount)
  expect(projAnalytics.remaining_amount).toBe(afterSql.remaining_amount)

  await page.evaluate((pid) => {
    history.pushState(history.state, '', `/analytics/${pid}`)
    dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
  }, emptyCase.project)
  await expect(page.getByText(formatMoney(afterSql.remaining_amount, 'USD')).first()).toBeVisible()
  await screenshot(page, 'finance-consistency-desktop', 'rh025')

  console.log(`RH025_FINANCE_UI approve_http=${approveRes.status()} sql_delta=15.00 budget_ui_match=true dashboard_match=true analytics_ui_match=true audit_delta=${auditCount}`)
})
