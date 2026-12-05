import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import { AuthProvider } from '../../auth/AuthProvider'

async function open(roles: string[], catalog: () => Response) {
  const fetch = vi.fn(async (input: string) => {
    const path = new URL(input, 'http://localhost').pathname
    if (path.endsWith('/auth/login')) return Response.json({
      access_token: 'fixture.jwt.value', token_type: 'bearer', expires_in: 900,
    })
    if (path.endsWith('/auth/me')) return Response.json({
      id: 2, display_name: 'Kurgu hesap', is_active: true, roles,
    })
    return catalog()
  })
  vi.stubGlobal('fetch', fetch)
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { retry: false } })
  render(<QueryClientProvider client={client}><AuthProvider><MemoryRouter initialEntries={['/observatory']}>
    <App />
  </MemoryRouter></AuthProvider></QueryClientProvider>)
  await screen.findByRole('heading', { name: 'Oturum aç' })
  fireEvent.change(screen.getByLabelText('E-posta adresi'), { target: { value: 'fixture@example.invalid' } })
  fireEvent.change(screen.getByLabelText('Parola'), { target: { value: 'fixture-password' } })
  fireEvent.click(screen.getByRole('button', { name: 'Oturum aç' }))
  return fetch
}

test('student sign-in drops a restricted return path and issues no metadata request', async () => {
  const fetch = await open(['student'], () => Response.json({}))
  expect(await screen.findByRole('heading', { name: 'Ana Panel' }, { timeout: 5000 })).toBeTruthy()
  expect(screen.queryByRole('link', { name: 'Veritabanı Gözlemevi' })).toBeNull()
  expect(fetch.mock.calls.some(([url]) => url.includes('/api/v1/observatory/'))).toBe(false)
})

test('a successful metadata reread replaces the error state for an admin', async () => {
  let failed = true
  await open(['admin'], () => failed ? Response.json({ code: 'database_unavailable' }, { status: 503 }) : Response.json({
    overview: {
      source: 'live_catalog', postgres: '18.6', revision: '0031_observatory_revision_read',
      expected_head: '0031_observatory_revision_read', at_head: true,
      tables: 0, views: 0, procedures: 0, functions: 0, indexes: 0, primary_keys: 0, foreign_keys: 0,
      unique_constraints: 0, not_null: 0, checks: 0, constraint_triggers: 0, partial_unique_indexes: 0,
      rls_tables: 0, force_rls_tables: 0,
    },
    tables: [], constraints: [], indexes: [], objects: [], security: { policies: [], roles: [] },
  }))
  const retry = await screen.findByRole('button', { name: 'Tekrar dene' })
  failed = false
  fireEvent.click(retry)
  expect(await screen.findByRole('heading', { name: 'Canlı PostgreSQL kataloğu' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Tekrar dene' })).toBeNull()
})
