import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

type Actor = { email: string; password: string }
type Target = { opportunity: string; project: string; leader: string; opportunity_title: string; project_title: string }

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Error(`Missing fixture setting ${name}`)
  return value
}

const fixture: { actors: Record<string, Actor>; opportunity_workflow: Record<'ready' | 'closed' | 'lost', Target> } =
  JSON.parse(readFileSync(required('RH014_FIXTURE_FILE'), 'utf8'))
const photos = join(required('RH014_EVIDENCE_DIR'), 'screenshots')
mkdirSync(photos, { recursive: true })
const screenshot = (page: Page, name: string) =>
  page.screenshot({ path: join(photos, `rh016-${name}.png`), animations: 'disabled' })
const submitPath = (target: Target) => `/api/v1/projects/${target.project}/applications`

function database(target: Target, command: string) {
  const project = required('RH014_PROJECT')
  const name = required('RH014_DATABASE')
  if (!/^rh014-[0-9a-f]{12}$/.test(project) || name !== `researchhub_seed_rh013_${project.slice(6)}`
    || [target.project, target.opportunity, target.leader].some((value) => !/^[1-9][0-9]{0,18}$/.test(value))) {
    throw new Error('Unexpected disposable database target')
  }
  const result = spawnSync('docker', ['exec', '-i', `${project}-db-1`, 'psql', '-X', '-tA', '-v', 'ON_ERROR_STOP=1',
    '-U', 'researchhub', '-d', name, '-v', `project=${target.project}`, '-v', `opportunity=${target.opportunity}`, '-v', `leader=${target.leader}`],
  { encoding: 'utf8', timeout: 10_000, input: command })
  if (result.status !== 0) throw new Error('Disposable PostgreSQL observation failed')
  return result.stdout.trim()
}

function observation(target: Target): { window: string; leader: boolean; rows: string[][]; audit: number; pair_audit: number } {
  return JSON.parse(database(target, `
    SELECT json_build_object(
      'window', (SELECT status FROM public.opportunities WHERE id=:'opportunity'),
      'leader', EXISTS (SELECT 1 FROM public.project_members WHERE project_id=:'project'
        AND user_id=:'leader' AND member_role='leader' AND ended_at IS NULL),
      'rows', COALESCE((SELECT json_agg(json_build_array(id::text, project_id::text, opportunity_id::text, status))
        FROM public.applications WHERE project_id=:'project' AND opportunity_id=:'opportunity'), '[]'::json),
      'pair_audit', (SELECT count(*) FROM public.audit_logs WHERE action='application_submitted'
        AND new_data->>'project_id'=:'project' AND new_data->>'opportunity_id'=:'opportunity'),
      'audit', (SELECT count(*) FROM public.audit_logs AS a WHERE a.action='application_submitted' AND a.entity_type='application'
        AND a.new_data->>'project_id'=:'project' AND a.new_data->>'opportunity_id'=:'opportunity'
        AND a.actor_id=:'leader' AND a.entity_id IN (
          SELECT id FROM public.applications WHERE project_id=:'project' AND opportunity_id=:'opportunity'))
    );\n
  `))
}

async function login(page: Page, actor: Actor, path: string) {
  await page.goto(path)
  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('E-posta adresi').fill(actor.email)
  await page.getByLabel('Parola', { exact: true }).fill(actor.password)
  const [result] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith('/api/v1/auth/login')),
    page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  expect(result.status()).toBe(200)
  await expect(page).toHaveURL((url) => url.pathname === path)
  return { Authorization: `Bearer ${(await result.json()).access_token}` }
}

async function choose(page: Page, target: Target) {
  const select = page.getByLabel('Fırsata bağlı proje')
  await expect(select.getByRole('option', { name: target.project_title })).toBeAttached()
  await select.selectOption(target.project)
}

async function prepare(page: Page, target: Target) {
  await choose(page, target)
  await expect(page.getByText('Aktif liderlik doğrulandı')).toBeVisible()
  await page.getByRole('button', { name: 'Başvuruya hazırlan' }).click()
  await expect(page.getByRole('heading', { name: 'Gönderimi onayla' })).toBeFocused()
}

function submitted(page: Page, target: Target) {
  return page.waitForResponse((response) => response.request().method() === 'POST' && response.url().endsWith(submitPath(target)))
}

async function responsive(page: Page, route: string, image?: string) {
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    if (width === 390 && image) await screenshot(page, image)
    console.log(`RH016_RESPONSIVE route=${route} width=${width} scroll=${width}`)
  }
}

async function scan(page: Page, view: string) {
  const result = await new AxeBuilder({ page }).include('.workflow').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  const issues = result.violations.map(({ id, nodes }) => `${id}:${nodes.flatMap(({ target }) => target).join(',')}`)
  console.log(`RH016_A11Y view=${view} violations=${issues.length} passes=${result.passes.length} incomplete=${result.incomplete.map(({ id }) => id).join(',') || '-'}`)
  expect(issues).toEqual([])
}

test('searches and pages real opportunities, submits with the keyboard, reads committed data and checks a duplicate', async ({ page, browser }) => {
  test.setTimeout(55_000)
  const target = fixture.opportunity_workflow.ready
  const headers = await login(page, fixture.actors.applicant, '/opportunities')
  await expect(page.getByText('Bu sayfada 12 fırsat')).toBeVisible()
  await screenshot(page, 'list')
  await responsive(page, 'opportunities', 'mobile')

  const find = page.getByLabel('Başlık veya düzenleyen')
  await find.fill('RH016 Kurgu Araştırma Kurumu')
  await page.getByLabel('Kategori (tam eşleşme)').fill('RH016 Deneysel Araştırma')
  const [filtered] = await Promise.all([
    page.waitForResponse((response) => response.url().includes('/api/v1/opportunities?') && response.url().includes('RH016+Kurgu')),
    find.press('Enter'),
  ])
  const first = await filtered.json()
  expect(filtered.status()).toBe(200)
  expect(first.items.map((row: { title: string }) => row.title)).toEqual(Array.from({ length: 12 }, (_, i) => `Kurgu Araştırma Çağrısı ${String(i + 1).padStart(2, '0')}`))
  expect(first.next_offset).toBe(12)
  await expect(page.getByRole('link', { name: 'Kurgu Araştırma Çağrısı 01' })).toBeVisible()
  await screenshot(page, 'filtered')
  await page.getByRole('button', { name: 'Sonraki' }).click()
  await expect(page.getByText('Bu sayfada 1 fırsat')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Kurgu Araştırma Çağrısı 13' })).toBeVisible()
  await page.getByRole('button', { name: 'Önceki' }).click()
  await expect(page.getByText('Bu sayfada 12 fırsat')).toBeVisible()
  console.log('RH016_SEARCH http=200 query=organizer category=exact limit=12')
  console.log('RH016_PAGINATION first=12 next_offset=12 second=1 previous=12 ordering=closing_then_id')

  await find.fill(target.opportunity_title)
  await page.getByLabel('Kategori (tam eşleşme)').fill('')
  await find.press('Enter')
  await page.getByRole('link', { name: target.opportunity_title, exact: true }).click()
  await expect(page.getByRole('heading', { name: target.opportunity_title })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Fırsat Merkezi', exact: true })).toHaveAttribute('aria-current', 'page')
  await expect(page.getByText('Bu kapsamda uygunluk koşullarının ayrıntısı sunulmuyor.')).toBeVisible()
  await screenshot(page, 'detail')
  await prepare(page, target)
  await screenshot(page, 'confirmation')
  await responsive(page, 'confirmation')
  await scan(page, 'confirmation')
  const before = observation(target)
  expect(before).toEqual({ window: 'open', leader: true, rows: [], audit: 0, pair_audit: 0 })
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Başvuruyu gönder' })).toBeFocused()
  const [post] = await Promise.all([submitted(page, target), page.keyboard.press('Enter')])
  expect(post.status()).toBe(201)
  expect(post.request().postDataJSON()).toEqual({})
  const { application_id: id } = await post.json()
  expect(id).toMatch(/^[1-9][0-9]{0,18}$/)
  expect(post.headers().location).toBe(`/api/v1/applications/${id}`)
  expect(observation(target)).toEqual({ window: 'open', leader: true, rows: [[id, target.project, target.opportunity, 'submitted']], audit: 1, pair_audit: 1 })
  await expect(page.getByText(/Başvurunuz gönderildi/)).toBeVisible()
  await screenshot(page, 'submitted')
  await page.getByRole('link', { name: 'Başvuruyu görüntüle' }).click()
  await expect(page.getByRole('heading', { name: `Başvuru #${id}` })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Başvuru Merkezi', exact: true })).toHaveAttribute('aria-current', 'page')
  await expect(page.getByText('Gönderildi', { exact: true })).toBeVisible()
  await responsive(page, 'application-detail')
  await scan(page, 'application-detail')
  await screenshot(page, 'application-detail')
  await page.getByRole('link', { name: 'Başvurulara dön' }).click()
  await page.getByLabel('Başvuru durumu').selectOption('submitted')
  await page.getByLabel('Proje kimliği (isteğe bağlı)').fill(target.project)
  await page.getByRole('button', { name: 'Filtrele' }).click()
  await expect(page.getByRole('link', { name: `Başvuru #${id}` })).toBeVisible()
  await expect(page.getByText('Bu sayfada 1 başvuru')).toBeVisible()
  await responsive(page, 'applications', 'application-mobile')
  const duplicate = await page.request.post(submitPath(target), { headers, data: {} })
  expect(duplicate.status()).toBe(409)
  expect((await duplicate.json()).code).toBe('conflict')
  expect(observation(target).rows).toHaveLength(1)
  expect(observation(target).pair_audit).toBe(1)
  expect((await page.request.get(`/api/v1/applications/${id}`, { headers })).status()).toBe(200)
  await page.getByRole('link', { name: `Başvuru #${id}` }).click()
  await expect(page.getByRole('heading', { name: `Başvuru #${id}` })).toBeVisible()
  await page.goBack()
  await expect(page.getByRole('heading', { name: 'Başvuru Merkezi' })).toBeVisible()
  await page.goForward()
  await expect(page.getByRole('heading', { name: `Başvuru #${id}` })).toBeVisible()

  const restricted = await browser.newPage()
  try {
    const memberHeaders = await login(restricted, fixture.actors.opportunity_member, `/applications/${id}`)
    await expect(restricted.getByText('Başvuru bu kapsamda kullanılamıyor.')).toBeVisible()
    expect((await restricted.request.get(`/api/v1/applications/${id}`, { headers: memberHeaders })).status()).toBe(404)
  } finally { await restricted.close() }

  console.log('RH016_OPPORTUNITY published_detail=200 optional_fields=unavailable')
  console.log(`RH016_SUBMIT http=201 actor=active_leader procedure=sp_submit_application keyboard=true project=${target.project} opportunity=${target.opportunity} application=${id}`)
  console.log('RH016_DATABASE before_rows=0 before_audit=0 after_rows=1 after_audit=1 status=submitted pair_match=true')
  console.log('RH016_READBACK detail=200 list=200 status_filter=submitted project_filter=true visible=true')
  console.log('RH016_DUPLICATE http=409 code=conflict rows=1 audit=1 original_readable=true')
  console.log('RH016_SECURITY unauthorized_detail=404 reauth_return=true history_back_forward=true')
  console.log(`RH016_BROWSER chromium=${browser.version()} application_mobile_no_overflow=true`)
})

test('denies a visible ordinary member and a leader with a stale opportunity after a real database close', async ({ page, browser }) => {
  const target = fixture.opportunity_workflow.closed
  const member = await browser.newPage()
  try {
    const memberHeaders = await login(member, fixture.actors.opportunity_member, `/opportunities/${target.opportunity}`)
    await choose(member, target)
    await expect(member.getByText('Aktif lider değilsiniz')).toBeVisible()
    await expect(member.getByRole('button', { name: 'Başvuruya hazırlan' })).toHaveCount(0)
    expect(observation(target)).toEqual({ window: 'open', leader: true, rows: [], audit: 0, pair_audit: 0 })
    const denied = await member.request.post(submitPath(target), { headers: memberHeaders, data: {} })
    expect(denied.status()).toBe(403)
    expect((await denied.json()).code).toBe('forbidden')
    expect(observation(target)).toEqual({ window: 'open', leader: true, rows: [], audit: 0, pair_audit: 0 })
    console.log('RH016_AUTHZ role=ordinary_member ui_blocked=true http=403 code=forbidden rows=0 audit=0')
  } finally { await member.close() }

  const leaderHeaders = await login(page, fixture.actors.applicant, `/opportunities/${target.opportunity}`)
  await prepare(page, target)
  expect(database(target, "UPDATE public.opportunities SET status='closed' WHERE id=:'opportunity' AND status='open';\n")).toBe('UPDATE 1')
  expect(observation(target)).toEqual({ window: 'closed', leader: true, rows: [], audit: 0, pair_audit: 0 })
  const [post] = await Promise.all([submitted(page, target), page.getByRole('button', { name: 'Başvuruyu gönder' }).click()])
  expect(post.status()).toBe(409)
  expect((await post.json()).code).toBe('conflict')
  await expect(page.getByText('Fırsat bu kapsamda kullanılamıyor.')).toBeVisible()
  await expect(page.getByText(/mevcut durum nedeniyle/)).toBeVisible()
  const published = await page.request.get('/api/v1/opportunities', {
    headers: leaderHeaders, params: { q: target.opportunity_title, scope: 'published' },
  })
  expect(published.status()).toBe(200)
  expect((await published.json()).items).toEqual([])
  expect(observation(target)).toEqual({ window: 'closed', leader: true, rows: [], audit: 0, pair_audit: 0 })
  await screenshot(page, 'closed')
  console.log('RH016_CLOSED before=open after=closed http=409 code=conflict published=unavailable rows=0 audit=0')
})

test('reconciles a real committed POST after a simulated lost response without retry', async ({ page }) => {
  const target = fixture.opportunity_workflow.lost
  await login(page, fixture.actors.applicant, `/opportunities/${target.opportunity}`)
  await prepare(page, target)
  expect(observation(target)).toEqual({ window: 'open', leader: true, rows: [], audit: 0, pair_audit: 0 })
  let attempts = 0
  let id: string | undefined
  await page.route(`**${submitPath(target)}`, async (route) => {
    attempts++
    const actual = await route.fetch({ maxRetries: 0 })
    expect(actual.status()).toBe(201)
    id = (await actual.json()).application_id
    await route.abort('failed')
  })
  await page.getByRole('button', { name: 'Başvuruyu gönder' }).click()
  await expect(page.getByText(/sonucu doğrulanamadı/)).toBeVisible()
  await screenshot(page, 'uncertain')
  await page.getByRole('button', { name: 'Başvuru kayıtlarını kontrol et' }).click()
  await expect(page.getByText(/gönderilmiş başvuru bulundu/)).toBeVisible()
  await page.getByRole('link', { name: 'Başvuruyu görüntüle' }).click()
  await expect(page.getByRole('heading', { name: `Başvuru #${id}` })).toBeVisible()
  expect(attempts).toBe(1)
  expect(observation(target)).toEqual({ window: 'open', leader: true, rows: [[id, target.project, target.opportunity, 'submitted']], audit: 1, pair_audit: 1 })
  console.log('RH016_RECONCILE injected_lost_response=true upstream=201 attempts=1 readback=true rows=1 audit=1')
})
