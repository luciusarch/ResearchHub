import { expect, type Page } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

export function setting(name: string) {
  const value = process.env[name]
  if (!value) throw new Error(`Missing isolated acceptance setting ${name}`)
  return value
}

export function readFixture<T>() {
  return JSON.parse(readFileSync(setting('RH014_FIXTURE_FILE'), 'utf8')) as T & {
    actors: Record<string, { email: string; password: string }>
  }
}

export async function login(page: Page, fixture: ReturnType<typeof readFixture>, name: string, path: string) {
  await page.goto(path)
  await expect(page).toHaveURL(/\/login$/)
  const actor = fixture.actors[name]
  await page.getByLabel('E-posta adresi').fill(actor.email)
  await page.getByLabel('Parola', { exact: true }).fill(actor.password)
  const response = page.waitForResponse((item) => new URL(item.url()).pathname === '/api/v1/auth/login')
  await page.getByRole('button', { name: 'Oturum aç' }).click()
  const authenticated = await response
  expect(authenticated.status()).toBe(200)
  await expect(page).toHaveURL((url) => url.pathname === path)
  return { Authorization: 'Bearer ' + (await authenticated.json()).access_token } as Record<string, string>
}

export async function requestWrite(page: Page, path: string, action: () => Promise<unknown>, status: number) {
  const wait = page.waitForResponse((item) => new URL(item.url()).pathname === path && item.request().method() !== 'GET')
  await action()
  const response = await wait
  expect(response.status()).toBe(status)
  return response
}

export function database<T>(sql: string, parameters: Record<string, string> = {}, updateFixture = false): T {
  const project = setting('RH014_PROJECT')
  const databaseName = setting('RH014_DATABASE')
  if (!/^rh014-[0-9a-f]{12}$/.test(project) || databaseName !== `researchhub_seed_rh013_${project.slice(6)}`
    || Object.values(parameters).some((value) => !/^[1-9][0-9]{0,18}$/.test(value))) {
    throw new Error('Unexpected isolated PostgreSQL target')
  }
  const result = spawnSync('docker', ['exec', '-i', `${project}-db-1`, 'psql', '-XqAt', '-v', 'ON_ERROR_STOP=1',
    '-U', 'researchhub', '-d', databaseName,
    ...Object.entries(parameters).flatMap(([key, value]) => ['-v', `${key}=${value}`])], {
    input: `BEGIN${updateFixture ? '' : ' READ ONLY'};\n${sql}\nCOMMIT;\n`, encoding: 'utf8', timeout: 8000,
  })
  if (result.status !== 0) throw new Error('Isolated PostgreSQL assertion failed: ' + (result.stderr ?? '').slice(-600))
  return (result.stdout.trim() ? JSON.parse(result.stdout) : undefined) as T
}

export async function screenshot(page: Page, name: string, prefix = 'rh020') {
  const directory = join(setting('RH014_EVIDENCE_DIR'), 'screenshots')
  mkdirSync(directory, { recursive: true })
  await page.screenshot({ path: join(directory, `${prefix}-${name}.png`), animations: 'disabled' })
}
