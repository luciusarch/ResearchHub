import { fireEvent, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { Button, FormField, PasswordInput } from './controls'
import { DataState } from './surfaces'

test('provides coherent action variants and suppresses pending clicks', () => {
  const handler = vi.fn()
  const { rerender } = render(<Button variant="outline" onClick={handler}>Kaydet</Button>)
  const button = screen.getByRole<HTMLButtonElement>('button', { name: 'Kaydet' })
  expect(button.classList.contains('button--outline')).toBe(true)
  fireEvent.click(button)
  rerender(<Button variant="destructive" onClick={handler} pending>Kaydet</Button>)
  fireEvent.click(button)
  expect(button.classList.contains('button--destructive')).toBe(true)
  expect(button.disabled).toBe(true)
  expect(button.getAttribute('aria-busy')).toBe('true')
  expect(handler).toHaveBeenCalledTimes(1)
})

test('associates password label and error and toggles the same input', () => {
  render(<FormField id="password" label="Parola" error="Zorunlu alan">
    <PasswordInput id="password" aria-invalid aria-describedby="password-error" defaultValue="  synthetic  " />
  </FormField>)
  const input = screen.getByLabelText<HTMLInputElement>('Parola')
  expect(input.type).toBe('password')
  expect(input.getAttribute('aria-describedby')).toBe(screen.getByText('Zorunlu alan').id)
  fireEvent.click(screen.getByRole('button', { name: 'Parolayı göster' }))
  expect(input.type).toBe('text')
  expect(input.value).toBe('  synthetic  ')
  fireEvent.click(screen.getByRole('button', { name: 'Parolayı gizle' }))
  expect(input.type).toBe('password')
})

test('expresses empty, loading and recoverable states with accessible names', () => {
  const handler = vi.fn()
  const { rerender } = render(<DataState state="empty" />)
  expect(screen.getByRole('status').textContent).toContain('Henüz gösterilecek kayıt bulunmuyor.')
  rerender(<DataState state="loading" />)
  expect(screen.getByRole('status').getAttribute('aria-busy')).toBe('true')
  rerender(<DataState state="error" retry={handler} />)
  expect(screen.getByRole('alert').textContent).toContain('Veriler alınamadı.')
  fireEvent.click(screen.getByRole('button', { name: 'Tekrar dene' }))
  expect(handler).toHaveBeenCalledTimes(1)
})
