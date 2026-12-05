import { expect, test, type APIRequestContext } from '@playwright/test'
import { database, login, readFixture, screenshot } from './rh020-support'

type AnalyticsFixture = Record<
  'large_member' | 'finance' | 'zero' | 'fan' | 'second' | 'leader' | 'member' | 'advisor' | 'coordinator' | 'admin' | 'observer' | 'task' | 'expense',
  string
>

const fixture = readFixture<{
  analytics: AnalyticsFixture
  team_builder: { leader: string; project: string; scored: string; scorer: string }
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

    // 1. User A creates a private project containing an XSS-like payload and loads it in real UI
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
    const xssFlag = await page.evaluate(() => (window as unknown as { __rh025Xss?: number }).__rh025Xss ?? 0)
    expect(xssFlag).toBe(0)
    await screenshot(page, 'private-project-desktop', 'rh025')

    // 2. Keyboard logout on the SAME BrowserContext and login as User B (outsider)
    await page.getByRole('button', { name: /Hesap menüsü/ }).press('Enter')
    await page.locator('#user-disclosure').getByRole('button', { name: 'Oturumu kapat' }).press('Enter')
    await expect(page).toHaveURL(/\/login$/)

    const outsiderAuth = await login(page, fixture, 'analytics-outsider', '/projects')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByText(privateTitle)).toHaveCount(0)
    const directRead = (await page.request.get(`${api}/projects/${projectId}`, { headers: outsiderAuth })).status()
    expect(directRead).toBe(404)

    console.log(`RH025_CACHE_ISOLATION created=201 xss_executed=${xssFlag} leaked_project_ui=0 direct_read=${directRead} switched_loaded=true`)
  } finally {
    await context.close()
  }
})

test('rh025 non-empty recommendation consent, DOI concurrency audit and UI library reconciliation @rh025-security', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const leaderAuth = await login(page, fixture, 'analytics-leader', '/library')
  const teamLeaderAuth = await signInApi(page.request, 'team_builder_leader')
  const scorerAuth = await signInApi(page.request, 'team_builder_scorer')

  // 1. Ensure deterministic non-empty consenting candidate for both focused & full modes
  const prefRes = await page.request.patch(`${api}/team-builder/preferences`, {
    headers: scorerAuth,
    data: { availability_hours: '8', interest_category: 'Computing', experience_count: 3 },
  })
  expect(prefRes.status()).toBe(200)
  const grantRes = await page.request.post(`${api}/team-builder/consent`, {
    headers: scorerAuth,
    data: { version: 1 },
  })
  expect(grantRes.status()).toBe(200)

  const recRes = await page.request.get(`${api}/projects/${tb.project}/recommendations`, { headers: teamLeaderAuth })
  expect(recRes.status()).toBe(200)
  const recItems: Array<{ user_id: string; total_score: string }> = (await recRes.json()).items
  expect(recItems.length).toBeGreaterThanOrEqual(1)

  const sqlRec = database<Array<{ user_id: string; total_score: string }>>(`
    SET LOCAL ROLE rh_app;
    SELECT set_config('researchhub.actor_id', :'actor', true) AS actor \\gset
    SELECT COALESCE(json_agg(json_build_object('user_id', user_id::text, 'total_score', total_score::text) ORDER BY total_score DESC, user_id ASC), '[]'::json)
    FROM public.fn_recommend_team_members(:'pid'::bigint, 10);
  `, { actor: tb.leader, pid: tb.project })
  expect(recItems.map((r) => ({ user_id: r.user_id, total_score: r.total_score }))).toEqual(sqlRec)

  // 2. DOI concurrency race -> 1x201 + 1x409 and exact 1 row in PostgreSQL
  const raceDoi = '10.9999/rh025-security-doi-race'
  const racePayload = { title: 'RH-025 Eşzamanlı DOI', doi: raceDoi, url: 'https://example.invalid/rh025-race', notes: null }
  const [r1, r2] = await Promise.all([
    page.request.post(`${api}/projects/${a.second}/resources`, { headers: leaderAuth, data: racePayload }),
    page.request.post(`${api}/projects/${a.second}/resources`, { headers: leaderAuth, data: racePayload }),
  ])
  const raceStatuses = [r1.status(), r2.status()].sort((x, y) => x - y)
  expect(raceStatuses).toEqual([201, 409])
  const raceRows = database<number>(`SELECT count(*) FROM public.research_resources WHERE project_id = :'pid'::bigint AND doi = '10.9999/rh025-security-doi-race';`, { pid: a.second })
  expect(raceRows).toBe(1)

  // 3. Anonymous & invalid input rejections from browser context
  const anonStatus = (await page.request.get(`${api}/auth/me`)).status()
  const badLimitStatus = (await page.request.get(`${api}/opportunities?limit=9999`, { headers: leaderAuth })).status()
  expect(anonStatus).toBe(401)
  expect(badLimitStatus).toBe(422)
  await screenshot(page, 'library-security-desktop', 'rh025')

  console.log(`RH025_SECURITY_E2E rec_count=${recItems.length} rec_sql_match=true doi_race=${raceStatuses.join(',')} doi_rows=${raceRows} anon=${anonStatus} bad_limit=${badLimitStatus}`)
})
