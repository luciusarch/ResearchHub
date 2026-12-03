import { expect, test, type Page } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import type { ApiSchemas } from '../src/api/generated'

type Actor = 'leader' | 'candidate'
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
  team_builder: Record<Actor | 'project', string>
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

function utc(value: string) {
  return value.replace(/\+00:00$/, 'Z').replace(/(\.\d*?[1-9])0+Z$/, '$1Z').replace(/\.0+Z$/, 'Z')
}

function observe(user: string): ConsentState {
  const project = setting('RH014_PROJECT')
  const database = setting('RH014_DATABASE')
  if (!/^rh014-[0-9a-f]{12}$/.test(project) || database !== `researchhub_seed_rh013_${project.slice(6)}`
    || !/^[1-9][0-9]{0,18}$/.test(user)) throw new Error('Unexpected isolated observer target')
  const result = spawnSync('docker', ['exec', '-i', `${project}-db-1`, 'psql', '-X', '-qAt',
    '-v', 'ON_ERROR_STOP=1', '-U', 'researchhub', '-d', database, '-v', `actor=${user}`], {
    input: `
      BEGIN READ ONLY;
      SELECT json_build_object(
        'version', p.consent_version, 'granted', p.consent_granted_at, 'withdrawn', p.consent_withdrawn_at,
        'hours', p.availability_hours::text,
        'events', coalesce((SELECT json_agg(json_build_object(
          'kind', h.event_kind, 'version', h.consent_version, 'at', h.occurred_at) ORDER BY h.id)
          FROM rh_private.recommendation_consent_events h WHERE h.user_id = :'actor'), '[]'::json))
      FROM (SELECT :'actor'::bigint AS user_id) AS actor
      LEFT JOIN public.recommendation_profiles p USING (user_id);
      COMMIT;
    `,
    encoding: 'utf8', timeout: 8_000,
  })
  if (result.status !== 0) throw new Error('Disposable consent observation failed')
  const state = JSON.parse(result.stdout) as ConsentState
  return {
    ...state, granted: state.granted && utc(state.granted), withdrawn: state.withdrawn && utc(state.withdrawn),
    events: state.events.map((event) => ({ ...event, at: utc(event.at) })),
  }
}

async function login(page: Page, actor: Actor, destination: string) {
  await page.goto(destination)
  await expect(page).toHaveURL(/\/login$/)
  const credentials = fixture.actors[`team_builder_${actor}`]
  await page.getByLabel('E-posta adresi').fill(credentials.email)
  await page.getByLabel('Parola', { exact: true }).fill(credentials.password)
  const [response] = await Promise.all([
    page.waitForResponse((item) => new URL(item.url()).pathname === '/api/v1/auth/login'),
    page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  expect(response.status()).toBe(200)
  await expect(page).toHaveURL((url) => url.pathname === destination.split('#')[0])
  return { Authorization: `Bearer ${(await response.json()).access_token}` }
}

async function clickWrite<T>(page: Page, name: string, path: string, data: unknown) {
  const [response] = await Promise.all([
    page.waitForResponse((item) => new URL(item.url()).pathname === path && item.request().method() !== 'GET'),
    page.getByRole('button', { name, exact: true }).click(),
  ])
  expect(response.status()).toBe(200)
  expect(response.request().postDataJSON()).toEqual(data)
  return await response.json() as T
}

test('explicit consent, withdrawal and regrant agree across isolated sessions and private history', async ({ page, browser }) => {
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
      await page.getByRole('checkbox', { name: /sürüm 1/ }).check()
      const result = await clickWrite<ConsentResult>(page, name, consent, { version: 1 })
      expect(result.changed).toBe(true)
      expect(result.profile).toMatchObject({ participating: true, consent_version: 1 })
      await expect(participation(page).getByText('Katılım durumu güncellendi.')).toBeVisible()
      return result.profile
    }

    const untouched = { version: null, granted: null, withdrawn: null, hours: null, events: [] }
    expect(observe(people.candidate)).toEqual(untouched)
    await save('8')
    expect(observe(people.candidate)).toEqual({ ...untouched, hours: '8' })
    await discovery(false)

    const initial = await grant('Rıza ver')
    const grantedAt = utc(initial.consent_granted_at!)
    const granted = observe(people.candidate)
    expect(granted).toEqual({
      version: 1, granted: grantedAt, withdrawn: null, hours: '8',
      events: [{ kind: 'granted', version: 1, at: grantedAt }],
    })
    const duplicate = await page.request.post(consent, { headers: candidateHeaders, data: { version: 1 } })
    expect(duplicate.status()).toBe(200)
    expect(await duplicate.json()).toEqual({ changed: false, profile: initial })
    expect(observe(people.candidate)).toEqual(granted)
    await discovery(true)

    const withdrawn = await clickWrite<ConsentResult>(page, 'Rızayı geri çek', withdrawal, {})
    expect(withdrawn.changed).toBe(true)
    expect(withdrawn.profile.participating).toBe(false)
    await expect(participation(page).getByText('Katılım durumu güncellendi.')).toBeVisible()
    const withdrawnAt = utc(withdrawn.profile.consent_withdrawn_at!)
    const afterWithdrawal = observe(people.candidate)
    expect(afterWithdrawal).toEqual({
      ...granted, withdrawn: withdrawnAt,
      events: [...granted.events, { kind: 'withdrawn', version: 1, at: withdrawnAt }],
    })
    await discovery(false)
    await save('6.125')
    expect(observe(people.candidate)).toEqual({ ...afterWithdrawal, hours: '6.125' })
    await discovery(false)

    const regranted = await grant('Yeniden rıza ver')
    const regrantedAt = utc(regranted.consent_granted_at!)
    const final = observe(people.candidate)
    expect(final).toEqual({
      version: 1, granted: regrantedAt, withdrawn: null, hours: '6.125',
      events: [...afterWithdrawal.events, { kind: 'granted', version: 1, at: regrantedAt }],
    })
    await discovery(true)
    await leader.getByRole('link', { name: 'Öneri katılım ayarları' }).click()
    await expect(hours(leader)).toHaveValue('')
    await expect(leader.getByRole('button', { name: 'Rıza ver', exact: true })).toBeDisabled()
    await expect(hours(page)).toHaveValue('6.125')
    expect(observe(people.leader)).toEqual(untouched)

    const screenshots = join(setting('RH014_EVIDENCE_DIR'), 'screenshots')
    mkdirSync(screenshots, { recursive: true })
    await page.locator('#recommendation-participation').screenshot({
      path: join(screenshots, 'rh019-consent-regranted.png'), animations: 'disabled',
    })
    console.log('RH019_CONSENT preferences_only=false version=1 duplicate=noop withdrawn=excluded '
      + 'post_withdrawal_edit=excluded regrant=eligible events=granted,withdrawn,granted atomic=true sessions=isolated')
  } finally {
    await leaderContext.close()
  }
})
