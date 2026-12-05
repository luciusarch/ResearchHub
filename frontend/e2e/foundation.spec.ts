import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { readFileSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'

type Actor = { email: string; password: string }

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Error(`Missing browser runtime setting ${name}`)
  return value
}

const fixture: { actors: Record<string, Actor> } = JSON.parse(readFileSync(required('RH014_FIXTURE_FILE'), 'utf8'))
const photos = join(required('RH014_EVIDENCE_DIR'), 'screenshots')
mkdirSync(photos, { recursive: true })

async function shot(page: Page, name: string) {
  await page.screenshot({ path: join(photos, `${name}.png`), animations: 'disabled' })
}

async function scan(page: Page, name: string) {
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  const ids = results.violations.map(({ id }) => id)
  console.log(`RH014_A11Y view=${name} violations=${ids.length} rules=${ids.join(',') || '-'} passes=${results.passes.length} incomplete=${results.incomplete.length} review=${results.incomplete.map(({ id }) => id).join(',') || '-'}`)
  expect(ids).toEqual([])
}

async function signIn(page: Page, actor: Actor, keyboard = false) {
  const email = page.getByLabel('E-posta adresi')
  const password = page.getByLabel('Parola', { exact: true })
  if (keyboard) {
    await page.keyboard.press('Tab')
    await expect(page.getByRole('link', { name: 'Ana içeriğe geç' })).toBeFocused()
    await page.keyboard.press('Tab')
    await expect(email).toBeFocused()
    await email.pressSequentially(actor.email)
    await page.keyboard.press('Tab')
    await expect(password).toBeFocused()
    await password.pressSequentially(actor.password)
  } else {
    await email.fill(actor.email)
    await password.fill(actor.password)
  }
  const [login, me] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith('/api/v1/auth/login')),
    page.waitForResponse((response) => response.url().endsWith('/api/v1/auth/me')),
    keyboard ? password.press('Enter') : page.getByRole('button', { name: 'Oturum aç' }).click(),
  ])
  expect(login.status()).toBe(200)
  expect(me.status()).toBe(200)
  const valid: { display_name: string; roles: string[] } = await me.json()
  expect(await me.headerValue('cache-control')).toBe('no-store')
  return valid
}

async function clientRoute(page: Page, internal: string) {
  await page.evaluate((path) => {
    window.history.pushState({ usr: null, key: 'acceptance', idx: 0 }, '', path)
    window.dispatchEvent(new PopStateEvent('popstate', { state: window.history.state }))
  }, internal)
}

async function browserStorage(page: Page) {
  return page.evaluate(async () => ({
    local: localStorage.length,
    session: sessionStorage.length,
    cookie: document.cookie === '',
    databases: (await indexedDB.databases()).length,
    knownHistory: !JSON.stringify(history.state).includes('eyJ'),
  }))
}

test('keyboard login, scoped desktop shell, logout and refresh use restricted HTTP', async ({ page, browser }) => {
  await page.goto('/dashboard')
  await expect(page).toHaveURL(/\/login$/)
  await shot(page, 'desktop-login')
  await scan(page, 'login-desktop')
  const account = await signIn(page, fixture.actors.student, true)
  expect(account.roles).toContain('student')
  expect(account.roles).not.toContain('admin')
  await expect(page.getByRole('heading', { name: `Hoş geldiniz, ${account.display_name}` })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Yönetim', exact: true })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Projelerim' })).toBeVisible()
  await shot(page, 'desktop-shell')
  await scan(page, 'shell-desktop')
  await expect(browserStorage(page)).resolves.toEqual({ local: 0, session: 0, cookie: true, databases: 0, knownHistory: true })
  expect(await page.context().cookies()).toHaveLength(0)

  await page.getByRole('button', { name: 'Kenar menüsünü daralt' }).click()
  await expect(page.getByRole('link', { name: 'Projelerim' })).toBeVisible()
  await shot(page, 'desktop-collapsed')
  await page.getByRole('button', { name: 'Kenar menüsünü genişlet' }).click()
  await expect(page.getByRole('button', { name: 'Kenar menüsünü daralt' })).toBeVisible()
  await clientRoute(page, '/admin')
  await expect(page.getByRole('heading', { name: 'Erişim kısıtlı' })).toBeVisible()
  await shot(page, 'access-denied')

  await page.getByRole('link', { name: 'Ayarlar', exact: true }).click()
  await page.getByRole('button', { name: 'Kimliği doğrula' }).click()
  await expect(page.getByText('Kimlik doğrulandı.')).toBeVisible()
  await shot(page, 'component-states')
  const menu = page.getByRole('button', { name: /Hesap menüsü/ })
  expect(await menu.getAttribute('aria-label')).toBeNull()
  expect(await menu.getByText(account.display_name).textContent()).toBe(account.display_name)
  await menu.press('Enter')
  await expect(menu).toHaveAttribute('aria-expanded', 'true')
  await page.keyboard.press('Escape')
  await expect(menu).toBeFocused()
  await expect(menu).toHaveAttribute('aria-expanded', 'false')
  await menu.press('Enter')
  await page.locator('#user-disclosure').getByRole('button', { name: 'Oturumu kapat' }).press('Enter')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText(account.display_name)).toHaveCount(0)
  await signIn(page, fixture.actors.student)
  await expect(page).toHaveURL(/\/(settings|dashboard)$/)
  await page.reload()
  await expect(page).toHaveURL(/\/login$/)
  await expect(browserStorage(page)).resolves.toEqual({ local: 0, session: 0, cookie: true, databases: 0, knownHistory: true })
  console.log(`RH014_BROWSER chromium=${browser.version()} login=200 me=200 keyboard=true student_admin=denied logout=true reload=login`)
  console.log('RH014_SECURITY cookies=0 local=0 session=0 indexeddb=0 history_bearer=false')
})

test('current admin identity receives the permitted module shell', async ({ page }) => {
  await page.goto('/admin')
  const account = await signIn(page, fixture.actors.admin)
  expect(account.roles).toContain('admin')
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByRole('link', { name: 'Yönetim', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Yönetim Merkezi' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Hesap özeti' })).toBeVisible()
  console.log('RH014_AUTH admin_me=200 admin_shell=allowed')
})

test('six widths, native focus restoration, navigation and same-origin health', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/login')
  const brandHeight = await page.locator('.login-brand').evaluate((node) => node.getBoundingClientRect().height)
  expect(brandHeight).toBeLessThanOrEqual(128)
  await shot(page, 'mobile-login')
  await scan(page, 'login-mobile')
  await signIn(page, fixture.actors.student)
  await expect(page.getByRole('heading', { name: 'Ana Panel' })).toBeVisible()
  await shot(page, 'mobile-shell')
  for (const width of [360, 390, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 840 })
    const fit = await page.evaluate(() => ({
      inner: window.innerWidth, scroll: document.documentElement.scrollWidth,
      motion: matchMedia('(prefers-reduced-motion: reduce)').matches,
    }))
    expect(fit.scroll).toBeLessThanOrEqual(fit.inner)
    console.log(`RH014_RESPONSIVE width=${width} scroll=${fit.scroll} navigation=${width < 900 ? 'drawer' : 'sidebar'}`)
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  expect(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches)).toBe(true)
  const trigger = page.getByRole('button', { name: 'Gezinme menüsünü aç' })
  await trigger.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Ana gezinme' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Gezinme menüsünü kapat' })).toBeFocused()
  const modal = await dialog.evaluate((node) => node.matches(':modal') && document.body.style.overflow === 'hidden')
  expect(modal).toBe(true)
  await shot(page, 'mobile-drawer')
  await scan(page, 'mobile-drawer')
  await page.keyboard.press('Escape')
  await expect(dialog).not.toBeVisible()
  await expect(trigger).toBeFocused()
  expect(await page.evaluate(() => document.body.style.overflow)).toBe('')
  await trigger.press('Enter')
  await page.mouse.click(385, 90)
  await expect(dialog).not.toBeVisible()
  await trigger.press('Enter')
  await dialog.getByRole('link', { name: 'Ayarlar' }).click()
  await expect(dialog).not.toBeVisible()
  await expect(page.getByRole('heading', { name: 'Ayarlar' })).toBeVisible()
  await trigger.press('Enter')
  await dialog.getByRole('link', { name: 'Sistem durumu' }).click()
  await expect(page).toHaveURL(/\/system-status$/)
  await expect(page.getByText('Bağlı', { exact: true })).toHaveCount(2)
  expect((await page.request.get('/health/ready')).status()).toBe(200)
  console.log('RH014_BROWSER drawer=modal escape=true restore=true backdrop=true route_close=true health_proxy=200 reduced_motion=true compact_login=true')
})

function syntheticAccountActive(actor: Actor, isActive: boolean) {
  const project = required('RH014_PROJECT')
  const database = required('RH014_DATABASE')
  if (!/^rh014-[0-9a-f]{12}$/.test(project) || database !== `researchhub_seed_rh013_${project.slice(6)}`
    || !/^seed-[a-z]+-\d+@researchhub\.example$/.test(actor.email)) throw new Error('Unexpected disposable test target')
  const result = spawnSync('docker', [
    'exec', '-i', `${project}-db-1`, 'psql', '-X', '-tA', '-v', 'ON_ERROR_STOP=1',
    '-U', 'researchhub', '-d', database, '-v', `email=${actor.email}`,
  ], { encoding: 'utf8', input: `UPDATE public.users SET is_active=${isActive} WHERE email=:'email';\n`, timeout: 10_000 })
  if (result.status !== 0 || result.stdout.trim() !== 'UPDATE 1') throw new Error('Could not update isolated synthetic fixture')
}

test('a real backend 401 on current identity clears the private browser session', async ({ page }) => {
  const actor = fixture.actors.outsider
  await page.goto('/settings')
  await signIn(page, actor)
  await expect(page.getByRole('heading', { name: 'Ayarlar' })).toBeVisible()
  syntheticAccountActive(actor, false)
  try {
    const [rejected] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/api/v1/auth/me')),
      page.getByRole('button', { name: 'Kimliği doğrula' }).click(),
    ])
    expect(rejected.status()).toBe(401)
    await expect(page).toHaveURL(/\/login$/)
    await expect(page.getByText('Oturumunuz sona erdi. Yeniden giriş yapın.')).toBeVisible()
    await expect(page.getByText('Authentication required or credentials invalid.')).toHaveCount(0)
    console.log('RH014_SESSION live_inactive_me=401 safe_login_notice=true private_shell=cleared')
  } finally { syntheticAccountActive(actor, true) }
})
