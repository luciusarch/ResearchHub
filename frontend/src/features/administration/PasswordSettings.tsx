import { useRef, useState } from 'react'
import { ApiError } from '../../api/http'
import { privateOperation } from '../../api/operations'
import { Button, Input } from '../../components/ui/controls'
import { Card } from '../../components/ui/surfaces'
import type { WorkflowSession } from '../opportunities/data'

export function PasswordSettings({ session, generation }: Pick<WorkflowSession, 'session' | 'generation'>) {
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  const lock = useRef(false)
  return <Card>
    <h2>Parola değiştir</h2>
    <form className="admin-password" onSubmit={async (event) => {
      event.preventDefault()
      if (lock.current) return
      const form = event.currentTarget
      const data = new FormData(form)
      form.reset()
      lock.current = true
      setPending(true)
      setNotice('')
      try {
        await privateOperation(session, generation, 'change_own_password', { body: {
          email: String(data.get('email')),
          current_password: String(data.get('current_password')),
          new_password: String(data.get('new_password')),
        } })
        setNotice('Parolanız güncellendi.')
      } catch (error) {
        setNotice(error instanceof ApiError && error.kind === 'forbidden'
          ? 'E-posta ve mevcut parola doğrulanamadı.'
          : 'Parola değişikliği doğrulanamadı. Giriş bilgilerinizi kontrol edin.')
      } finally {
        lock.current = false
        setPending(false)
      }
    }}>
      <label>Hesap e-postası <Input name="email" type="email" autoComplete="username" maxLength={320} required /></label>
      <label>Mevcut parola <Input name="current_password" type="password" autoComplete="current-password" maxLength={1024} required /></label>
      <label>Yeni parola <Input name="new_password" type="password" autoComplete="new-password" minLength={12} maxLength={1024} required /></label>
      <Button type="submit" pending={pending}>Parolayı değiştir</Button>
    </form>
    {notice && <p role="status">{notice}</p>}
  </Card>
}
