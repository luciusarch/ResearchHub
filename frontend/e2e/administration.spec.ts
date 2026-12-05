import { randomBytes } from 'node:crypto'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'
import { checkLayout } from './rh020-layout'
import { database, login, readFixture, requestWrite, screenshot } from './rh020-support'

const fixture = readFixture<{ administration: Record<'admin' | 'subject' | 'status' | 'other', string> }>()
const f = fixture.administration
const base = '/api/v1/admin'
const user = (id: string) => base + '/users/' + id
const choose = (page: Page, title: string) => page.getByRole('navigation', { name: 'Yönetim bölümleri' })
  .getByRole('button', { name: title }).press('Enter')
const entry = (page: Page, slug: string, route = '/admin') => login(page, fixture, 'admin-' + slug, route)

async function signIn(request: APIRequestContext, slug: string, code = 200, password?: string): Promise<Record<string, string>> {
  const data = fixture.actors['admin-' + slug]
  const response = await request.post('/api/v1/auth/login', { data: { ...data, password: password ?? data.password } })
  expect(response.status()).toBe(code)
  return code === 200 ? { Authorization: 'Bearer ' + (await response.json()).access_token } : {}
}

async function findUser(page: Page, id: string, slug: string) {
  await choose(page, 'Kullanıcılar')
  await page.getByLabel('Kullanıcı kimliği').fill(id)
  await page.getByRole('button', { name: 'Kullanıcı ara' }).press('Enter')
  await page.getByRole('button', { name: 'Kurgu RH-020 admin-' + slug }).press('Enter')
  await expect(page.getByRole('heading', { name: 'Kurgu RH-020 admin-' + slug })).toBeVisible()
}

function stored(id: string) {
  return database<{ roles: string[]; active: boolean; audit: string[] }>(`
    SELECT json_build_object('active',u.is_active,
      'roles',ARRAY(SELECT r.code FROM user_roles ur JOIN roles r ON r.id=ur.role_id WHERE ur.user_id=u.id ORDER BY r.code),
      'audit',ARRAY(SELECT a.action FROM audit_logs a WHERE a.entity_type='user' AND a.entity_id=u.id ORDER BY a.id))
    FROM users u WHERE u.id=:'id';
  `, { id })
}

async function confirm(page: Page, endpoint: string, label: string) {
  const trigger = page.getByRole('button', { name: label, exact: true })
  await trigger.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Yönetim işlemini onayla' })
  await expect(dialog).toBeVisible()
  await requestWrite(page, endpoint, () => dialog.getByRole('button', { name: 'Onayla' }).press('Enter'), 200)
  await expect(page.getByRole('status').filter({ hasText: 'Değişiklik kaydedildi ve doğrulandı.' })).toBeVisible()
  await expect(dialog).toBeHidden()
}

test('administration native role assignment reloads the account and audit @admin-commands', async ({ page }) => {
  await page.setViewportSize({width: 1440, height: 900})
  await entry(page, 'owner')
  await findUser(page, f.subject, 'subject')
  await page.getByLabel('Uygulama rolü').selectOption('auditor')
  await confirm(page, user(f.subject) + '/roles', 'Rol ata')
  expect(stored(f.subject)).toEqual({ active: true, roles: ['auditor', 'student'], audit: ['user_role_assigned'] })
  await expect(page.locator('section > p').filter({ hasText: /^Roller Denetçi/ })).toBeVisible()
  await screenshot(page, 'users-desktop', 'rh023')
  console.log('RH023_ROLE assigned=200 database=true audit=1 reread=true')
})

test('administration existing token loses revoked admin access @admin-commands', async ({ page }) => {
  const auth = await entry(page, 'owner')
  const endpoint = user(f.other) + '/roles'
  const role = { role: 'admin', assigned: true }
  expect((await page.request.post(endpoint, { headers: auth, data: role })).status()).toBe(200)
  const target = await signIn(page.request, 'other')
  expect((await page.request.get(base + '/summary', { headers: target })).status()).toBe(200)
  await findUser(page, f.other, 'other')
  await page.getByLabel('Uygulama rolü').selectOption('admin')
  await confirm(page, endpoint, 'Rolü kaldır')
  expect((await page.request.get(base + '/summary', { headers: target })).status()).toBe(403)
  expect(stored(f.other).audit).toEqual(['user_role_assigned','user_role_revoked'])
  console.log('RH023_REVOKE before=200 after=403 existing_token=true audit=1')
})

test('administration account state disables login and restores access under the stateless policy @admin-commands', async ({ page }) => {
  await entry(page, 'owner')
  const target = await signIn(page.request, 'status')
  await findUser(page, f.status, 'status')
  await confirm(page, user(f.status) + '/status', 'Hesabı devre dışı bırak')
  expect(stored(f.status).active).toBe(false)
  expect((await page.request.get('/api/v1/auth/me', { headers: target })).status()).toBe(401)
  await signIn(page.request, 'status', 401)
  await confirm(page, user(f.status) + '/status', 'Hesabı etkinleştir')
  expect((await page.request.get('/api/v1/auth/me', { headers: target })).status()).toBe(200)
  expect(stored(f.status).audit).toEqual(['user_account_status_changed','user_account_status_changed'])
  console.log('RH023_STATUS inactive_login=401 inactive_token=401 restored_token=200 audit=2')
})

test('administration direct navigation and command deny the student @admin-security', async ({ page }) => {
  const headers = await entry(page, 'status', '/dashboard')
  await page.evaluate(() => {
    history.pushState(history.state, '', '/admin')
    dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
  })
  await expect(page.getByRole('heading', { name: 'Erişim kısıtlı' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Yönetim', exact: true })).toHaveCount(0)
  expect((await page.request.get(base + '/users', { headers })).status()).toBe(403)
  expect((await page.request.post(user(f.status) + '/roles', { headers, data: { role: 'admin', assigned: true } })).status()).toBe(403)
  console.log('RH023_SCOPE student_get=403 student_write=403 navigation=hidden direct=denied')
})

test('administration self guard, recovery, accessibility and credential rotation @admin-security', async ({ page }) => {
  await page.setViewportSize({width: 1440, height: 900})
  const headers = await entry(page, 'owner')
  expect((await page.request.post(user(f.admin) + '/roles', {
    headers, data: { role: 'admin', assigned: false },
  })).status()).toBe(409)
  await page.route('**/api/v1/admin/users?**', (route) => route.fulfill({status: 503, json: {code: 'database_unavailable'}}))
  await choose(page, 'Kullanıcılar')
  const retry = page.getByRole('button', { name: 'Tekrar dene' })
  await expect(retry).toBeVisible()
  await page.unroute('**/api/v1/admin/users?**')
  await retry.press('Enter')
  await expect(page.getByRole('table', { name: 'Sınırlı hesap bilgileri' })).toBeVisible()
  await checkLayout(page, 'users', '.admin-surface', 'users-mobile', 'RH023')
  await choose(page, 'Roller ve izinler')
  await expect(page.getByText('coordinator', { exact: true })).toBeVisible()
  await checkLayout(page, 'roles', '.admin-surface', 'roles-mobile', 'RH023')
  await choose(page, 'Denetim kayıtları')
  await expect(page.getByRole('table', { name: 'Olay metadata’sı' })).toBeVisible()
  await checkLayout(page, 'audit', '.admin-surface', 'audit-mobile', 'RH023')
  await page.getByRole('link', { name: 'Ayarlar' }).click()
  const actor = fixture.actors['admin-owner']
  const replacement = randomBytes(26).toString('base64url')
  await page.getByLabel('Hesap e-postası').fill(actor.email)
  await page.getByLabel('Mevcut parola').fill(actor.password)
  await page.getByLabel('Yeni parola').fill(replacement)
  await requestWrite(page, '/api/v1/me/password', () => page.getByRole('button', { name: 'Parolayı değiştir' }).press('Enter'), 200)
  await expect(page.getByText('Parolanız güncellendi.')).toBeVisible()
  await signIn(page.request, 'owner', 401)
  await signIn(page.request, 'owner', 200, replacement)
  expect(stored(f.admin).audit).toEqual(['password_changed'])
  console.log('RH023_RECOVERY self=409 injected=503 recovered=200 password_old=401 password_new=200 password_audit=1')
})
