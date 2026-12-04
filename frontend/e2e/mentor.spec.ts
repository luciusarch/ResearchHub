import { expect, test, type Page } from '@playwright/test'
import { checkLayout } from './rh020-layout'
import { database, login, readFixture, requestWrite, screenshot, setting } from './rh020-support'

type Mentor = Record<'main' | 'private' | 'recovery_project' | 'advisor' | 'unrelated' | 'unassigned' |
  'coordinator' | 'admin' | 'member' | 'pager' | 'recovery', string>
type Receipt = { session_id: string; session_version: string }
type Session = { project: string; advisor: string; at: string; status: string; version: string; feedback: string | null;
  audit: { actor: string; action: string; old: null; fields: Record<string, string> }[] }

const fixture = readFixture<{ mentor: Mentor }>()
const mentor = fixture.mentor
const root = (project: string) => '/api/v1/projects/' + project
const write = (project: string) => root(project) + '/mentor-sessions'
const feedback = (project: string) => root(project) + '/mentor-feedback'
const managed = '/api/v1/mentor/managed-sessions'
const assigned = '/api/v1/mentor/assigned-projects'
const workloadPath = '/api/v1/mentor/workload'
const summary = (page: Page) => page.getByRole('heading', { name: 'Kendi iş yüküm' }).locator('..')
const counts = (page: Page) => summary(page).getByText('Yaklaşan görüşme', { exact: true }).locator('..').locator('dd')
const row = (page: Page, id: string) => page.getByRole('heading', { name: 'Görüşme #' + id }).locator('xpath=ancestor::li[1]')
const confirmed = 'Görüşmeyi tamamlamayı onaylıyorum.'
const cancelled = 'Görüşmeyi iptal etmeyi onaylıyorum.'
const saved = 'Sunucu görüşme yazımını onayladı.'

function record(id: string) {
  return database<Session>(`
    SELECT json_build_object('project',s.project_id::text,'advisor',s.advisor_id::text,'at',s.scheduled_at,
      'status',s.status,'version',s.session_version::text,'feedback',s.feedback,
      'audit',coalesce((SELECT json_agg(json_build_object('actor',a.actor_id::text,'action',a.action,
        'old',a.old_data,'fields',(SELECT json_object_agg(key,value) FROM jsonb_each_text(a.new_data))) ORDER BY a.id)
        FROM public.audit_logs a WHERE a.entity_type='mentor_session' AND a.entity_id=s.id),'[]'::json))
    FROM public.mentor_sessions s WHERE s.id=:'id';
  `, { id })
}

function event(actor: string, project: string, action: string, status: string, version: string) {
  return { actor, action: 'mentor_session_' + action, old: null,
    fields: { project_id: project, status, session_version: version } }
}

async function workload(page: Page, headers: Record<string, string>, expected: number) {
  const persisted = database<{ projects: number; sessions: number }>(`
    SELECT json_build_object('projects',active_project_count,'sessions',upcoming_session_count)
    FROM public.v_mentor_workload WHERE advisor_id=:'advisor';
  `, { advisor: mentor.advisor })
  expect(persisted).toEqual({ projects: 1, sessions: expected })
  const response = await page.request.get(workloadPath, { headers })
  expect(response.status()).toBe(200)
  expect((await response.json()).items).toEqual([{ advisor_id: mentor.advisor, active_project_count: 1, upcoming_session_count: expected }])
  await expect(counts(page)).toHaveText(String(expected))
}

async function selectProject(page: Page, project: string) {
  await page.getByLabel('Atandığım projeyi seç').selectOption(project)
}

async function plan(page: Page, date: string) {
  await page.getByRole('button', { name: 'Görüşme planla' }).click()
  const form = page.getByRole('dialog', { name: 'Görüşme planla' })
  await expect(form.getByText('Saat dilimi Europe/Istanbul')).toBeVisible()
  await form.getByLabel('Tarih ve saat').fill(date)
  return form
}

async function schedule(page: Page, project: string, local: string, utc: string, advisor: string) {
  const dialog = await plan(page, local)
  const response = await requestWrite(page, write(project), () => dialog.getByRole('button', { name: 'Görüşme planla' }).click(), 201)
  const ack = await response.json() as Receipt
  expect(response.request().postDataJSON()).toEqual({ scheduled_at: utc })
  expect(ack.session_version).toBe('1')
  expect(BigInt(ack.session_id)).toBeGreaterThan(2n ** 53n)
  await expect(dialog).toBeHidden()
  await expect(page.getByText(saved)).toBeVisible()
  const persisted = record(ack.session_id)
  expect(new Date(persisted.at).toISOString()).toBe(utc)
  expect(persisted).toMatchObject({ advisor, project, status: 'scheduled', version: '1', feedback: null,
    audit: [event(advisor, project, 'scheduled', 'scheduled', '1')] })
  console.log(`RH020_MENTOR action=schedule status=201 id=${ack.session_id} version=1 audit=1 utc=${utc}`)
  return ack.session_id
}

test('mentor workflow uses native commands, exact versions and canonical workload @mentor-write', async ({ page }) => {
  test.setTimeout(70_000)
  const project = mentor.main
  const who = mentor.advisor
  const headers = await login(page, fixture, 'mentor-advisor', '/mentors')
  await selectProject(page, project)
  await workload(page, headers, 0)
  const first = await schedule(page, project, '2090-11-01T13:30', '2090-11-01T10:30:00.000Z', who)
  await workload(page, headers, 1)
  const second = await schedule(page, project, '2090-11-02T14:30', '2090-11-02T11:30:00.000Z', who)
  await workload(page, headers, 2)
  const date = '2090-11-03T15:30'
  const utc = '2090-11-03T12:30:00.000Z'
  const path = `${write(project)}/${first}/reschedule`
  await row(page, first).getByRole('button', { name: 'Yeniden planla' }).click()
  const editor = page.getByRole('dialog', { name: 'Yeniden planla' })
  await editor.getByLabel('Tarih ve saat').fill(date)
  await page.route('**' + path, async (route) => {
    const competing = await page.request.patch(path, { headers, data: {
      expected_version: '1', scheduled_at: '2090-11-04T10:00:00Z',
    } })
    expect(competing.status()).toBe(200)
    expect(await competing.json()).toEqual({ session_version: '2' })
    await route.continue()
  }, { times: 1 })
  const conflict = await requestWrite(page, path, () => editor.getByRole('button', { name: 'Yeniden planla' }).click(), 409)
  expect(conflict.request().postDataJSON()).toEqual({ expected_version: '1', scheduled_at: utc })
  await expect(editor.getByLabel('Tarih ve saat')).toHaveValue(date)
  await expect(editor.getByRole('button', { name: 'Yeniden planla' })).toBeDisabled()
  await editor.getByRole('button', { name: 'Güncel sürümü inceledim' }).click()
  const reschedule = await requestWrite(page, path, () => editor.getByRole('button', { name: 'Yeniden planla' }).click(), 200)
  expect(reschedule.request().postDataJSON()).toEqual({ expected_version: '2', scheduled_at: utc })
  expect(await reschedule.json()).toEqual({ session_version: '3' })
  const priorAudit = [event(who, project, 'scheduled', 'scheduled', '1'),
    event(who, project, 'rescheduled', 'scheduled', '2'), event(who, project, 'rescheduled', 'scheduled', '3')]
  expect(record(first)).toMatchObject({ advisor: who, project, version: '3', status: 'scheduled', audit: priorAudit })
  expect(new Date(record(first).at).toISOString()).toBe(utc)
  await workload(page, headers, 2)

  await row(page, first).getByRole('button', { name: 'Tamamla' }).click()
  const complete = page.getByRole('dialog', { name: 'Tamamla' })
  const note = '<b>Kurgu tamamlanmış geri bildirim</b>'
  await complete.getByLabel('Geri bildirim (isteğe bağlı)').fill(note)
  await expect(complete.getByRole('button', { name: 'Tamamla' })).toBeDisabled()
  await complete.getByLabel(confirmed).check()
  const completion = await requestWrite(page, `${write(project)}/${first}/complete`,
    () => complete.getByRole('button', { name: 'Tamamla' }).click(), 200)
  expect(completion.request().postDataJSON()).toEqual({ expected_version: '3', feedback: note })
  expect(await completion.json()).toEqual({ session_version: '4' })
  expect(record(first)).toMatchObject({ advisor: who, project, version: '4', status: 'completed', feedback: note,
    audit: [...priorAudit, event(who, project, 'completed', 'completed', '4')] })
  await workload(page, headers, 1)
  await expect(row(page, first)).toHaveCount(0)

  await row(page, second).getByRole('button', { name: 'Görüşmeyi iptal et' }).click()
  const cancel = page.getByRole('dialog', { name: 'Görüşmeyi iptal et' })
  await cancel.getByLabel(cancelled).check()
  const cancellation = await requestWrite(page, `${write(project)}/${second}/cancel`,
    () => cancel.getByRole('button', { name: 'Görüşmeyi iptal et' }).click(), 200)
  expect(cancellation.request().postDataJSON()).toEqual({ expected_version: '1' })
  expect(await cancellation.json()).toEqual({ session_version: '2' })
  expect(record(second)).toMatchObject({ advisor: who, project, version: '2', status: 'cancelled', feedback: null,
    audit: [event(who, project, 'scheduled', 'scheduled', '1'), event(who, project, 'cancelled', 'cancelled', '2')] })
  await workload(page, headers, 0)
  await page.getByRole('button', { name: 'Tüm görüşmeleri göster' }).click()
  await expect(row(page, first)).toContainText('Tamamlandı')
  await expect(row(page, second)).toContainText('İptal edildi')
  await expect(row(page, first).getByRole('button')).toHaveCount(0)
  await expect(row(page, second).getByRole('button')).toHaveCount(0)
  expect((await page.request.patch(path, { headers, data: { expected_version: '4', scheduled_at: utc } })).status()).toBe(409)
  console.log(`RH020_MENTOR action=reschedule status=200,409,200 id=${first} version=1,2,3 audit_delta=2`)
  console.log(`RH020_MENTOR action=complete status=200 id=${first} version=4 audit_delta=1`)
  console.log(`RH020_MENTOR action=cancel status=200 id=${second} version=2 audit_delta=1`)
  console.log('RH020_MENTOR_WORKLOAD sequence=0,1,2,2,1,0 db_api_ui=true terminal=409')
  await checkLayout(page, 'mentor', '.mentor-center', 'mentor-mobile')
  await screenshot(page, 'mentor-desktop')
  const open = page.getByRole('button', { name: 'Görüşme planla' })
  await open.press('Enter')
  await checkLayout(page, 'mentor-form', '.mentor-editor', 'mentor-form-mobile')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeHidden()
  await expect(open).toBeFocused()
  console.log('RH020_KEYBOARD view=mentor-form open=enter close=escape focus_restored=true')

  const draft = await plan(page, '2090-12-02T14:00')
  database("UPDATE public.project_advisors SET ended_at=clock_timestamp() WHERE project_id=:'id' AND advisor_id=:'advisor';",
    { id: project, advisor: who }, true)
  let submitted = 0
  page.on('request', (item) => { if (item.method() === 'POST' && new URL(item.url()).pathname === write(project)) submitted++ })
  await draft.getByRole('button', { name: 'Görüşme planla' }).click()
  await expect(draft).toBeHidden()
  await expect(row(page, first)).toHaveCount(0)
  expect(submitted).toBe(0)
  expect((await page.request.post(write(project), { headers, data: { scheduled_at: utc } })).status()).toBe(403)
  console.log('RH020_MENTOR_SCOPE assignment_ended=true ui_write_requests=0 former_advisor_http=403')
})

test('mentor assigned and managed pages use server offsets and window filtering @mentor-read', async ({ page }) => {
  const headers = await login(page, fixture, 'mentor-pager', '/mentors')
  const assignments = page.getByRole('heading', { name: 'Atandığım projeler' }).locator('xpath=ancestor::section[1]')
  const sessions = page.getByRole('heading', { name: 'Görüşmelerim' }).locator('xpath=ancestor::section[1]')
  const first = await page.request.get(assigned + '?limit=12&offset=0', { headers })
  const firstPage = await first.json()
  expect(first.status()).toBe(200)
  expect(firstPage.items).toHaveLength(12)
  expect(firstPage.has_more).toBe(true)
  const second = page.waitForResponse((item) => new URL(item.url()).pathname === assigned
    && new URL(item.url()).searchParams.get('offset') === String(firstPage.next_offset))
  await assignments.getByRole('button', { name: 'Sonraki' }).click()
  expect((await (await second).json()).items).toHaveLength(1)
  await expect(assignments.getByRole('link', { name: 'Kurgu Sayfalı Atama 13' })).toBeVisible()
  const firstSessions = await page.request.get(managed + '?limit=12&offset=0&window=upcoming', { headers })
  const firstSessionPage = await firstSessions.json()
  expect(firstSessions.status()).toBe(200)
  expect(firstSessionPage.items).toHaveLength(12)
  expect(firstSessionPage.items.every((session: { advisor_id: string }) => session.advisor_id === mentor.pager)).toBe(true)
  const upcoming = page.waitForResponse((item) => new URL(item.url()).pathname === managed
    && new URL(item.url()).searchParams.get('offset') === String(firstSessionPage.next_offset))
  await sessions.getByRole('button', { name: 'Sonraki' }).click()
  expect((await (await upcoming).json()).items).toHaveLength(1)
  const all = page.waitForResponse((item) => new URL(item.url()).pathname === managed
    && new URL(item.url()).searchParams.get('window') === 'all')
  await page.getByLabel('Görüşme aralığı').selectOption('all')
  expect(new URL((await all).url()).searchParams.get('offset')).toBe('0')
  await expect(page.getByText('Kurgu geçmiş tekil satır')).toBeVisible()
  console.log('RH020_MENTOR_PAGING assigned=12,1 upcoming=12,1 all_reset=0 own_only=true')
})

test('mentor participant and role boundaries keep project and account data isolated @mentor-read', async ({ page, browser }) => {
  test.setTimeout(65_000)
  const outside = await login(page, fixture, 'mentor-unrelated', '/mentors')
  await page.getByLabel('Görüşme aralığı').selectOption('all')
  await expect(page.getByText('Kurgu planlanmış özel geri bildirim')).toBeVisible()
  await expect(page.getByText('Kurgu iptal edilmiş özel geri bildirim')).toBeVisible()
  expect((await page.request.get(feedback(mentor.main), { headers: outside })).status()).toBe(404)
  const payload = { scheduled_at: '2090-11-15T12:00:00Z' }
  expect((await page.request.post(write(mentor.main), { headers: outside, data: payload })).status()).toBe(403)

  await page.getByRole('button', { name: /Hesap menüsü/ }).click()
  await page.getByRole('button', { name: 'Oturumu kapat' }).click()
  const peer = await login(page, fixture, 'mentor-member', '/mentors/' + mentor.private)
  await expect(page.getByText('Bu sayfada tamamlanmış görüşme bulunmuyor.')).toBeVisible()
  await expect(page.getByText('Kurgu planlanmış özel geri bildirim')).toHaveCount(0)
  await expect(page.getByText('Kurgu iptal edilmiş özel geri bildirim')).toHaveCount(0)
  await page.getByRole('link', { name: 'Mentor Merkezi’ne dön' }).click()
  await page.getByRole('link', { name: 'Kurgu Danışman Projesi' }).click()
  await expect(page.locator('.mentor-feedback')).toHaveText('<b>Kurgu tamamlanmış geri bildirim</b>')
  await expect(page.locator('.mentor-feedback b')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Görüşme planla' })).toHaveCount(0)
  expect((await page.request.post(write(mentor.main), { headers: peer, data: payload })).status()).toBe(403)

  for (const role of ['mentor-unassigned', 'mentor-admin']) {
    const response = await page.request.post('/api/v1/auth/login', { data: fixture.actors[role] })
    expect(response.status()).toBe(200)
    const headers = { Authorization: 'Bearer ' + (await response.json()).access_token }
    expect((await page.request.post(write(mentor.main), { headers, data: payload })).status()).toBe(403)
  }

  const coordinatorContext = await browser.newContext({ baseURL: setting('RH014_BASE_URL') })
  try {
    const officer = await coordinatorContext.newPage()
    const headers = await login(officer, fixture, 'mentor-coordinator', '/mentors')
    await expect(officer.getByRole('heading', { name: 'Danışman #' + mentor.unrelated })).toBeVisible()
    await expect(officer.getByRole('heading', { name: 'Atandığım projeler' })).toHaveCount(0)
    expect((await officer.request.post(write(mentor.main), { headers, data: payload })).status()).toBe(403)
  } finally {
    await coordinatorContext.close()
  }
  console.log('RH020_MENTOR_PRIVACY student=403 coordinator=403 admin=403 unassigned=403 unrelated=403 feedback_unauthorized=404 completed_only=true account_isolated=true plain_text=true')
  await checkLayout(page, 'mentor-feedback', '.mentor-center', 'mentor-feedback-mobile')
  await screenshot(page, 'mentor-feedback-desktop')
})

test('mentor confirmed refresh failure and committed lost response remain distinct @mentor-write', async ({ page }) => {
  const project = mentor.recovery_project
  const who = mentor.recovery
  const path = write(project)
  await login(page, fixture, 'mentor-recovery', '/mentors')
  await selectProject(page, project)
  let writes: Receipt[] = []
  let attempted = 0
  let blockFeedback = false
  await page.route('**' + feedback(project) + '?*', async (route) => {
    if (blockFeedback) await route.fulfill({ status: 503, json: { code: 'unavailable' } })
    else await route.continue()
  })
  await page.route('**' + path, async (route) => {
    attempted++
    const upstream = await route.fetch({ maxRetries: 0 })
    expect(upstream.status()).toBe(201)
    writes.push(await upstream.json() as Receipt)
    if (attempted === 1) {
      blockFeedback = true
      await route.fulfill({ response: upstream })
    } else {
      await route.abort('failed')
    }
  })
  const first = await plan(page, '2090-12-01T10:00')
  await first.getByRole('button', { name: 'Görüşme planla' }).click()
  await expect(page.getByText(saved)).toBeVisible()
  await expect(page.getByText('Sunucu kayıtlarından bazıları yenilenemedi.')).toBeVisible()
  expect(record(writes[0].session_id).audit).toEqual([event(who, project, 'scheduled', 'scheduled', '1')])
  blockFeedback = false
  await page.getByRole('button', { name: 'Sunucu kayıtlarını yeniden kontrol et' }).click()
  await expect(page.getByText('Görüşme ve kaydedilen sürüm sunucu listesinden doğrulandı.')).toBeVisible()
  const second = await plan(page, '2090-12-02T10:00')
  await second.getByRole('button', { name: 'Görüşme planla' }).click()
  await expect(second.getByText(/Görüşme yazımının sonucu doğrulanamadı/)).toBeVisible()
  expect(record(writes[1].session_id).audit).toEqual([event(who, project, 'scheduled', 'scheduled', '1')])
  await second.getByRole('button', { name: 'Sunucu kayıtlarını kontrol et' }).click()
  await expect(second.getByText(/Bu yazımın sonucu hâlâ belirsiz/)).toBeVisible()
  await expect(second.getByRole('button', { name: 'Görüşme planla' })).toBeDisabled()
  await expect(page.getByText(saved)).toHaveCount(0)
  expect(attempted).toBe(2)
  console.log(`RH020_MENTOR_RECOVERY confirmed=201 id=${writes[0].session_id} refresh=503 reread=verified lost_upstream=201 lost_id=${writes[1].session_id} writes=2 audit_each=1 uncertain=true`)
})
