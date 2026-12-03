import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import type { ApiSchemas } from '../src/api/generated'

type Actor = 'leader' | 'candidate' | 'scorer'
type Profile = ApiSchemas['Profile']
type ConsentResult = ApiSchemas['ConsentResult']
type ConsentState = {
  version: number | null
  granted: string | null
  withdrawn: string | null
  hours: string | null
  events: { kind: 'granted' | 'withdrawn'; version: number; at: string }[]
}

function setting(key: string) {
  const value = process.env[key]
  if (!value) throw new Error(`Missing isolated browser setting ${key}`)
  return value
}

const fixture: {
  actors: Record<string, { email: string; password: string }>
  team_builder: Record<Actor | 'project' | 'scored', string>
} = JSON.parse(readFileSync(setting('RH014_FIXTURE_FILE'), 'utf8'))
const people = fixture.team_builder
const projectPage = `/team-builder/${people.project}`
const rankings = `/api/v1/projects/${people.project}/recommendations`
const settingsPage = '/settings#recommendation-participation'
const preferences = '/api/v1/team-builder/preferences'
const consent = '/api/v1/team-builder/consent'
const withdrawal = '/api/v1/team-builder/withdrawal'
const hours = (page: Page) => page.getByLabel('Haftalık uygunluk (saat)')
const participation = (page: Page) => page.locator('#recommendation-participation')
const widths = [360, 390, 768, 1024, 1280, 1440]
const accessibilityTags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

async function layout(page: Page, view: 'consent' | 'ranking', scope: string) {
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    console.log(`RH019_RESPONSIVE view=${view} width=${width} scroll=${width}`)
    if (width === 360 || width === 1440) {
      const scan = await new AxeBuilder({ page }).include(scope).withTags(accessibilityTags).analyze()
      expect(scan.violations.map(({ id }) => id)).toEqual([])
      expect(scan.passes.length).toBeGreaterThan(0)
      const review = scan.incomplete.map(({ id }) => id).sort().join(',') || '-'
      console.log(`RH019_A11Y view=${view} width=${width} violations=0 passes=${scan.passes.length} incomplete=${scan.incomplete.length} review=${review}`)
    }
  }
}

function evidencePath(name: string) {
  const screenshots = join(setting('RH014_EVIDENCE_DIR'), 'screenshots')
  mkdirSync(screenshots, { recursive: true })
  return join(screenshots, `rh019-${name}.png`)
}

function utc(value: string) {
  return value.replace(/\+00:00$/, 'Z').replace(/(\.\d*?[1-9])0+Z$/, '$1Z').replace(/\.0+Z$/, 'Z')
}

function observe<T>(sql: string, params: Record<string, string>): T {
  const project = setting('RH014_PROJECT')
  const database = setting('RH014_DATABASE')
  if (!/^rh014-[0-9a-f]{12}$/.test(project) || database !== `researchhub_seed_rh013_${project.slice(6)}`
    || Object.values(params).some((value) => !/^[1-9][0-9]{0,18}$/.test(value))) throw new Error('Unexpected isolated observer target')
  const result = spawnSync('docker', ['exec', '-i', `${project}-db-1`, 'psql', '-X', '-qAt',
    '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', database,
    ...Object.entries(params).flatMap(([key, value]) => ['-v', `${key}=${value}`])], {
    input: `BEGIN READ ONLY;\n${sql}\nCOMMIT;\n`,
    encoding: 'utf8', timeout: 8_000,
  })
  if (result.status !== 0) throw new Error('Disposable recommendation observation failed')
  return JSON.parse(result.stdout) as T
}

function consentState(user: string): ConsentState {
  const state = observe<ConsentState>(`
      SELECT json_build_object(
        'version', p.consent_version, 'granted', p.consent_granted_at, 'withdrawn', p.consent_withdrawn_at,
        'hours', p.availability_hours::text,
        'events', coalesce((SELECT json_agg(json_build_object(
          'kind', h.event_kind, 'version', h.consent_version, 'at', h.occurred_at) ORDER BY h.id)
          FROM rh_private.recommendation_consent_events h WHERE h.user_id = :'actor'), '[]'::json))
      FROM (SELECT :'actor'::bigint AS user_id) AS actor
      LEFT JOIN public.recommendation_profiles p USING (user_id);
  `, { actor: user })
  return {
    ...state, granted: state.granted && utc(state.granted), withdrawn: state.withdrawn && utc(state.withdrawn),
    events: state.events.map((event) => ({ ...event, at: utc(event.at) })),
  }
}

async function signIn(page: Page, actor: Actor) {
  await expect(page).toHaveURL(/\/login$/)
  const credentials = fixture.actors[`team_builder_${actor}`]
  await page.getByLabel('E-posta adresi').fill(credentials.email)
  await page.getByLabel('Parola', { exact: true }).fill(credentials.password)
  const [response] = await Promise.all([
    page.waitForResponse((item) => new URL(item.url()).pathname === '/api/v1/auth/login'),
    page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  expect(response.status()).toBe(200)
  return { Authorization: `Bearer ${(await response.json()).access_token}` }
}

async function login(page: Page, actor: Actor, destination: string) {
  await page.goto(destination)
  const headers = await signIn(page, actor)
  await expect(page).toHaveURL((url) => url.pathname === destination.split('#')[0])
  return headers
}

async function clickWrite<T>(page: Page, name: string, path: string, data: unknown, keyboard = false) {
  const button = page.getByRole('button', { name, exact: true })
  const [response] = await Promise.all([
    page.waitForResponse((item) => new URL(item.url()).pathname === path && item.request().method() !== 'GET'),
    keyboard ? button.press('Enter') : button.click(),
  ])
  expect(response.status()).toBe(200)
  expect(response.request().postDataJSON()).toEqual(data)
  return await response.json() as T
}

test('explicit consent, withdrawal and regrant agree across isolated sessions and private history', async ({ page, browser }) => {
  test.setTimeout(65_000)
  const candidateHeaders = await login(page, 'candidate', settingsPage)
  const leaderContext = await browser.newContext({ baseURL: setting('RH014_BASE_URL') })
  try {
    const leader = await leaderContext.newPage()
    await login(leader, 'leader', projectPage)
    const candidateHeading = leader.getByRole('heading', { name: `Ekin Say (Kurgu) · #${people.candidate}` })
    const empty = leader.getByText('Önerilere katılan uygun aday bulunamadı.', { exact: true })

    async function discovery(eligible: boolean) {
      await leader.getByRole('link', { name: 'Proje seçimine dön' }).click()
      const [response] = await Promise.all([
        leader.waitForResponse((item) => new URL(item.url()).pathname === rankings),
        leader.getByRole('link', { name: 'Kurgu Ekip Önerisi', exact: true }).click(),
      ])
      expect(response.status()).toBe(200)
      const payload = await response.json() as { items: ApiSchemas['Candidate'][] }
      expect(payload.items.map((item) => item.user_id)).toEqual(eligible ? [people.candidate] : [])
      await expect(eligible ? candidateHeading : empty).toBeVisible()
    }

    async function save(value: string) {
      await hours(page).fill(value)
      const profile = await clickWrite<Profile>(page, 'Tercihleri kaydet', preferences,
        { availability_hours: value, interest_category: null, experience_count: null })
      expect(profile.participating).toBe(false)
      await expect(participation(page).getByText('Tercihler kaydedildi.')).toBeVisible()
    }

    async function grant(name: string) {
      await expect(page.getByRole('button', { name, exact: true })).toBeDisabled()
      const checkbox = page.getByRole('checkbox', { name: /sürüm 1/ })
      await page.getByRole('button', { name: 'Tercihleri kaydet' }).focus()
      await page.keyboard.press('Tab')
      await expect(checkbox).toBeFocused()
      await page.keyboard.press('Space')
      await expect(checkbox).toBeChecked()
      await page.keyboard.press('Tab')
      await expect(page.getByRole('button', { name, exact: true })).toBeFocused()
      const result = await clickWrite<ConsentResult>(page, name, consent, { version: 1 }, true)
      expect(result.changed).toBe(true)
      expect(result.profile).toMatchObject({ participating: true, consent_version: 1 })
      await expect(participation(page).getByText('Katılım durumu güncellendi.')).toBeVisible()
      return result.profile
    }

    const untouched = { version: null, granted: null, withdrawn: null, hours: null, events: [] }
    expect(consentState(people.candidate)).toEqual(untouched)
    await save('8')
    expect(consentState(people.candidate)).toEqual({ ...untouched, hours: '8' })
    await discovery(false)

    const initial = await grant('Rıza ver')
    const grantedAt = utc(initial.consent_granted_at!)
    const granted = consentState(people.candidate)
    expect(granted).toEqual({
      version: 1, granted: grantedAt, withdrawn: null, hours: '8',
      events: [{ kind: 'granted', version: 1, at: grantedAt }],
    })
    const duplicate = await page.request.post(consent, { headers: candidateHeaders, data: { version: 1 } })
    expect(duplicate.status()).toBe(200)
    expect(await duplicate.json()).toEqual({ changed: false, profile: initial })
    expect(consentState(people.candidate)).toEqual(granted)
    await discovery(true)

    const withdrawn = await clickWrite<ConsentResult>(page, 'Rızayı geri çek', withdrawal, {})
    expect(withdrawn.changed).toBe(true)
    expect(withdrawn.profile.participating).toBe(false)
    await expect(participation(page).getByText('Katılım durumu güncellendi.')).toBeVisible()
    const withdrawnAt = utc(withdrawn.profile.consent_withdrawn_at!)
    const afterWithdrawal = consentState(people.candidate)
    expect(afterWithdrawal).toEqual({
      ...granted, withdrawn: withdrawnAt,
      events: [...granted.events, { kind: 'withdrawn', version: 1, at: withdrawnAt }],
    })
    await discovery(false)
    await save('6.125')
    expect(consentState(people.candidate)).toEqual({ ...afterWithdrawal, hours: '6.125' })
    await discovery(false)

    const regranted = await grant('Yeniden rıza ver')
    const regrantedAt = utc(regranted.consent_granted_at!)
    const final = consentState(people.candidate)
    expect(final).toEqual({
      version: 1, granted: regrantedAt, withdrawn: null, hours: '6.125',
      events: [...afterWithdrawal.events, { kind: 'granted', version: 1, at: regrantedAt }],
    })
    await discovery(true)
    await leader.getByRole('link', { name: 'Öneri katılım ayarları' }).click()
    await expect(hours(leader)).toHaveValue('')
    await expect(leader.getByRole('button', { name: 'Rıza ver', exact: true })).toBeDisabled()
    await expect(hours(page)).toHaveValue('6.125')
    expect(consentState(people.leader)).toEqual(untouched)

    await layout(page, 'consent', '#recommendation-participation')
    await participation(page).screenshot({ path: evidencePath('consent-regranted'), animations: 'disabled' })
    console.log('RH019_KEYBOARD consent=tab,space,tab,enter')
    console.log('RH019_CONSENT preferences_only=false version=1 duplicate=noop withdrawn=excluded '
      + 'post_withdrawal_edit=excluded regrant=eligible events=granted,withdrawn,granted atomic=true sessions=isolated')
  } finally {
    await leaderContext.close()
  }
})

test('SQL, HTTP and UI agree on recommendations and membership remains a separate decision', async ({ page }) => {
  test.setTimeout(65_000)
  const scorePage = `/team-builder/${people.scored}`
  const scoredProject = `/api/v1/projects/${people.scored}`
  const ranked = `${scoredProject}/recommendations`
  const leader = await login(page, 'leader', scorePage)
  const scorerLogin = await page.request.post('/api/v1/auth/login', { data: fixture.actors.team_builder_scorer })
  expect(scorerLogin.status()).toBe(200)
  const scorer = { Authorization: `Bearer ${(await scorerLogin.json()).access_token}` }
  const request = page.request
  const candidateName = `Selin Irmak (Kurgu) · #${people.scorer}`
  const candidateHeading = page.getByRole('heading', { name: candidateName })
  const target = `${ranked}/${people.scorer}`

  async function readRank(limit: number) {
    const response = await request.get(ranked, { headers: leader, params: { limit } })
    expect(response.status()).toBe(200)
    expect(response.headers()['cache-control']).toBe('private, no-store')
    return (await response.json()).items as ApiSchemas['Candidate'][]
  }

  async function openRank() {
    await page.getByRole('link', { name: 'Proje seçimine dön' }).click()
    await page.getByRole('link', { name: 'Kurgu Beceri Eşleştirmesi' }).click()
    await expect(page.getByRole('heading', { name: 'Aday önerileri' })).toBeVisible()
  }

  const saved = await request.patch(preferences, { headers: scorer, data: {
    availability_hours: '8', interest_category: 'Computing', experience_count: 3,
  } })
  expect(saved.status()).toBe(200)
  expect((await saved.json()).participating).toBe(false)
  expect((await readRank(50)).map((item) => item.user_id)).not.toContain(people.scorer)
  const grant = await request.post(consent, { headers: scorer, data: { version: 1 } })
  expect(grant.status()).toBe(200)
  expect((await grant.json()).changed).toBe(true)

  const score = observe<{
    total_score: string; coverage_score: string; availability_score: string; interest_score: string
    experience_score: string; total_gap: string; covered_slots: string; matched_skills: ApiSchemas['MatchedSkill'][]
  }>(`
    SET LOCAL ROLE rh_app;
    SELECT set_config('researchhub.actor_id', :'actor', true) AS actor \\gset
    SELECT json_build_object('total_score', total_score::text, 'coverage_score', coverage_score::text,
      'availability_score', availability_score::text, 'interest_score', interest_score::text,
      'experience_score', experience_score::text, 'total_gap', total_gap::text, 'covered_slots', covered_slots::text,
      'matched_skills', matched_skills)
    FROM public.fn_calculate_team_compatibility(:'project', :'candidate');
  `, { actor: people.leader, project: people.scored, candidate: people.scorer })
  const { total_score, ...explanation } = score
  expect(score).toMatchObject({
    total_score: '78.25', coverage_score: '41.25', availability_score: '16.00',
    interest_score: '15.00', experience_score: '6.00', total_gap: '4', covered_slots: '3',
  })
  expect(explanation.matched_skills.map(({ gap }) => gap)).toEqual([2, 1, 1])
  const expected = { user_id: people.scorer, display_name: 'Selin Irmak (Kurgu)', total_score, explanation }
  expect(await readRank(1)).toEqual([expected])
  const direct = await request.get(target, { headers: leader })
  expect(direct.status()).toBe(200)
  expect(await direct.json()).toEqual(expected)
  for (const limit of [0, 51]) {
    expect((await request.get(ranked, { headers: leader, params: { limit } })).status()).toBe(422)
  }
  expect((await request.get(ranked, { headers: scorer })).status()).toBe(404)
  expect((await request.get(ranked)).status()).toBe(401)

  const context = await request.get(`${scoredProject}/recommendation-context`, { headers: leader })
  expect(context.status()).toBe(200)
  expect(await context.json()).toMatchObject({
    project_id: people.scored, capacity: 6, active_members: 1, remaining_capacity: 5,
    total_gap: explanation.total_gap,
    required_skills: explanation.matched_skills.map((skill) => ({
      ...skill, required_proficiency: 3, required_members: skill.gap, qualified_active_members: '0',
    })),
  })
  await openRank()
  await expect(candidateHeading).toBeVisible()
  const candidate = candidateHeading.locator('..')
  for (const value of [total_score, '41.25', '16.00', '15.00', '6.00']) {
    await expect(candidate.getByText(value, { exact: true })).toBeVisible()
  }
  await expect(candidate).not.toContainText(fixture.actors.team_builder_scorer.email)
  await expect(candidate).not.toContainText('Computing')
  await expect(page.getByText(/Elle üye ekleme işlemi, öneri rızasının hâlâ geçerli olup olmadığını denetlemez/))
    .toBeVisible()

  await layout(page, 'ranking', '.team-builder')
  const wide = await page.screenshot({ animations: 'disabled', fullPage: true })
  await page.setViewportSize({ width: 360, height: 900 })
  const narrow = await page.screenshot({ animations: 'disabled', fullPage: true })
  await page.setViewportSize({ width: 1440, height: 900 })

  const handoff = page.getByRole('link', { name: 'Proje ekibine git ve üyeliği elle değerlendir' })
  await handoff.focus()
  await expect(handoff).toBeFocused()
  await handoff.press('Enter')
  await expect(page).toHaveURL(new RegExp(`/projects/${people.scored}$`))
  const memberId = page.getByLabel('Öğrenci kullanıcı kimliği')
  await expect(memberId).toHaveValue('')
  const withdrawn = await request.post(withdrawal, { headers: scorer, data: {} })
  expect(withdrawn.status()).toBe(200)
  expect((await withdrawn.json()).profile.participating).toBe(false)
  expect((await readRank(50)).map((item) => item.user_id)).not.toContain(people.scorer)
  expect((await request.get(target, { headers: leader })).status()).toBe(404)
  await memberId.fill(people.scorer)
  await page.getByRole('button', { name: 'Üyeliğe hazırlan' }).click()
  await expect(page.getByRole('heading', { name: 'Üye eklemeyi onayla' })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Üyeyi ekle' })).toBeFocused()
  const member = await clickWrite<ApiSchemas['MemberAdded']>(page, 'Üyeyi ekle', `${scoredProject}/members`,
    { candidate_id: people.scorer }, true)
  expect(member.member_user_id).toBe(people.scorer)
  await expect(page.getByText(/Üyelik işlemi kaydedildi/)).toBeVisible()
  const membership = observe(`
    SELECT json_build_object('role', m.member_role, 'audit', (
      SELECT count(*) FROM public.audit_logs a
      WHERE a.actor_id=:'actor' AND a.entity_id=:'project' AND a.entity_type='project'
        AND a.action='member_added' AND a.occurred_at=m.joined_at
        AND a.new_data->>'member_user_id'=m.user_id::text
    )) FROM public.project_members m
    WHERE m.user_id=:'candidate' AND m.project_id=:'project' AND m.ended_at IS NULL;
  `, { actor: people.leader, project: people.scored, candidate: people.scorer })
  expect(membership).toEqual({ role: 'member', audit: 1 })
  const regrant = await request.post(consent, { headers: scorer, data: { version: 1 } })
  expect(regrant.status()).toBe(200)
  expect((await regrant.json()).profile.participating).toBe(true)
  expect((await readRank(50)).map((item) => item.user_id)).not.toContain(people.scorer)

  await page.goBack()
  await expect(page).toHaveURL(new RegExp(`${scorePage}$`))
  await expect(page.getByRole('heading', { name: 'Aday önerileri' })).toBeVisible()
  await expect(candidateHeading).toHaveCount(0)
  await page.getByRole('button', { name: /Hesap menüsü/ }).click()
  await page.getByRole('button', { name: 'Oturumu kapat' }).click()
  await signIn(page, 'scorer')
  await expect(page.getByRole('button', { name: /Hesap menüsü/ })).toContainText('Selin Irmak (Kurgu)')
  await page.evaluate((path) => {
    window.history.pushState({}, '', path)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, scorePage)
  await expect(page.getByText('Proje dolu, etkin değil veya bu oturumda kullanılamıyor.')).toBeVisible()
  await expect(candidateHeading).toHaveCount(0)
  await expect(page.getByText('78.25', { exact: true })).toHaveCount(0)
  writeFileSync(evidencePath('ranking-desktop'), wide)
  writeFileSync(evidencePath('ranking-mobile'), narrow)
  console.log('RH019_KEYBOARD handoff=enter confirm=tab,enter')
  console.log('RH019_RECOMMENDATION sql_http_ui=78.25 parts=41.25,16.00,15.00,6.00 scope=404 '
    + 'limits=1,50 invalid=422 withdrawn=excluded manual_membership=200 audit=1 member=excluded cache=isolated')
})
