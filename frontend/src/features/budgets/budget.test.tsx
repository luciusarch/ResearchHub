import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { useSyncExternalStore } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, expect, test, vi } from 'vitest'
import { createQueryClient } from '../../app/queryClient'
import { Session } from '../../auth/session'
import type { Role } from '../../i18n/tr'
import { safeReturnPath } from '../../routes/returnPath'
import { formatMoney } from '../../utils/format'
import BudgetCenter from './BudgetCenter'
import { decimalFromMinorUnits, unavailableBudget, verifiedBudget, verifiedExpenses, type Budget, type Expense } from './data'

const id = '9007199254740997'
const expenseId = '9223372036854775807'
const date = '2026-12-01T10:30:00Z'
const budget: Budget = {
  project_id: id, currency: 'TRY', allocated_amount: '100.00', approved_amount: '57.75',
  remaining_amount: '42.25', pending_amount: '2000000000079.98', utilization_pct: '57.75',
}
const updated = { ...budget, approved_amount: '77.75', remaining_amount: '22.25', pending_amount: '2000000000059.98', utilization_pct: '77.75' }
const listing = { id, title: 'Kurgu araştırma bütçesi', opportunity_id: '8', summary: 'Araştırma',
  status: 'active', starts_at: date, target_end_at: null, created_at: date }
const detail = { ...listing, progress_pct: null, remaining_amount: '42.25', published_avg_score: null }
const expense: Expense = { id: expenseId, category: 'Kurgu Laboratuvar Donanımı', amount: '20.00', currency: 'TRY',
  status: 'pending', submitted_at: date, decided_at: null }
const approved = { ...expense, status: 'approved', decided_at: date }
const owned = { opportunity_id: '8', title: 'Kurgu çağrı', organizer: 'Kurgu', category: 'Araştırma',
  closes_at: date, opens_at: date, status: 'open', max_team_size: 3, eligibility_text: null }
const credentials = { email: 'fixture@example.invalid', password: 'synthetic fixture' }
const reply = (value: unknown, status = 200) => Response.json(value, { status })
const page = <T,>(items: T[], next: number | null = null, more = next !== null) => ({ items, has_more: more, next_offset: next })
type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response> | undefined

async function mount(handler?: Handler, { roles = ['coordinator'], path = `/budgets/${id}` }: { roles?: Role[]; path?: string } = {}) {
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false }, mutations: { retry: false } })
  const session = new Session(client)
  let actor = 0
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    const url = new URL(path, 'http://localhost')
    if (url.pathname.endsWith('/auth/login')) return reply({ access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900 })
    if (url.pathname.endsWith('/auth/me')) return reply({ id: ++actor, roles, display_name: 'Kurgu hesap', is_active: true })
    const override = handler?.(url, init)
    if (override) return override
    if (url.pathname.endsWith('/projects')) return reply(page([listing]))
    if (url.pathname.endsWith(`/projects/${id}`)) return reply(detail)
    if (url.pathname.endsWith('/budget')) return reply(budget)
    if (url.pathname.endsWith('/expenses')) return reply(page(
      !url.searchParams.has('status') || url.searchParams.get('status') === 'pending' ? [expense] : []))
    if (url.pathname.endsWith('/opportunities/8')) return reply(owned)
    throw new Error('Unexpected finance request')
  })
  vi.stubGlobal('fetch', fetch)
  await session.login(credentials)
  function View() {
    const current = useSyncExternalStore(session.subscribe, session.snapshot)
    if (current.phase !== 'authenticated') return <p>Oturum kapalı</p>
    const props = { session, identity: current.identity, generation: current.generation }
    return <Routes>
      <Route path="/budgets" element={<BudgetCenter key={current.generation} {...props} />} />
      <Route path="/budgets/:projectId" element={<BudgetCenter key={current.generation} {...props} />} />
    </Routes>
  }
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><View /></MemoryRouter></QueryClientProvider>)
  return { fetch, session, client, posts: () => fetch.mock.calls.filter(([key]) => key.endsWith('/approve')) }
}

const prepareLabel = `${expense.category} giderini onaya hazırla`
function click(name: string) { fireEvent.click(screen.getByRole('button', { name })) }
async function prepare() {
  const button = await screen.findByRole<HTMLButtonElement>('button', { name: prepareLabel })
  await waitFor(() => expect(button.disabled).toBe(false))
  fireEvent.click(button)
  return screen.findByRole<HTMLButtonElement>('button', { name: 'Gideri onayla' })
}
afterEach(() => vi.unstubAllGlobals())

test('uses authorized project selection with bounded title filters and exact deep links', async () => {
  const { fetch } = await mount(undefined, { path: '/budgets' })
  const link = await screen.findByRole('link', { name: listing.title })
  expect(link.getAttribute('href')).toBe(`/budgets/${id}`)
  expect(fetch.mock.calls.some(([url]) => url.endsWith('/budget'))).toBe(false)
  fireEvent.change(screen.getByLabelText('Proje başlığı'), { target: { value: '  Kurgu  ' } })
  click('Ara')
  await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('limit=12&offset=0&q=Kurgu'))).toBe(true))
  fireEvent.click(await screen.findByRole('link', { name: listing.title }))
  await screen.findByRole('heading', { name: 'Kanonik bütçe özeti' })
})

test('retains only canonical budget deep paths for authenticated return', async () => {
  for (const path of ['/budgets/01', '/budgets/%31', '/budgets/9223372036854775808', '/budgets/1?q=private']) {
    expect(safeReturnPath(path, ['student'])).toBe('/dashboard')
  }
  expect(safeReturnPath(`/budgets/${expenseId}`, ['student'])).toBe(`/budgets/${expenseId}`)
  const { fetch } = await mount(undefined, { path: '/budgets/%31' })
  await screen.findByRole('heading', { name: 'Sayfa bulunamadı' })
  expect(fetch.mock.calls.some(([url]) => url.includes('/projects'))).toBe(false)
})

test('preserves exact pending totals and computes a bounded approved allocation ratio independently of expense rows', async () => {
  await mount()
  expect(await screen.findByText('₺2.000.000.000.079,98')).toBeTruthy()
  expect(screen.getByText('₺42,25')).toBeTruthy()
  const progress = screen.getByRole('progressbar') as HTMLProgressElement
  expect(progress.value).toBe(5775)
  expect(progress.getAttribute('aria-valuetext')).toBe('%57,75')
  expect((document.querySelector('.budget-track span') as HTMLElement).style.width).toBe('57.75%')
  expect(document.querySelector('.budget-track')?.getAttribute('aria-hidden')).toBe('true')
  expect(await screen.findByText('₺20,00')).toBeTruthy()
  expect(screen.queryByText(/isteyen|fatura|karar veren/i)).toBeNull()
  expect(formatMoney(decimalFromMinorUnits(-1775n), 'TRY')).toBe('-₺17,75')
  expect(verifiedBudget({ ...budget, allocated_amount: '3.00', approved_amount: '1.00', remaining_amount: '2.00', utilization_pct: '33.33' }, id).ratio).toBe(3333n)
  expect(() => verifiedBudget({ ...budget, remaining_amount: '22.25' }, id)).toThrow()
  expect(() => verifiedBudget({ ...budget, utilization_pct: '57.76' }, id)).toThrow()
  expect(() => verifiedBudget({ ...budget, pending_amount: '00.00' }, id)).toThrow()
  expect(() => verifiedExpenses(page([{ ...expense, currency: 'USD' }]), budget)).toThrow()
})

test('does not render zero or expense detail for an unavailable budget', async () => {
  const { fetch } = await mount((url) => url.pathname.endsWith('/budget') ? reply({}, 404) : undefined)
  await screen.findByText(unavailableBudget)
  expect(screen.queryByRole('progressbar')).toBeNull()
  expect(fetch.mock.calls.some(([url]) => url.includes('/expenses'))).toBe(false)
})

test.each([['0.00', '0.00', '0.00', '0.00'], ['100.00', '100.00', '0.00', '100.00']])(
  'displays actual allocation %s and balance %s for USD without mixing currencies', async (total, used, left, ratio) => {
    await mount((url) => {
      if (url.pathname.endsWith('/budget')) return reply({
        ...budget, currency: 'USD', allocated_amount: total, approved_amount: used, remaining_amount: left, pending_amount: '0.00', utilization_pct: ratio,
      })
      if (url.pathname.endsWith('/expenses')) return reply(page([]))
    })
    await screen.findByText('USD')
    expect(screen.queryByText('TRY')).toBeNull()
    expect(screen.getAllByText('$0,00').length).toBeGreaterThan(0)
    if (total === '0.00') {
      expect(screen.getByText('Tahsis edilen tutar sıfır.')).toBeTruthy()
      expect(screen.queryByRole('progressbar')).toBeNull()
    } else expect((screen.getByRole('progressbar') as HTMLProgressElement).value).toBe(10_000)
    await screen.findByText(/görüntülenebilir gider bulunmuyor/)
  })

test('keeps server next_offset, resets on status filters and displays a boundary without inventing a count', async () => {
  let last: URL | undefined
  await mount((url) => {
    if (!url.pathname.endsWith('/expenses')) return
    last = url
    if (url.searchParams.get('status') === 'rejected') return reply(page([{ ...expense, status: 'rejected', decided_at: date }]))
    if (url.searchParams.get('offset') === '0') return reply(page([expense], 27))
    return reply(page([{ ...expense, status: 'cancelled' }], null, true))
  })
  await screen.findByText('Bekliyor', { selector: '.badge' })
  click('Sonraki')
  await screen.findByText(/Sayfalama sınırına/)
  expect(last!.searchParams.get('offset')).toBe('27')
  expect(screen.getByText('İptal edildi', { selector: '.badge' })).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Gider durumu'), { target: { value: 'rejected' } })
  await screen.findByText('Reddedildi', { selector: '.badge' })
  expect(Object.fromEntries(last!.searchParams)).toEqual({ limit: '12', offset: '0', status: 'rejected' })
})

test.each(['independent', 'foreign', 'leader'] as const)('fails closed for %s approval scope', async (scope) => {
  const { fetch } = await mount((url) => {
    if (scope === 'independent' && url.pathname.endsWith(id)) return reply({ ...detail, opportunity_id: null })
    if (scope === 'foreign' && url.pathname.endsWith('opportunities/8')) return reply({}, 404)
  }, { roles: scope === 'leader' ? ['student'] : ['coordinator'] })
  await screen.findByText(expense.category)
  if (scope === 'foreign') {
    await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('/opportunities/8?scope=owned'))).toBe(true))
  } else expect(fetch.mock.calls.some(([url]) => url.includes('/opportunities/'))).toBe(false)
  expect(screen.queryByRole('button', { name: prepareLabel })).toBeNull()
})

test('requires explicit confirmation, restores keyboard focus and dispatches one empty-body POST with committed read-back', async () => {
  let committed = false
  const { posts } = await mount((url, init) => {
    if (init?.method === 'POST') { committed = true; return reply({ expense_status: 'approved', remaining_amount: '22.25' }) }
    if (committed && url.pathname.endsWith('/budget')) return reply(updated)
    if (committed && url.pathname.endsWith('/expenses')) return reply(page([approved]))
  })
  const confirm = await prepare()
  const section = screen.getByRole('region', { name: 'Gider onayını doğrula' })
  expect(document.activeElement).toBe(within(section).getByRole('heading'))
  expect(within(section).getByText(`#${expenseId} · ${expense.category}`)).toBeTruthy()
  expect(within(section).getByText('₺22,25')).toBeTruthy()
  expect(posts()).toHaveLength(0)
  click('Vazgeç')
  await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('button', { name: prepareLabel })))
  const second = await prepare()
  expect(second).not.toBe(confirm)
  act(() => { second.click(); second.click() })
  await screen.findByText(/güncel gider durumu Onaylandı/i)
  expect(screen.getByText('₺22,25')).toBeTruthy()
  expect(posts()).toHaveLength(1)
  expect(posts()[0][0]).toBe(`/api/v1/expenses/${expenseId}/approve`)
  expect(posts()[0][1]?.body).toBe('{}')
  expect(screen.queryByRole('button', { name: prepareLabel })).toBeNull()
})

test('keeps known 200 success when current budget read-back fails', async () => {
  let posted = false
  const { posts } = await mount((url, init) => {
    if (init?.method === 'POST') { posted = true; return reply({ expense_status: 'approved', remaining_amount: '22.25' }) }
    if (posted && url.pathname.endsWith('/budget')) return reply({}, 503)
  })
  fireEvent.click(await prepare())
  await screen.findByText('Güncel gider ayrıntısı henüz doğrulanamadı.')
  expect(screen.getByText('Gider onayı kaydedildi.')).toBeTruthy()
  expect(screen.queryByText('₺42,25')).toBeNull()
  expect(posts()).toHaveLength(1)
})

test('reports generic 409 and updates the authorized current expense status', async () => {
  let conflict = false
  const { posts } = await mount((url, init) => {
    if (init?.method === 'POST') { conflict = true; return reply({ code: 'conflict', message: 'private error' }, 409) }
    if (conflict && url.pathname.endsWith('/expenses')) return reply(page([approved]))
  })
  fireEvent.click(await prepare())
  await screen.findByText(/güncel gider durumu Onaylandı/i)
  expect(screen.getByText('Gider mevcut durum nedeniyle onaylanamadı.')).toBeTruthy()
  expect(screen.queryByText('private error')).toBeNull()
  expect(posts()).toHaveLength(1)
})

test('a safe 403 hides previously authorized finance without claiming the requester identity', async () => {
  const { posts } = await mount((_url, init) => init?.method === 'POST' ? reply({ code: 'forbidden', message: 'private error' }, 403) : undefined)
  fireEvent.click(await prepare())
  await screen.findByText('Bu gideri onaylama yetkisi doğrulanamadı.')
  expect(screen.queryByText('₺42,25')).toBeNull()
  expect(screen.queryByText(expense.category)).toBeNull()
  expect(screen.queryByText('private error')).toBeNull()
  expect(posts()).toHaveLength(1)
  click('Bütçeyi yenile')
  await screen.findByText('₺42,25')
})

test('uses bounded approved-page reconciliation for unknown outcome without another mutation', async () => {
  let posted = false
  const { fetch, posts } = await mount((url, init) => {
    if (init?.method === 'POST') { posted = true; return Promise.reject(new TypeError('synthetic lost response')) }
    if (posted && url.pathname.endsWith('/budget')) return reply(updated)
    if (posted && url.pathname.endsWith('/expenses')) {
      if (url.searchParams.get('status') !== 'approved') return reply(page([]))
      return reply(url.searchParams.get('offset') === '12' ? page([approved]) : page([], 12))
    }
  })
  fireEvent.click(await prepare())
  await screen.findByText(/onay sonucu doğrulanamadı/i)
  click('Gider ve bütçe kayıtlarını kontrol et')
  await screen.findByText(/bu isteğin sonucu kesinleştirilemedi/i)
  expect(screen.getByText('₺22,25')).toBeTruthy()
  expect(fetch.mock.calls.some(([url]) => url.includes('offset=12&status=approved'))).toBe(true)
  expect(posts()).toHaveLength(1)
})

test('account switch discards the delayed approval response and old generation cache', async () => {
  let resolve!: (value: Response) => void
  const pending = new Promise<Response>((done) => { resolve = done })
  let switched = false
  const { session, client, posts } = await mount((url, init) => {
    if (init?.method === 'POST') return pending
    if (url.pathname.endsWith('/budget') && switched) return reply({}, 404)
  })
  const initial = session.snapshot()
  if (initial.phase !== 'authenticated') throw new Error('Expected the original session')
  const original = initial.generation
  fireEvent.click(await prepare())
  await waitFor(() => expect(posts()).toHaveLength(1))
  await act(async () => {
    switched = true
    session.logout()
    await session.login(credentials)
    resolve(reply({ expense_status: 'approved', remaining_amount: '22.25' }))
  })
  await screen.findByText(unavailableBudget)
  expect(client.getQueryCache().getAll().some(({ queryKey }) => queryKey[0] === 'private' && queryKey[1] === original)).toBe(false)
  expect(screen.queryByText('₺22,25')).toBeNull()
  expect(screen.queryByText('Gider onayı kaydedildi.')).toBeNull()
})

test('preserves response-time balance while showing a later canonical balance', async () => {
  let committed = false
  const { posts } = await mount((url, init) => {
    if (init?.method === 'POST') { committed = true; return reply({ expense_status: 'approved', remaining_amount: '22.25' }) }
    if (committed && url.pathname.endsWith('/budget')) return reply({
      ...updated, approved_amount: '90.00', remaining_amount: '10.00', utilization_pct: '90.00',
    })
    if (committed && url.pathname.endsWith('/expenses')) return reply(page([approved]))
  })
  fireEvent.click(await prepare())
  await screen.findByText(/güncel gider durumu Onaylandı/i)
  expect(screen.getByText(/İşlem anındaki kalan bütçe ₺22,25/)).toBeTruthy()
  expect(screen.getByText('₺10,00')).toBeTruthy()
  expect(posts()).toHaveLength(1)
})

test('preserves uncertainty and stops after three approved pages if the expense is absent', async () => {
  let posted = false
  const pages: number[] = []
  const { posts } = await mount((url, init) => {
    if (init?.method === 'POST') { posted = true; return Promise.reject(new TypeError('synthetic lost response')) }
    if (posted && url.searchParams.get('status') === 'approved') {
      const offset = Number(url.searchParams.get('offset'))
      pages.push(offset)
      return reply(page([], offset + 12))
    }
  })
  fireEvent.click(await prepare())
  await screen.findByText(/onay sonucu doğrulanamadı/i)
  click('Gider ve bütçe kayıtlarını kontrol et')
  await waitFor(() => expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Gider ve bütçe kayıtlarını kontrol et' }).disabled).toBe(false))
  expect(pages).toEqual([0, 12, 24])
  expect(screen.getByRole<HTMLButtonElement>('button', { name: prepareLabel }).disabled).toBe(true)
  expect(posts()).toHaveLength(1)
})

test('fails closed on mismatched expense currency and offers a real read retry', async () => {
  let mismatch = true
  await mount((url) => url.pathname.endsWith('/expenses') ? reply(page([{ ...expense, currency: mismatch ? 'EUR' : 'TRY' }])) : undefined)
  await screen.findByText('Veriler alınamadı.')
  expect(screen.queryByText(expense.category)).toBeNull()
  mismatch = false
  click('Tekrar dene')
  await screen.findByText(expense.category)
})
