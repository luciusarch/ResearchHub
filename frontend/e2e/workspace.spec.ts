import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page, type Response } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import type { ApiSchemas } from '../src/api/generated'

type Actor = { email: string; password: string }
type Credentials = { Authorization: string }
test.use({ timezoneId: 'Europe/Istanbul' })

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Error('Missing isolated test setting')
  return value
}
const fixture: { actors: Record<string, Actor>; workspace: Record<
  'leader' | 'member' | 'candidate' | 'spare' | 'advisor' | 'active' | 'cursor' | 'planning' | 'target' | 'other_task' | 'done', string>
  & { cursor_tasks: string[] }; opportunity_workflow: Record<'ready' | 'closed', { opportunity: string; opportunity_title: string }> } =
  JSON.parse(readFileSync(required('RH014_FIXTURE_FILE'), 'utf8'))
const w = fixture.workspace
const photos = join(required('RH014_EVIDENCE_DIR'), 'screenshots')
mkdirSync(photos, { recursive: true })
const photo = (page: Page, name: string, fullPage = false) =>
  page.screenshot({ path: join(photos, `rh017-${name}.png`), animations: 'disabled', fullPage })
const opportunities = fixture.opportunity_workflow

function observe<T>(sql: string, input: Record<string, string>): T {
  const project = required('RH014_PROJECT')
  const database = required('RH014_DATABASE')
  if (!/^rh014-[0-9a-f]{12}$/.test(project) || database !== `researchhub_seed_rh013_${project.slice(6)}`
    || Object.values(input).some((id) => !/^[1-9][0-9]{0,18}$/.test(id))) throw new Error('Unexpected isolated PostgreSQL target')
  const result = spawnSync('docker', ['exec', '-i', `${project}-db-1`, 'psql', '-X', '-tA', '-v', 'ON_ERROR_STOP=1',
    '-U', 'researchhub', '-d', database, ...Object.entries(input).flatMap(([name, value]) => ['-v', `${name}=${value}`])],
  { encoding: 'utf8', timeout: 10_000, input: sql + '\n' })
  if (result.status !== 0) throw new Error('Disposable database observation failed')
  return JSON.parse(result.stdout.trim())
}

async function login(page: Page, actor: Actor, path: string): Promise<Credentials> {
  await page.goto(path)
  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('E-posta adresi').fill(actor.email)
  await page.getByLabel('Parola', { exact: true }).fill(actor.password)
  const [reply] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith('/api/v1/auth/login')),
    page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  expect(reply.status()).toBe(200)
  await expect(page).toHaveURL((url) => url.pathname === path)
  return { Authorization: `Bearer ${(await reply.json()).access_token}` }
}

function responseFor(page: Page, method: string, path: string) {
  return page.waitForResponse((r) => r.request().method() === method && new URL(r.url()).pathname === path)
}

async function widths(page: Page, view: string, mobile?: string) {
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    if (width === 390 && mobile) await photo(page, mobile)
    console.log(`RH017_RESPONSIVE view=${view} width=${width} scroll=${width}`)
  }
}

async function axe(page: Page, view: string) {
  const result = await new AxeBuilder({ page }).include('.workspace').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  const issues = result.violations.map(({ id, nodes }) => `${id}:${nodes.flatMap(({ target }) => target).join(',')}`)
  console.log(`RH017_A11Y view=${view} violations=${issues.length} passes=${result.passes.length} incomplete=${result.incomplete.map(({ id }) => id).join(',') || '-'}`)
  expect(issues).toEqual([])
}

const initial = '2026-12-06T10:30'
const target = '2027-03-08T17:45'
const label = 'Proje adı'
const independent = 'Kurgu Bağımsız İzleme Projesi'
const linked = 'Kurgu Fırsata Bağlı Kıyı Ekosistemi Gözlemleri ve Uzun Dönem Araştırma Yöntemlerinin Doğrulanması'
const summaryText = 'Kurgu doğrulama özeti. ' + 'Kıyı istasyonlarının ölçümleri, veri taşıma koşulları ve saha defterindeki notlar araştırma protokolüne göre karşılaştırılır. '.repeat(3).trim()
const active = 'Kurgu Saha Veri Çalışması'
const targetTitle = 'Kurgu Saha Ölçümlerini Doğrula'
const projects = '/api/v1/projects'
const mutationPath = (id: string) => `/api/v1/tasks/${id}/status`
const statusOf = async (r: Response) => (await r.json()).applied_status

function createdCounts() {
  return observe<[number, number, number]>(`
    SELECT json_build_array(
      (SELECT count(*) FROM public.projects WHERE created_by=:'actor'),
      (SELECT count(*) FROM public.project_members m JOIN public.projects p ON p.id=m.project_id
        WHERE p.created_by=:'actor' AND m.user_id=:'actor' AND m.member_role='leader' AND m.ended_at IS NULL),
      (SELECT count(*) FROM public.audit_logs WHERE actor_id=:'actor' AND action='project_created')
    );
  `, { actor: w.leader })
}

function created(id: string) {
  return observe<{ title: string; summary: string; starts: number; ends: number | null; capacity: number | null; opportunity: string | null;
    status: string; leader: boolean; audit: number }>(`
    SELECT json_build_object('title',p.title,'summary',p.summary,'starts',extract(epoch from p.starts_at),
      'ends',extract(epoch from p.target_end_at),'capacity',p.independent_team_limit,'opportunity',p.opportunity_id::text,'status',p.status,
      'leader',EXISTS(SELECT 1 FROM public.project_members WHERE project_id=p.id AND user_id=:'actor' AND member_role='leader' AND ended_at IS NULL),
      'audit',(SELECT count(*) FROM public.audit_logs WHERE entity_type='project' AND action='project_created' AND entity_id=p.id AND actor_id=:'actor'))
    FROM public.projects p WHERE p.id=:'project' AND p.created_by=:'actor';
  `, { project: id, actor: w.leader })
}

async function fillCreation(page: Page, title: string) {
  await page.getByRole('button', { name: 'Yeni proje' }).click()
  await page.getByLabel(label).fill(title)
  await page.getByLabel('Proje özeti').fill(summaryText)
  await page.getByLabel('Başlangıç tarihi ve saati').fill(initial)
}

async function submitCreation(page: Page) {
  await page.getByRole('button', { name: 'Oluşturmaya hazırlan' }).click()
  await expect(page.getByRole('heading', { name: 'Proje oluşturmayı onayla' })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Projeyi oluştur' })).toBeFocused()
  const [post] = await Promise.all([responseFor(page, 'POST', projects), page.keyboard.press('Enter')])
  expect(post.status()).toBe(201)
  const id = (await post.json()).project_id as string
  expect(post.headers().location).toBe(`/api/v1/projects/${id}`)
  await expect(page).toHaveURL((url) => url.pathname === `/projects/${id}`)
  await expect(page.getByText(/Proje oluşturuldu/)).toBeVisible()
  return { id, body: post.request().postDataJSON() }
}

test('discovers projects, creates independent and linked planning projects and rejects closed or invalid input', async ({ page, browser }) => {
  test.setTimeout(65_000)
  const auth = await login(page, fixture.actors.workspace_leader, '/projects')
  await expect(page.getByRole('link', { name: active })).toBeVisible()
  await photo(page, 'projects')
  await widths(page, 'list', 'projects-mobile')
  await page.getByLabel('Proje başlığı').fill('Saha Veri')
  await page.getByLabel('Proje durumu').selectOption('active')
  const [list] = await Promise.all([
    page.waitForResponse((r) => r.url().includes('q=Saha+Veri') && r.url().includes('status=active')),
    page.getByRole('button', { name: 'Ara', exact: true }).click(),
  ])
  expect(list.status()).toBe(200)
  expect((await list.json()).items.map((row: ApiSchemas['Project']) => row.id)).toEqual([w.active])
  const before = createdCounts()
  await fillCreation(page, independent)
  await page.getByLabel('Bağımsız ekip kapasitesi').fill('4')
  await page.getByLabel('Hedef bitiş tarihi ve saati (isteğe bağlı)').fill(target)
  await photo(page, 'create', true)
  await widths(page, 'creation')
  await axe(page, 'creation')
  const added = await submitCreation(page)
  expect(added.body).toEqual({ title: independent, summary: summaryText, starts_at: expect.stringMatching(/:\d{2}\.\d{3}Z$/),
    target_end_at: expect.stringMatching(/:\d{2}\.\d{3}Z$/), independent_team_limit: 4 })
  expect(added.body.starts_at).toBe(await page.evaluate((value) => new Date(value).toISOString(), initial))
  expect(added.body.target_end_at).toBe(await page.evaluate((value) => new Date(value).toISOString(), target))
  expect(added.body.starts_at).toBe('2026-12-06T07:30:00.000Z')
  expect(added.body.target_end_at).toBe('2027-03-08T14:45:00.000Z')
  const result = created(added.id)
  expect(result).toEqual({ title: independent, summary: added.body.summary, starts: Date.parse(added.body.starts_at) / 1000,
    ends: Date.parse(added.body.target_end_at) / 1000, capacity: 4, opportunity: null, status: 'planning', leader: true, audit: 1 })
  expect(createdCounts()).toEqual(before.map((count) => count + 1))
  await expect(page.getByRole('heading', { name: independent })).toBeVisible()
  await photo(page, 'created')
  await page.getByRole('link', { name: 'Projelerim' }).click()

  await fillCreation(page, linked)
  await page.getByLabel('Proje türü').selectOption('linked')
  await page.getByLabel('Fırsat başlığı veya düzenleyen').fill(opportunities.ready.opportunity_title)
  await page.getByRole('button', { name: 'Fırsatları ara' }).click()
  const chooser = page.getByLabel('Bağlanacak fırsat', { exact: true })
  await chooser.selectOption(opportunities.ready.opportunity)
  await photo(page, 'linked', true)
  const associated = await submitCreation(page)
  expect(associated.body.opportunity_id).toBe(opportunities.ready.opportunity)
  expect(associated.body).not.toHaveProperty('independent_team_limit')
  expect(associated.body).not.toHaveProperty('target_end_at')
  expect(created(associated.id)).toEqual({
    title: linked, summary: associated.body.summary, starts: Date.parse(associated.body.starts_at) / 1000,
    ends: null, capacity: null, opportunity: opportunities.ready.opportunity, status: 'planning', leader: true, audit: 1,
  })
  await widths(page, 'workspace')
  const status = observe<string>(`SELECT to_json(status) FROM public.opportunities WHERE id=:'opportunity';`,
    { opportunity: opportunities.closed.opportunity })
  expect(status).toBe('closed')
  for (const [fields, code, error] of [
    [{ opportunity_id: opportunities.closed.opportunity }, 403, 'forbidden'],
    [{ independent_team_limit: 0 }, 422, 'invalid_request'],
  ] as const) {
    const response = await page.request.post(projects, { headers: auth, data: { title: 'Kurgu ret', summary: 'Ret doğrulaması', starts_at: added.body.starts_at, ...fields } })
    expect(response.status()).toBe(code)
    expect((await response.json()).code).toBe(error)
  }
  expect(createdCounts()).toEqual(before.map((count) => count + 2))
  await page.getByRole('link', { name: 'Fırsat Merkezi' }).click()
  await page.getByLabel('Başlık veya düzenleyen').fill(opportunities.ready.opportunity_title)
  await page.getByRole('button', { name: 'Ara', exact: true }).click()
  await page.getByRole('link', { name: opportunities.ready.opportunity_title }).click()
  await expect(page.getByLabel('Fırsata bağlı proje').getByRole('option', { name: linked })).toBeAttached()
  await page.goBack()
  await expect(page.getByRole('heading', { name: 'Fırsat Merkezi' })).toBeVisible()
  await page.goForward()
  await expect(page.getByRole('heading', { name: opportunities.ready.opportunity_title })).toBeVisible()
  const fresh = await browser.newPage()
  try {
    await login(fresh, fixture.actors.workspace_leader, `/projects/${added.id}`)
    await expect(fresh.getByRole('heading', { name: independent })).toBeVisible()
  } finally { await fresh.close() }
  console.log(`RH017_CREATE independent_http=201 linked_http=201 planning=2 leaders=2 audits=2 projects=${added.id},${associated.id} linked_opportunity=${opportunities.ready.opportunity} keyboard=true`)
  console.log('RH017_TIMESTAMPS browser=Europe/Istanbul starts=2026-12-06T07:30:00.000Z target=2027-03-08T14:45:00.000Z database_equal=true')
  console.log('RH017_CREATE_REJECT closed=403:forbidden capacity=422:invalid_request extra_projects=0 extra_leaders=0 extra_audits=0')
  console.log('RH017_SEARCH q=title status=active http=200 matched=1 reauth=true history=true linked_application_candidate=true')
})

function memberships() {
  return observe<{ active: number; candidate: number; audit: number; role: string|null }>(`
    SELECT json_build_object(
      'active',(SELECT count(*) FROM public.project_members WHERE project_id=:'project' AND ended_at IS NULL),
      'candidate',(SELECT count(*) FROM public.project_members WHERE project_id=:'project' AND user_id=:'candidate' AND ended_at IS NULL),
      'role',(SELECT member_role FROM public.project_members WHERE project_id=:'project' AND user_id=:'candidate' AND ended_at IS NULL),
      'audit',(SELECT count(*) FROM public.audit_logs WHERE entity_type='project' AND entity_id=:'project' AND action='member_added')
    );
  `, { project: w.active, candidate: w.candidate })
}

test('adds one known member and proves native membership rejections', async ({ page, browser }) => {
  test.setTimeout(45_000)
  const headers = await login(page, fixture.actors.workspace_leader, `/projects/${w.active}`)
  await expect(page.getByRole('heading', { name: active })).toBeVisible()
  await page.getByRole('button', { name: 'Ekip', exact: true }).click()
  await widths(page, 'team')
  expect(memberships()).toEqual({ active: 2, candidate: 0, audit: 0, role: null })
  await page.getByLabel('Öğrenci kullanıcı kimliği').fill(w.candidate)
  await page.getByRole('button', { name: 'Üyeliğe hazırlan' }).click()
  await expect(page.getByRole('heading', { name: 'Üye eklemeyi onayla' })).toBeFocused()
  await photo(page, 'member-confirm', true)
  const path = `${projects}/${w.active}/members`
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Üyeyi ekle' })).toBeFocused()
  const [post] = await Promise.all([responseFor(page, 'POST', path), page.keyboard.press('Enter')])
  expect(post.status()).toBe(200)
  expect(post.request().postDataJSON()).toEqual({ candidate_id: w.candidate })
  expect(await post.json()).toEqual({ member_user_id: w.candidate })
  await expect(page.getByText(/Üyelik işlemi kaydedildi/)).toBeVisible()
  const read = await page.request.get(path, { headers })
  expect(read.status()).toBe(200)
  expect((await read.json()).items).toEqual(expect.arrayContaining([expect.objectContaining({ user_id: w.candidate, member_role: 'member' })]))
  expect(memberships()).toEqual({ active: 3, candidate: 1, audit: 1, role: 'member' })
  await photo(page, 'member-added', true)
  for (const [key, target, status, code] of [
    [w.candidate, w.active, 409, 'conflict'],
    [w.spare, w.active, 409, 'conflict'],
    ['9223372036854775807', w.active, 404, 'not_found'],
    [w.spare, w.planning, 409, 'conflict'],
  ] as const) {
    const response = await page.request.post(`${projects}/${target}/members`, { headers, data: { candidate_id: key } })
    expect(response.status()).toBe(status)
    expect((await response.json()).code).toBe(code)
  }
  const second = await browser.newPage()
  try {
    const member = await login(second, fixture.actors.workspace_member, `/projects/${w.active}`)
    await second.getByRole('button', { name: 'Ekip', exact: true }).click()
    await expect(second.getByText('Üye ekleme için etkin proje ve doğrulanmış etkin liderlik gerekir.')).toBeVisible()
    await expect(second.getByLabel('Öğrenci kullanıcı kimliği')).toHaveCount(0)
    const reject = await second.request.post(path, { headers: member, data: { candidate_id: w.spare } })
    expect(reject.status()).toBe(403)
    expect((await reject.json()).code).toBe('forbidden')
  } finally { await second.close() }
  expect(memberships()).toEqual({ active: 3, candidate: 1, audit: 1, role: 'member' })
  expect(observe<[number, number]>(`SELECT json_build_array(
    (SELECT count(*) FROM public.project_members WHERE project_id=:'planning' AND ended_at IS NULL),
    (SELECT count(*) FROM public.audit_logs WHERE entity_id=:'planning' AND entity_type='project' AND action='member_added'));`, { planning: w.planning })).toEqual([1, 0])
  for (const [tab, title, capture] of [
    ['Kilometre Taşları', 'Kurgu Saha Teslimi', 'milestones'],
    ['Beceriler', 'Gerekli seviye 3 · Gerekli kişi 2', 'skills'],
    ['İş Yükü', 'Takım görev iş yükü', 'workload'],
  ]) {
    await page.getByRole('button', { name: tab, exact: true }).click()
    if (capture === 'workload') await expect(page.getByRole('table', { name: title })).toBeVisible()
    else await expect(page.getByText(title, { exact: true })).toBeVisible()
    await photo(page, capture)
    await widths(page, capture)
  }
  console.log('RH017_MEMBER http=200 active_before=2 active_after=3 candidate=1 audit=1 role=member readback=200 keyboard=true')
  console.log('RH017_MEMBER_REJECT duplicate=409:conflict full=409:conflict planning=409:conflict member=403:forbidden candidate=404:not_found new_writes=0')
  console.log('RH017_REPORTS milestones=true skills=true workload=true')
})

async function prepareTask(page: Page, title: string, status: ApiSchemas['Task']['status']) {
  await page.getByRole('button', { name: title, exact: true }).click()
  await page.getByLabel('Yeni görev durumu').selectOption(status)
  await page.getByRole('button', { name: 'Değişikliğe hazırlan' }).click()
  await expect(page.getByRole('heading', { name: 'Görev durumunu onayla' })).toBeFocused()
}

const column = (page: Page, label: string) => page.getByRole('region', { name: label, exact: true })
async function change(page: Page, id: string, expected: ApiSchemas['Task']['status'], destination: ApiSchemas['Task']['status']) {
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Durumu değiştir' })).toBeFocused()
  const [response] = await Promise.all([responseFor(page, 'PATCH', mutationPath(id)), page.keyboard.press('Enter')])
  expect(response.request().postDataJSON()).toEqual({ expected_status: expected, new_status: destination })
  return response
}

test('loads stable opaque cursor pages, resets filters and resets the board after a status write', async ({ page }) => {
  test.setTimeout(55_000)
  const headers = await login(page, fixture.actors.workspace_leader, `/projects/${w.cursor}`)
  const path = `${projects}/${w.cursor}/tasks`
  const firstResponse = page.waitForResponse((r) => r.url().includes(path) && r.url().includes('status=todo'))
  await page.getByRole('button', { name: 'Kanban', exact: true }).click()
  const first: ApiSchemas['Page_Task_'] = await (await firstResponse).json()
  expect(first.items.map((t) => t.id)).toEqual(w.cursor_tasks.slice().reverse().slice(0, 12))
  const cursor = first.next_cursor!
  expect(cursor).toBeTruthy()
  await photo(page, 'kanban', true)
  await widths(page, 'kanban')
  await axe(page, 'kanban')
  const [second] = await Promise.all([
    page.waitForResponse((r) => r.url().includes(path) && new URL(r.url()).searchParams.get('cursor') === cursor),
    page.getByRole('button', { name: 'Yapılacak daha fazla görev' }).click(),
  ])
  const secondPage: ApiSchemas['Page_Task_'] = await second.json()
  expect(secondPage.items.map((t) => t.id)).toEqual(w.cursor_tasks.slice().reverse().slice(12))
  const cards = column(page, 'Yapılacak')
  await expect(cards.getByRole('button', { name: /Kurgu İmleç Görevi/ })).toHaveCount(14)
  for (const [target, status] of [[w.cursor, 'done'], [w.active, 'todo']]) {
    const rejected = await page.request.get(`${projects}/${target}/tasks`, { headers, params: { cursor, status } })
    expect(rejected.status()).toBe(422)
    expect((await rejected.json()).code).toBe('invalid_request')
  }
  await page.getByLabel('Öncelik', { exact: true }).selectOption('high')
  await page.getByRole('button', { name: 'Görevleri filtrele' }).click()
  await expect(cards.getByText('3 görev gösteriliyor')).toBeVisible()
  await page.getByLabel('Öncelik', { exact: true }).selectOption('')
  await page.getByRole('button', { name: 'Görevleri filtrele' }).click()
  await expect(cards.getByText('12 görev gösteriliyor')).toBeVisible()
  await page.getByRole('button', { name: 'Yapılacak daha fazla görev' }).click()
  await expect(cards.getByText('14 görev gösteriliyor')).toBeVisible()
  await prepareTask(page, 'Kurgu İmleç Görevi 14', 'in_progress')
  const patched = await change(page, w.cursor_tasks[13], 'todo', 'in_progress')
  expect(patched.status()).toBe(200)
  expect(await statusOf(patched)).toBe('in_progress')
  await expect(cards.getByText('12 görev gösteriliyor')).toBeVisible()
  await expect(column(page, 'Devam ediyor').getByRole('button', { name: 'Kurgu İmleç Görevi 14' })).toBeVisible()
  await expect(cards.getByRole('button', { name: 'Kurgu İmleç Görevi 14' })).toHaveCount(0)
  console.log('RH017_CURSOR first=12 second=2 unique=14 ordered=true cross_filter=422 cross_project=422 filter_reset=true write_reset=true')
  await page.getByRole('button', { name: 'Görevi kapat' }).click()
  await expect(page.getByRole('heading', { name: 'Kanban' })).toBeFocused()
  const movedId = w.cursor_tasks[13]
  await prepareTask(page, 'Kurgu İmleç Görevi 14', 'review')
  let attempts = 0
  let upstream = 0
  await page.route(`**${mutationPath(movedId)}`, async (route) => {
    attempts++
    upstream = (await route.fetch({ maxRetries: 0 })).status()
    await route.abort('failed')
  })
  await page.keyboard.press('Tab')
  await page.keyboard.press('Enter')
  await expect(page.getByText(/Güncel durum: İncelemede.*sonucu kesinleştirilemedi/)).toBeVisible()
  await expect(column(page, 'İncelemede').getByRole('button', { name: 'Kurgu İmleç Görevi 14' })).toBeVisible()
  expect(upstream).toBe(200)
  expect(attempts).toBe(1)
  const state = observe<[string, number]>(`SELECT json_build_array(t.status,
    (SELECT count(*) FROM public.audit_logs WHERE action='task_status_changed' AND entity_type='task' AND entity_id=t.id))
    FROM public.tasks t WHERE t.id=:'task';`, { task: movedId })
  expect(state).toEqual(['review', 2])
  console.log('RH017_LOST_RESPONSE injected=true upstream=200 attempts=1 observed=review audit_delta=1 attribution=uncertain')
})

function taskState(task = w.target) {
  return observe<{ status: string; completed: string | null; updated: string; eligible: number; done: number; progress: string; audit: number }>(`
    SELECT set_config('researchhub.actor_id', :'actor', false) AS actor \\gset
    SELECT json_build_object('status',t.status,'completed',t.completed_at,'updated',t.updated_at,
      'eligible',p.eligible_count,'done',p.done_count,'progress',p.progress_pct::text,
      'audit',(SELECT count(*) FROM public.audit_logs WHERE action='task_status_changed' AND entity_type='task' AND entity_id=t.id))
    FROM public.tasks t JOIN public.v_project_progress p ON p.project_id=t.project_id WHERE t.id=:'task';
  `, { actor: w.leader, task })
}

test('completes and reopens a native task, reconciles stale state and enforces actor boundaries', async ({ page, browser }) => {
  test.setTimeout(65_000)
  const headers = await login(page, fixture.actors.workspace_leader, `/projects/${w.active}`)
  await expect(page.getByText('%25,00', { exact: true })).toBeVisible()
  const before = taskState()
  expect(before).toMatchObject({ status: 'review', completed: null, eligible: 4, done: 1, progress: '25.00', audit: 0 })
  await page.getByRole('button', { name: 'Kanban', exact: true }).click()
  await expect(column(page, 'İncelemede').getByRole('button', { name: targetTitle })).toBeVisible()
  await page.setViewportSize({ width: 390, height: 900 })
  await page.locator('.workspace-boards').evaluate((board) => board.scrollIntoView({ block: 'start' }))
  await photo(page, 'kanban-mobile')
  await page.setViewportSize({ width: 1440, height: 900 })
  const summary = '/api/v1/dashboard/summary'
  const openBefore = (await (await page.request.get(summary, { headers })).json()).visible_open_task_count
  await prepareTask(page, targetTitle, 'done')
  const updated = await change(page, w.target, 'review', 'done')
  expect(updated.status()).toBe(200)
  expect(await statusOf(updated)).toBe('done')
  const done = taskState()
  expect(done).toMatchObject({ status: 'done', eligible: 4, done: 2, progress: '50.00', audit: 1 })
  expect(done.completed).toBe(done.updated)
  expect(Date.parse(done.updated)).toBeGreaterThan(Date.parse(before.updated))
  await expect(page.getByText('%50,00', { exact: true })).toBeVisible()
  await expect(column(page, 'Tamamlandı').getByRole('button', { name: targetTitle })).toBeVisible()
  const readback = await page.request.get(`/api/v1/tasks/${w.target}`, { headers })
  expect(readback.status()).toBe(200)
  expect((await readback.json()).status).toBe('done')
  const workloadDuring = await page.request.get(`${projects}/${w.active}/workload`, { headers })
  const own = (await workloadDuring.json()).items.find((row: ApiSchemas['Workload']) => row.user_id === w.member)
  expect(own).toMatchObject({ open_count: 0, done_count: 1 })
  expect((await (await page.request.get(summary, { headers })).json()).visible_open_task_count).toBe(openBefore - 1)
  await photo(page, 'task-done', true)
  await widths(page, 'task-detail')

  await page.getByRole('button', { name: 'Görevi kapat' }).click()
  await prepareTask(page, targetTitle, 'review')
  const reopened = await change(page, w.target, 'done', 'review')
  expect(reopened.status()).toBe(200)
  expect(taskState()).toMatchObject({ status: 'review', completed: null, eligible: 4, done: 1, progress: '25.00', audit: 2 })
  await expect(column(page, 'İncelemede').getByRole('button', { name: targetTitle })).toBeVisible()
  await page.getByRole('button', { name: 'Görevi kapat' }).click()
  await prepareTask(page, targetTitle, 'done')

  const member = await browser.newPage()
  try {
    const memberAuth = await login(member, fixture.actors.workspace_member, `/projects/${w.active}`)
    const list = await member.request.get(`${projects}/${w.active}/tasks`, { headers: memberAuth })
    expect((await list.json()).items.map((row: ApiSchemas['Task']) => row.id)).toEqual([w.target])
    const full = await page.request.get(`${projects}/${w.active}/tasks`, { headers })
    expect((await full.json()).items).toHaveLength(4)
    const memberProgress = await member.request.get(`${projects}/${w.active}/progress`, { headers: memberAuth })
    expect(await memberProgress.json()).toMatchObject({ progress_pct: '25.00', eligible_count: 4, done_count: 1 })
    await member.getByRole('button', { name: 'Kanban', exact: true }).click()
    await expect(column(member, 'İncelemede').getByRole('button', { name: targetTitle })).toBeVisible()
    await expect(member.getByRole('button', { name: 'Kurgu Bulguları Derle' })).toHaveCount(0)
    await member.getByRole('button', { name: targetTitle, exact: true }).click()
    await expect(member.getByLabel('Yeni görev durumu').getByRole('option', { name: 'İptal edildi' })).toHaveCount(0)
    const committed = await member.request.patch(mutationPath(w.target), { headers: memberAuth, data: { expected_status: 'review', new_status: 'in_progress' } })
    expect(committed.status()).toBe(200)
    const current = taskState()
    expect(current).toMatchObject({ status: 'in_progress', audit: 3 })
    const stale = await change(page, w.target, 'review', 'done')
    expect(stale.status()).toBe(409)
    expect((await stale.json()).code).toBe('conflict')
    await expect(page.getByText(/Görev mevcut durum nedeniyle.*Güncel durum: Devam ediyor/)).toBeVisible()
    await expect(column(page, 'Devam ediyor').getByRole('button', { name: targetTitle })).toBeVisible()
    expect(taskState()).toEqual(current)
    await photo(page, 'task-stale', true)
    await widths(page, 'conflict')
    for (const [id, previous, next] of [[w.target, 'in_progress', 'cancelled'], [w.target, 'in_progress', 'archived'], [w.other_task, 'todo', 'done']]) {
      const rejected = await member.request.patch(mutationPath(id), { headers: memberAuth, data: { expected_status: previous, new_status: next } })
      expect(rejected.status()).toBe(403)
      expect((await rejected.json()).code).toBe('forbidden')
    }
    expect(taskState()).toEqual(current)
    expect(observe<number>(`SELECT count(*) FROM public.audit_logs WHERE action='task_status_changed' AND entity_id=:'task';`, { task: w.other_task })).toBe(0)
  } finally { await member.close() }

  const advisor = await browser.newPage()
  try {
    const actor = await login(advisor, fixture.actors.workspace_advisor, `/projects/${w.active}`)
    expect((await advisor.request.get(`/api/v1/tasks/${w.target}`, { headers: actor })).status()).toBe(200)
    const denied = await advisor.request.patch(mutationPath(w.target), { headers: actor, data: { expected_status: 'in_progress', new_status: 'done' } })
    expect(denied.status()).toBe(403)
    expect(taskState().audit).toBe(3)
  } finally { await advisor.close() }
  const outsider = await browser.newPage()
  try {
    const actor = await login(outsider, fixture.actors.workspace_spare, '/projects')
    expect((await outsider.request.get(`/api/v1/tasks/${w.target}`, { headers: actor })).status()).toBe(404)
  } finally { await outsider.close() }
  await page.getByRole('button', { name: 'Görevi kapat' }).click()
  const beforeArchive = taskState(w.done)
  expect(beforeArchive).toMatchObject({ status: 'done', eligible: 4, done: 1, progress: '25.00', audit: 0 })
  expect(beforeArchive.completed).not.toBeNull()
  const doneTitle = 'Kurgu Ölçüm Yöntemini Belgele'
  await prepareTask(page, doneTitle, 'archived')
  const archived = await change(page, w.done, 'done', 'archived')
  expect(archived.status()).toBe(200)
  expect(taskState(w.done)).toMatchObject({ status: 'archived', completed: beforeArchive.completed, eligible: 3, done: 0, progress: '0.00', audit: 1 })
  await expect(page.getByText('%0,00', { exact: true })).toBeVisible()
  await expect(column(page, 'Tamamlandı').getByRole('button', { name: doneTitle })).toHaveCount(0)
  await page.getByRole('button', { name: 'Görev geçmişi' }).click()
  await expect(column(page, 'Arşivlendi').getByRole('button', { name: doneTitle })).toBeVisible()
  console.log('RH017_TASK http=200 expected=review new=done progress=25.00:50.00 eligible=4 done=1:2 timestamp=server audit_delta=1 workload=true dashboard=true keyboard=true')
  console.log('RH017_REOPEN http=200 expected=done new=review completed_at=null progress=25.00 audit_delta=1')
  console.log('RH017_STALE expected=review competing=in_progress http=409 code=conflict final=in_progress extra_audit=0 refreshed=true')
  console.log('RH017_SCOPE leader_rows=4 member_rows=1 canonical_eligible=4 canonical_done=1 progress=25.00')
  console.log('RH017_AUTHZ member_own=200 member_cancel=403 member_archive=403 other_task=403 outsider_read=404 advisor_read=200 advisor_write=403 extra_audits=0')
  console.log('RH017_ARCHIVE http=200 historical_completed_at=preserved eligible=4:3 progress=25.00:0.00 audit_delta=1 history=true')
  console.log(`RH017_BROWSER chromium=${browser.version()} real_tcp=true restricted_roles=true`)
})
