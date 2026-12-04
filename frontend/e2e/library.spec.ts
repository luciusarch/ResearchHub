import { expect, test, type Page } from '@playwright/test'
import { checkLayout } from './rh020-layout'
import { database, login, readFixture, requestWrite, screenshot, setting } from './rh020-support'

type Library = Record<'first' | 'other' | 'locked' | 'editing' | 'loss' | 'original' | 'leader' | 'member', string>
type Ack = { resource_id: string; edit_version: string }
type Entry = { id: string; created_by: string; project_id: string; title: string; doi: string | null; url: string | null;
  notes: string | null; edit_version: string; audit: { action: string; actor: string; entity: string; old: null; fields: Record<string, string> }[] }

const fixture = readFixture<{ library: Library }>()
const library = fixture.library
const writePath = (project: string) => `/api/v1/projects/${project}/resources`
const readPath = (project: string) => `/api/v1/projects/${project}/library-resources`
const pagePath = (project: string) => '/library/' + project

function rows(project: string, resource: string) {
  return database<Entry>(`
    SELECT json_build_object(
      'id', r.id::text, 'created_by', r.created_by::text, 'project_id', r.project_id::text, 'title', r.title,
      'doi', r.doi, 'url', r.url, 'notes', r.notes, 'edit_version', r.edit_version::text,
      'audit', coalesce((SELECT json_agg(json_build_object('action', a.action, 'actor', a.actor_id::text,
        'entity', a.entity_type, 'old', a.old_data, 'fields',
        (SELECT json_object_agg(key,value) FROM jsonb_each_text(a.new_data))) ORDER BY a.id)
        FROM public.audit_logs a WHERE a.entity_type='research_resource' AND a.entity_id=r.id), '[]'::json))
    FROM public.research_resources r WHERE r.project_id=:'project' AND r.id=:'resource';
  `, { project, resource })
}

function event(action: 'created' | 'edited', project: string, version: string) {
  return { action: 'research_resource_' + action, actor: library.leader, entity: 'research_resource',
    old: null, fields: { project_id: project, edit_version: version } }
}

async function create(page: Page, project: string, fields: { title: string; doi?: string; url?: string; notes?: string }, status = 201) {
  await page.getByRole('button', { name: 'Kaynak ekle' }).click()
  const dialog = page.getByRole('dialog', { name: 'Kaynak ekle' })
  await dialog.getByLabel('Başlık').fill(fields.title)
  if (fields.doi) await dialog.getByLabel('DOI').fill(fields.doi)
  if (fields.url) await dialog.getByLabel('Kaynak bağlantısı').fill(fields.url)
  if (fields.notes) await dialog.getByLabel('Notlar').fill(fields.notes)
  const response = await requestWrite(page, writePath(project), () => dialog.getByRole('button', { name: 'Kaydet' }).click(), status)
  if (status === 409) {
    await expect(dialog.getByText(/aynı DOI/)).toBeVisible()
    await expect(dialog.getByLabel('Başlık')).toHaveValue(fields.title)
    await dialog.getByRole('button', { name: 'Vazgeç' }).click()
    return undefined
  }
  const ack = await response.json() as Ack
  expect(BigInt(ack.resource_id)).toBeGreaterThan(2n ** 53n)
  expect(ack.edit_version).toBe('1')
  await expect(dialog).toBeHidden()
  const record = rows(project, ack.resource_id)
  expect(record).toMatchObject({
    title: fields.title, doi: fields.doi ?? null, url: fields.url ?? null, notes: fields.notes ?? null,
    created_by: library.leader, edit_version: ack.edit_version, audit: [event('created', project, '1')],
  })
  console.log(`RH020_RESOURCE action=create status=201 id=${ack.resource_id} version=1 audit=1 read_db=true`)
  return ack
}

test('library discovery, server paging, locators and committed creation agree', async ({ page }) => {
  test.setTimeout(70_000)
  const headers = await login(page, fixture, 'library-leader', '/library')
  await expect(page.getByRole('link', { name: 'Kurgu Gizli Kütüphane' })).toHaveCount(0)
  const initial = page.waitForResponse((item) => new URL(item.url()).pathname === readPath(library.first))
  await page.getByRole('link', { name: 'Kurgu Kütüphane Atlası' }).click()
  const first = await (await initial).json()
  expect(first.items).toHaveLength(12)
  expect(first.next_offset).toBe(12)
  expect(first.has_more).toBe(true)
  await expect(page.getByText('Bu sayfada 12 kaynak')).toBeVisible()
  const next = page.waitForResponse((item) => new URL(item.url()).searchParams.get('offset') === String(first.next_offset)
    && new URL(item.url()).pathname === readPath(library.first))
  await page.getByRole('button', { name: 'Sonraki' }).click()
  const second = await (await next).json()
  expect(second.items.map((row: { title: string }) => row.title)).toEqual(['Kurgu dizin kaynağı 13'])
  expect(second.has_more).toBe(false)
  await expect(page.getByText('Bu sayfada 1 kaynak')).toBeVisible()
  await expect(page.getByText('Gösterilen kaynaklar').locator('..').locator('dd')).toHaveText('1')

  const search = page.waitForResponse((item) => new URL(item.url()).searchParams.get('q') === 'rh020-index-01')
  await page.getByRole('searchbox', { name: 'Başlık veya DOI ara' }).fill('rh020-index-01')
  await page.getByRole('button', { name: 'Ara', exact: true }).click()
  expect((await (await search).json()).items).toHaveLength(1)
  await expect(page.getByRole('heading', { name: 'Kurgu dizin kaynağı 01' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Kurgu dizin kaynağı 13' })).toHaveCount(0)
  await page.getByRole('searchbox', { name: 'Başlık veya DOI ara' }).fill('')
  await page.getByRole('button', { name: 'Ara', exact: true }).click()

  const original = ' 10.1234/RH020-Atlas '
  await create(page, library.first, { title: 'Kurgu DOI kaynağı', doi: original })
  await create(page, library.first, { title: 'Kurgu birleşik kaynak', doi: '10.1234/rh020-both', url: 'https://example.invalid/both' })
  await create(page, library.first, { title: 'Kurgu bağlantı kaynağı A', url: 'https://example.invalid/a' })
  await create(page, library.first, { title: 'Kurgu bağlantı kaynağı B', url: 'https://example.invalid/b' })
  await create(page, library.first, { title: 'Kurgu çakışma', doi: original.trim().toLowerCase() }, 409)

  const bad = await page.request.post(writePath(library.first), { headers, data: { title: 'Kurgu konumsuz kaynak' } })
  expect(bad.status()).toBe(400)
  await page.getByRole('button', { name: 'Kaynak ekle' }).click()
  const form = page.getByRole('dialog', { name: 'Kaynak ekle' })
  await form.getByLabel('Başlık').fill('Kurgu güvensiz kaynak')
  await form.getByLabel('Kaynak bağlantısı').fill('javascript:alert(1)')
  await form.getByRole('button', { name: 'Kaydet' }).click()
  await expect(form.locator('#resource-url-error')).toBeVisible()
  await form.getByRole('button', { name: 'Vazgeç' }).click()
  expect(database(`
    SELECT json_build_object('resources', (SELECT count(*) FROM public.research_resources WHERE project_id=:'project'),
      'events', (SELECT count(*) FROM public.audit_logs WHERE action='research_resource_created'
        AND new_data->>'project_id'=:'project'));
  `, { project: library.first })).toEqual({ resources: 17, events: 4 })

  await page.getByRole('link', { name: 'Kütüphane projelerine dön' }).click()
  const other = page.waitForResponse((item) => new URL(item.url()).pathname === readPath(library.other))
  await page.getByRole('link', { name: 'Kurgu Kütüphane Karşılaştırması' }).click()
  expect((await other).status()).toBe(200)
  const notes = '<b>Kurgu düz metin</b>'
  const ack = await create(page, library.other, { title: 'Kurgu karşılaştırma kaynağı', doi: original.trim().toLowerCase(),
    url: 'https://example.invalid/reference', notes })
  await expect(page.getByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'https://example.invalid/reference' })).toHaveAttribute('rel', 'noopener noreferrer')
  await expect(page.getByRole('link', { name: original.trim().toLowerCase() })).toHaveAttribute('href', /^https:\/\/doi.org\//)
  await expect(page.locator('p.library-notes').first()).toHaveText(notes)
  await expect(page.locator('p.library-notes b')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Kurgu karşılaştırma kaynağı' })).toBeVisible()
  expect(ack).toBeDefined()
  console.log('RH020_LIBRARY discovery=true paging=12,1 search=server duplicate=409 cross_project=201 missing=400 unsafe=blocked notes=plain')
  await checkLayout(page, 'library', '.library-center', 'library-mobile')
  await screenshot(page, 'library-desktop')
  const open = page.getByRole('button', { name: 'Kaynak ekle' })
  await open.press('Enter')
  await checkLayout(page, 'library-form', '.library-editor', 'library-form-mobile')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeHidden()
  await expect(open).toBeFocused()
  console.log('RH020_KEYBOARD view=library-form open=enter close=escape focus_restored=true')
})

test('library stale edit, explicit review and leadership loss preserve database identity', async ({ page, browser }) => {
  test.setTimeout(65_000)
  const project = library.editing
  const patch = writePath(project) + '/' + library.original
  const headers = await login(page, fixture, 'library-leader', pagePath(project))
  const start = page.getByRole('button', { name: 'Kurgu sürümlü kaynak kaynağını düzenle' })
  await start.click()
  const dialog = page.getByRole('dialog', { name: 'Kaynağı düzenle' })
  await expect(dialog.getByLabel('DOI')).toHaveJSProperty('readOnly', true)
  await dialog.getByLabel('Başlık').fill('Kurgu kullanıcının taslağı')
  await dialog.getByLabel('Notlar').fill('Kurgu taslak notu')
  const earlier = await page.request.patch(patch, { headers, data: {
    expected_version: '1', title: 'Kurgu eşzamanlı yazım', url: null, notes: null,
  } })
  expect(earlier.status()).toBe(200)
  expect(await earlier.json()).toEqual({ edit_version: '2' })
  const submit = dialog.getByRole('button', { name: 'Kaydet' })
  const stale = await requestWrite(page, patch, () => submit.click(), 409)
  expect(stale.request().postDataJSON().expected_version).toBe('1')
  await expect(dialog.getByLabel('Notlar')).toHaveValue('Kurgu taslak notu')
  await expect(submit).toBeDisabled()
  await dialog.getByRole('button', { name: 'Güncel sürümü inceledim' }).click()
  const edited = await requestWrite(page, patch, () => submit.click(), 200)
  expect(edited.request().postDataJSON()).toEqual({
    expected_version: '2', title: 'Kurgu kullanıcının taslağı', url: null, notes: 'Kurgu taslak notu',
  })
  expect(await edited.json()).toEqual({ edit_version: '3' })
  await expect(page.getByText('Kaynak ve kaydedilen sürüm sunucu listesinden doğrulandı.')).toBeVisible()
  expect(rows(project, library.original)).toMatchObject({
    id: library.original, doi: '10.1234/rh020-original', created_by: library.leader, edit_version: '3',
    audit: [event('edited', project, '2'), event('edited', project, '3')],
  })

  const peer = await browser.newContext({ baseURL: setting('RH014_BASE_URL') })
  try {
    const memberPage = await peer.newPage()
    const peerHeaders = await login(memberPage, fixture, 'library-member', pagePath(project))
    await expect(memberPage.getByRole('heading', { name: 'Kurgu kullanıcının taslağı' })).toBeVisible()
    await expect(memberPage.getByRole('button', { name: 'Kaynak ekle' })).toHaveCount(0)
    expect((await memberPage.request.patch(patch, { headers: peerHeaders, data: {
      expected_version: '3', title: 'Kurgu yetkisiz yazım',
    } })).status()).toBe(403)
    expect((await memberPage.request.get(readPath(library.locked), { headers: peerHeaders })).status()).toBe(404)
    expect((await memberPage.request.post(writePath(library.locked), { headers: peerHeaders, data: {
      title: 'Kurgu yetkisiz ekleme', doi: '10.1234/rh020-denied',
    } })).status()).toBe(403)
  } finally {
    await peer.close()
  }

  await page.getByRole('button', { name: 'Kurgu kullanıcının taslağı kaynağını düzenle' }).click()
  await dialog.getByLabel('Başlık').fill('Kurgu eski lider değişikliği')
  database(`
    UPDATE public.project_members SET member_role='member' WHERE project_id=:'project' AND user_id=:'leader';
    UPDATE public.project_members SET member_role='leader' WHERE project_id=:'project' AND user_id=:'member';
  `, { project, leader: library.leader, member: library.member }, true)
  const forbidden = page.waitForResponse((item) => new URL(item.url()).pathname === readPath(project) && !item.request().postData())
  let sent = 0
  page.on('request', (item) => { if (new URL(item.url()).pathname === patch && item.method() === 'PATCH') sent++ })
  await submit.click()
  expect((await (await forbidden).json()).can_write).toBe(false)
  await expect(dialog.getByText('Bu projede kaynak düzenleme yetkiniz yok.')).toBeVisible()
  expect(sent).toBe(0)
  expect(rows(project, library.original).edit_version).toBe('3')
  console.log(`RH020_RESOURCE action=edit status=200,409,200 id=${library.original} version=1,2,3 audit=2 review=true member=403 hidden=404 lost_leadership_no_write=true`)
})

test('library committed upstream write with a lost browser response remains uncertain', async ({ page }) => {
  const project = library.loss
  const path = writePath(project)
  const headers = await login(page, fixture, 'library-leader', pagePath(project))
  let sends = 0
  let committed: Ack | undefined
  await page.route('**' + path, async (route) => {
    sends++
    const upstream = await route.fetch({ maxRetries: 0 })
    expect(upstream.status()).toBe(201)
    committed = await upstream.json() as Ack
    await route.abort('failed')
  })
  await page.getByRole('button', { name: 'Kaynak ekle' }).click()
  const dialog = page.getByRole('dialog', { name: 'Kaynak ekle' })
  await dialog.getByLabel('Başlık').fill('Kurgu kayıp yanıt kaynağı')
  await dialog.getByLabel('DOI').fill('10.1234/rh020-lost')
  await dialog.getByRole('button', { name: 'Kaydet' }).click()
  await expect(dialog.getByText(/İşlemin sonucu doğrulanamadı/)).toBeVisible()
  expect(committed?.resource_id).toBeTruthy()
  const current = await page.request.get(readPath(project), { headers })
  expect((await current.json()).items.map((item: { id: string }) => item.id)).toEqual([committed!.resource_id])
  expect(rows(project, committed!.resource_id).audit).toEqual([event('created', project, '1')])
  await dialog.getByRole('button', { name: 'Sunucu kayıtlarını kontrol et' }).click()
  await expect(page.getByRole('heading', { name: 'Kurgu kayıp yanıt kaynağı' })).toBeVisible()
  await expect(dialog.getByText(/İşlemin sonucu doğrulanamadı/)).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Kaydet' })).toBeDisabled()
  expect(sends).toBe(1)
  console.log(`RH020_RESOURCE_LOST upstream=201 id=${committed!.resource_id} version=1 requests=1 audit=1 attribution=uncertain`)
})
