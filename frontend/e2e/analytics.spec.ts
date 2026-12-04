import { checkLayout } from './rh020-layout'
import { expect, test, type APIRequestContext } from '@playwright/test'
import { database, login, readFixture, requestWrite, screenshot } from './rh020-support'

type Fixture = Record<'large_member' | 'finance' | 'zero' | 'fan' | 'second' | 'leader' | 'member' | 'advisor' | 'coordinator' | 'admin' | 'observer' | 'task' | 'expense', string>
const fixture = readFixture<{ analytics: Fixture }>()
const f = fixture.analytics
const api = '/api/v1'
const summaryPath = api + '/analytics/summary'
const collection = api + '/analytics/projects'
const path = (id: string) => '/analytics/' + id
const resource = (id: string) => api + '/projects/' + id
const display = (value: string) => value.replace('.', ',')
type Headers = Record<string, string>

async function get<T>(request: APIRequestContext, url: string, headers: Headers): Promise<T> {
  const res = await request.get(url, { headers })
  expect(res.status()).toBe(200)
  return res.json()
}

async function headers(request: APIRequestContext, role: string): Promise<Headers> {
  const response = await request.post(api + '/auth/login', { data: fixture.actors['analytics-' + role] })
  expect(response.status()).toBe(200)
  return { Authorization: 'Bearer ' + (await response.json()).access_token }
}

type Summary = {
  project_count: number; projects_by_status: Record<string, number>; eligible_count: number; done_count: number;
  progress_pct: string | null; acceptance_pct: string | null; application_count: number; accepted_count: number;
  success_project_count: number; finance_project_count: number
}
type Project = {
  id: string; title: string; progress_pct: string | null; published_avg_score: string | null; application_count: number | null;
  currency: string | null; pending_amount: string | null; remaining_amount: string | null; approved_amount: string | null
}
type Projects = { items: Project[]; next_offset: number | null; has_more: boolean }

function totals(actor: string) {
  return database<Summary & { unweighted: string }>(`
    SET LOCAL ROLE rh_app;
    SELECT set_config('researchhub.actor_id', :'actor', true) AS actor_context \\gset
    WITH p AS (
      SELECT id,status,g.eligible_count,g.done_count,g.progress_pct,s.application_count,s.accepted_count,
        s.project_id AS success,b.project_id AS finance
      FROM projects
      LEFT JOIN v_project_progress g ON g.project_id=id
      LEFT JOIN v_project_success_stats s ON s.project_id=id
      LEFT JOIN v_project_budget_summary b ON b.project_id=id
    )
    SELECT json_build_object('project_count',count(*),'eligible_count',sum(eligible_count),'done_count',sum(done_count),
      'progress_pct',round(sum(done_count)*100.00/nullif(sum(eligible_count),0),2)::text,
      'unweighted',round(avg(progress_pct),2)::text,'application_count',sum(application_count),'accepted_count',sum(accepted_count),
      'acceptance_pct',round(sum(accepted_count)*100.00/nullif(sum(application_count),0),2)::text,
      'success_project_count',count(success),'finance_project_count',count(finance),
      'projects_by_status',(SELECT json_object_agg(status,n) FROM (SELECT status,count(*) n FROM p GROUP BY status) counts))
    FROM p;
  `, { actor })
}

test('canonical weighted overview, exact money and direct workload @canonical', async ({ page }) => {
  const auth = await login(page, fixture, 'analytics-leader', '/analytics')
  const summary = await get<Summary>(page.request, summaryPath, auth)
  const { unweighted, ...sql } = totals(f.leader)
  expect(summary).toMatchObject(sql)
  expect(summary.progress_pct).not.toBe(unweighted)
  const percent = '%' + display(summary.progress_pct!)
  const weighted = `${percent} · ${summary.done_count} / ${summary.eligible_count} görev`
  await expect(page.getByText(weighted)).toBeVisible()
  await expect(page.getByText(`%${display(summary.acceptance_pct!)} · ${summary.accepted_count} / ${summary.application_count} başvuru`)).toBeVisible()
  await expect(page.getByText(/2\.000\.000\.000\.079,98/).first()).toBeVisible()
  await expect(page.getByRole('heading', { name: /^USD ·/ })).toBeVisible()
  const all = await get<Projects>(page.request, collection + '?limit=100', auth)
  const fan = all.items.find((item) => item.id === f.fan)!
  expect(fan).toMatchObject({ progress_pct: '25.00', published_avg_score: '85.00', currency: 'TRY',
    pending_amount: '2000000000079.98', remaining_amount: '42.25', approved_amount: '57.75' })
  expect(all.items.find((item) => item.id === f.second)).toMatchObject({
    currency: 'USD', remaining_amount: '0.00', progress_pct: '0.00', published_avg_score: null,
  })
  const first = await get<Projects>(page.request, collection + '?limit=12', auth)
  expect(first.has_more).toBe(true)
  const next = page.waitForResponse((res) => res.url().includes('/analytics/projects?') &&
    new URL(res.url()).searchParams.get('offset') === String(first.next_offset))
  await page.getByRole('button', { name: 'Sonraki' }).press('Enter')
  expect((await next).status()).toBe(200)
  await page.getByLabel('Proje durumu').selectOption('active')
  await page.getByRole('searchbox', { name: 'Proje başlığı' }).fill('Analitik Döviz')
  await page.getByRole('button', { name: 'Ara', exact: true }).press('Enter')
  await expect(page.getByRole('link', { name: 'Kurgu Analitik Döviz' })).toHaveAttribute('href', path(f.second))
  await expect(page.getByText('Gösterilen proje sayısı 1')).toBeVisible()
  await expect(page.getByText(weighted)).toBeVisible()
  await expect(page.getByRole('meter', { name: 'Kurgu Analitik Döviz ilerlemesi' })).toHaveAttribute('aria-valuetext', '%0,00')
  await page.getByRole('link', { name: 'Kurgu Analitik Döviz' }).press('Enter')
  await expect(page.getByText('Tahsis sıfır')).toBeVisible()
  const team = page.getByRole('table', { name: 'Aktif proje üyelerinin görevleri' })
  await expect(team).toBeVisible()
  const members = await get<{ items: { user_id: string; display_name: string | null }[] }>(
    page.request, resource(f.second) + '/members', auth)
  const large = members.items.find((member) => member.user_id === '9007199254741511')!
  expect(large.user_id).toBe(f.large_member)
  const workload = await get<{ items: { user_id: string; open_count: number; done_count: number }[] }>(
    page.request, resource(f.second) + '/workload', auth)
  expect(workload.items.find((member) => member.user_id === f.large_member))
    .toMatchObject({ open_count: 0, done_count: 0 })
  await expect(team.getByRole('rowheader', { name: large.display_name || 'Üye #' + large.user_id })).toBeVisible()
  console.log(`RH021_CANONICAL projects=${summary.project_count} done=${summary.done_count} eligible=${summary.eligible_count} weighted=${summary.progress_pct} unweighted=${unweighted} accepted=${summary.accepted_count} applications=${summary.application_count} fan_progress=25.00 score=85.00 pending=2000000000079.98 remaining=42.25`)
})

test('restricted roles and existing-token scope loss @canonical', async ({ page }) => {
  let collectionReads = 0
  page.on('request', (req) => { if (new URL(req.url()).pathname === collection) collectionReads++ })
  const member = await login(page, fixture, 'analytics-member', path(f.second))
  await expect(page.getByRole('heading', { name: 'Kurgu Analitik Döviz' })).toBeVisible()
  await expect(page.getByText('Görev ilerlemesi %0,00 · 0 / 1 görev')).toBeVisible()
  await expect(page.getByText('Finans · Yetkili rapor bulunamadı')).toBeVisible()
  expect(collectionReads).toBe(0)
  const own = await get<Projects>(page.request, collection + '?limit=100', member)
  expect(own.items.find((item) => item.id === f.fan)).toMatchObject({ progress_pct: '25.00',
    application_count: null, currency: null, published_avg_score: null })
  const coordinator = await headers(page.request, 'coordinator')
  const coordinated = await get<Projects>(page.request, collection + '?limit=100', coordinator)
  expect(coordinated.items.find((item) => item.id === f.fan)).toMatchObject({
    published_avg_score: '85.00', remaining_amount: '42.25',
  })
  const advisor = await headers(page.request, 'advisor')
  expect((await get<{items: {advisor_id: string}[]}>(page.request, api + '/mentor/workload', advisor)).items)
    .toEqual([{ advisor_id: f.advisor, active_project_count: 1, upcoming_session_count: 0 }])
  for (const role of ['admin', 'outsider']) {
    const auth = await headers(page.request, role)
    const empty = await get<Summary>(page.request, summaryPath, auth)
    expect(empty).toMatchObject({ project_count: 0, progress_pct: null, acceptance_pct: null })
    expect((await get<Projects>(page.request, collection, auth)).items).toEqual([])
    const denied = await page.request.get(resource(f.second), { headers: auth })
    const missing = await page.request.get(resource('9223372036854775807'), { headers: auth })
    expect(denied.status()).toBe(404)
    expect(missing.status()).toBe(404)
    expect(await denied.json()).toEqual(await missing.json())
  }
  database(`UPDATE public.project_members SET ended_at=clock_timestamp() WHERE project_id=:'id' AND user_id=:'actor';`,
    { id: f.second, actor: f.member }, true)
  expect((await page.request.get(resource(f.second), { headers: member })).status()).toBe(404)
  await page.getByRole('button', { name: 'Proje kapsamını yenile' }).click()
  await expect(page.getByText('Proje raporu görüntülenemiyor.')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Kurgu Analitik Döviz' })).toHaveCount(0)
  await page.getByRole('button', { name: /Hesap menüsü/ }).click()
  await page.getByRole('button', { name: 'Oturumu kapat' }).click()
  await login(page, fixture, 'analytics-outsider', '/analytics')
  await expect(page.getByText('Gösterilen proje sayısı 0')).toBeVisible()
  await expect(page.getByText('Kurgu Analitik Döviz')).toHaveCount(0)
  console.log('RH021_SCOPE member_progress=true hidden_finance=true coordinator=true advisor=true admin=404 outsider=404 revoked=404 direct_collection_reads=0')
})

test('zero acceptance and published zero differ from missing rates @canonical', async ({ page }) => {
  const auth = await login(page, fixture, 'analytics-zero', '/analytics')
  const aggregate = await get<Summary>(page.request, summaryPath, auth)
  expect(aggregate).toMatchObject({
    project_count: 1, eligible_count: 0, done_count: 0, progress_pct: null,
    application_count: 1, accepted_count: 0, acceptance_pct: '0.00',
  })
  const actual = database<{ score: string; progress: string }>(`
    SELECT json_build_object('score',s.published_avg_score::text,'progress',p.progress_pct::text)
    FROM v_project_success_stats s JOIN v_project_progress p USING (project_id) WHERE project_id=:'id';
  `, { id: f.zero })
  expect(actual).toEqual({ score: '0.00', progress: '0.00' })
  await expect(page.getByText('Veri yok · 0 / 0 görev')).toBeVisible()
  await expect(page.getByText('%0,00 · 0 / 1 başvuru')).toBeVisible()
  await expect(page.getByText('Yayımlanmış değerlendirme puanı 0.00')).toBeVisible()
  console.log('RH021_ZERO eligible=0 weighted=null applications=1 accepted=0 acceptance=0.00 published=0.00 project_progress=0.00')
})

function report(id: string) {
  return database<{ progress: string; approved: string | null; pending: string | null; remaining: string | null; utilization: string | null }>(`
    SELECT json_build_object('progress',p.progress_pct::text,'approved',b.approved_amount::text,
      'pending',b.pending_amount::text,'remaining',b.remaining_amount::text,'utilization',b.utilization_pct::text)
    FROM v_project_progress p LEFT JOIN v_project_budget_summary b USING (project_id) WHERE project_id=:'id';
  `, { id })
}

function auditDelta(action: 'task_status_changed' | 'expense_approved', id: string) {
  return database<number>(`SELECT to_json(count(*)) FROM audit_logs WHERE action='${action}' AND entity_id=:'id';`, { id })
}

test('native task completion updates analytics without reload @changes', async ({ page }) => {
  const auth = await login(page, fixture, 'analytics-leader', path(f.fan))
  const before = report(f.fan)
  expect(before.progress).toBe('25.00')
  await expect(page.getByText('Görev ilerlemesi %25,00 · 1 / 4 görev')).toBeVisible()
  const title = database<string>(`SELECT to_json(title) FROM tasks WHERE id=:'id';`, { id: f.task })
  const count = auditDelta('task_status_changed', f.task)
  const workload = async () => (await get<{ items: { done_count: number }[] }>(page.request, resource(f.fan) + '/workload', auth))
    .items.reduce((sum, row) => sum + row.done_count, 0)
  const doneBefore = await workload()
  await page.getByRole('link', { name: 'Proje çalışma alanı' }).click()
  await page.getByRole('button', { name: 'Kanban', exact: true }).click()
  await page.getByRole('button', { name: title, exact: true }).click()
  await page.getByLabel('Yeni görev durumu').selectOption('done')
  await page.getByRole('button', { name: 'Değişikliğe hazırlan' }).click()
  await expect(page.getByRole('heading', { name: 'Görev durumunu onayla' })).toBeFocused()
  await page.keyboard.press('Tab')
  const result = await requestWrite(page, api + '/tasks/' + f.task + '/status',
    () => page.keyboard.press('Enter'), 200)
  expect(result.request().postDataJSON()).toEqual({ expected_status: 'review', new_status: 'done' })
  expect(auditDelta('task_status_changed', f.task)).toBe(count + 1)
  expect(report(f.fan).progress).toBe('50.00')
  expect(await workload()).toBe(doneBefore + 1)
  await page.goBack()
  await expect(page.getByText('Görev ilerlemesi %50,00 · 2 / 4 görev')).toBeVisible()
  const team = page.getByRole('table', { name: 'Aktif proje üyelerinin görevleri' })
  await expect.poll(async () => (await team.locator('tbody tr td:last-child').allTextContents())
    .reduce((sum, value) => sum + Number(value), 0)).toBe(doneBefore + 1)
  await page.getByRole('link', { name: 'Analitik özetine dön' }).click()
  const aggregate = await get<Summary>(page.request, summaryPath, auth)
  expect(aggregate).toMatchObject({ done_count: 4, eligible_count: 13, progress_pct: '30.77' })
  await expect(page.getByText('%30,77 · 4 / 13 görev')).toBeVisible()
  console.log('RH021_TASK status=200 before=25.00 after=50.00 audit_delta=1 workload_delta=1 weighted=30.77 done=4 eligible=13 spa=true')
})

test('native expense approval updates exact analytics balances @changes', async ({ page }) => {
  const auth = await login(page, fixture, 'analytics-coordinator', path(f.finance))
  const before = report(f.finance)
  const usd = report(f.second)
  expect(before).toMatchObject({ approved: '57.75', pending: '20.00', remaining: '42.25', utilization: '57.75' })
  await expect(page.getByText(/42,25/)).toBeVisible()
  const count = auditDelta('expense_approved', f.expense)
  await page.getByRole('link', { name: 'Proje bütçesi' }).click()
  await page.getByRole('button', { name: 'fixture giderini onaya hazırla', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Gider onayını doğrula' })).toBeFocused()
  await page.keyboard.press('Tab')
  await requestWrite(page, api + '/expenses/' + f.expense + '/approve', () => page.keyboard.press('Enter'), 200)
  await expect(page.getByText(/Güncel gider durumu Onaylandı/)).toBeVisible()
  expect(auditDelta('expense_approved', f.expense)).toBe(count + 1)
  expect(report(f.finance)).toMatchObject({ approved: '77.75', pending: '0.00', remaining: '22.25', utilization: '77.75' })
  expect(report(f.second)).toEqual(usd)
  const result = await get<Project>(page.request, resource(f.finance) + '/budget', auth)
  expect(result).toMatchObject({ approved_amount: '77.75', pending_amount: '0.00', remaining_amount: '22.25', utilization_pct: '77.75' })
  await page.goBack()
  await expect(page.getByText(/22,25/)).toBeVisible()
  await expect(page.getByText('Bütçe kullanımı %77,75')).toBeVisible()
  console.log('RH021_EXPENSE status=200 approved=57.75,77.75 pending=20.00,0.00 remaining=42.25,22.25 utilization=57.75,77.75 audit_delta=1 usd_unchanged=true spa=true')
})

test('responsive analytics, accessibility and transient reread recovery @changes', async ({ page }) => {
  test.setTimeout(65_000)
  await login(page, fixture, 'analytics-advisor', '/analytics')
  await expect(page.getByRole('table', { name: 'Bu sayfadaki danışmanlar' })).toBeVisible()
  const percent = '%0,00 · 0 / 1 görev'
  await expect(page.getByText(percent, { exact: true })).toBeVisible()
  await page.route('**/api/v1/analytics/summary', (route) => route.fulfill({ status: 503, json: { code: 'database_unavailable' } }), { times: 1 })
  // Exhaust the single configured retry with a second injected response.
  await page.route('**/api/v1/analytics/summary', (route) => route.fulfill({ status: 503, json: { code: 'database_unavailable' } }), { times: 1 })
  await page.getByRole('button', { name: 'Özeti yenile' }).press('Enter')
  await expect(page.getByText(/Son doğrulanan değerler/)).toBeVisible()
  await expect(page.getByText(percent, { exact: true })).toBeVisible()
  const reread = page.waitForResponse((res) => new URL(res.url()).pathname === summaryPath)
  await page.getByRole('button', { name: 'Özeti yenile' }).press('Enter')
  expect((await reread).status()).toBe(200)
  await expect(page.getByText(/Son doğrulanan değerler/)).toHaveCount(0)
  for (const [view, selector] of [
    ['overview', '.analytics-overview'], ['collection', '.analytics-collection'], ['mentors', '.analytics-mentors'],
  ]) {
    await checkLayout(page, view, selector, 'analytics-' + view + '-mobile', 'RH021')
    await screenshot(page, 'analytics-' + view + '-desktop', 'rh021')
  }
  const link = page.getByRole('link', { name: 'Kurgu Analitik Döviz' })
  await link.press('Enter')
  await expect(page.getByRole('heading', { name: 'Kurgu Analitik Döviz' })).toBeVisible()
  await expect(page.getByRole('table', { name: 'Aktif proje üyelerinin görevleri' })).toBeVisible()
  for (const [view, selector] of [['detail', '.analytics-detail'], ['team', '.analytics-team']]) {
    await checkLayout(page, view, selector, 'analytics-' + view + '-mobile', 'RH021')
    await screenshot(page, 'analytics-' + view + '-desktop', 'rh021')
  }
  console.log('RH021_RECOVERY injected=503 stale=true reread=200 keyboard=refresh,project responsive=30 axe=10')
})
