import { ArrowRight, Radio } from 'lucide-react'
import type { FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { isRecord } from '../api/http'
import { useAuthentication } from '../auth/AuthProvider'
import { Brand } from '../components/layout/Brand'
import { Button, FormField, Input, PasswordInput } from '../components/ui/controls'
import { Alert } from '../components/ui/surfaces'
import { tr } from '../i18n/tr'
import { navigation } from '../routes/navigation'
import { safeReturnPath } from '../routes/returnPath'

export function Login() {
  const { session, state } = useAuthentication()
  const location = useLocation()
  if (state.phase === 'authenticated') {
    const returnTo = isRecord(location.state) ? location.state.returnTo : undefined
    return <Navigate replace to={safeReturnPath(returnTo, state.identity.roles)} />
  }
  const pending = state.phase === 'authenticating' || state.phase === 'verifying'
  const issue = state.phase === 'anonymous' ? state.issue : undefined
  const message = state.phase === 'expired' ? tr.expired : state.phase === 'unavailable' ? tr.unavailable
    : issue === 'throttled' ? tr.throttled : issue === 'invalid' ? tr.invalid : issue === 'malformed' ? tr.unexpected : undefined

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const form = event.currentTarget
    const values = new FormData(form)
    const email = values.get('email')
    const password = values.get('password')
    const passwordField = form.elements.namedItem('password')
    if (typeof email !== 'string' || typeof password !== 'string' || !(passwordField instanceof HTMLInputElement)) return
    passwordField.value = ''
    void session.login({ email, password })
  }

  return <div className="login-layout">
    <a className="skip-link" href="#content">{tr.skip}</a>
    <div className="login-brand">
      <div className="brand-pattern" aria-hidden="true"><span /><span /><span /></div>
      <div className="login-identity"><Brand /></div>
      <div className="login-brand-copy">
        <strong>From Ideas <span>to Impact</span></strong>
        <p>Araştırma projelerini, ekipleri ve akademik fırsatları tek bir çalışma alanında yönetin.</p>
      </div>
      <p className="login-tagline-small">{tr.tagline}</p>
    </div>
    <main id="content" className="login-main" tabIndex={-1}>
      <section className="login-card" aria-labelledby="login-heading">
        <h1 id="login-heading" className="login-heading">{tr.login}</h1>
        <p className="login-subtitle">Araştırma çalışma alanınıza erişin.</p>
        <form className="login-form" onSubmit={submit}>
          <FormField id="login-email" label={tr.email}>
            <Input id="login-email" name="email" type="email" autoComplete="username" maxLength={320}
              placeholder="ad@universite.edu.tr" required disabled={pending}
              aria-invalid={issue === 'invalid' || undefined} aria-describedby={issue === 'invalid' ? 'login-error' : undefined} />
          </FormField>
          <FormField id="login-password" label={tr.password}>
            <PasswordInput id="login-password" name="password" autoComplete="current-password" maxLength={1024} required
              disabled={pending} aria-invalid={issue === 'invalid' || undefined}
              aria-describedby={issue === 'invalid' ? 'login-error' : undefined} />
          </FormField>
          {message && <Alert tone={state.phase === 'expired' ? 'info' : 'danger'}><span id="login-error">{message}</span></Alert>}
          {pending && <span className="sr-only" role="status">
            {state.phase === 'verifying' ? 'Kimlik doğrulanıyor.' : 'Oturum açılıyor.'}
          </span>}
          <Button type="submit" pending={pending}>
            {pending ? (state.phase === 'verifying' ? 'Kimlik doğrulanıyor' : 'Oturum açılıyor') : tr.login}
            {!pending && <ArrowRight size={17} aria-hidden="true" />}
          </Button>
        </form>
      </section>
      <footer className="login-footer"><span>Türkçe</span>
        <Link to={navigation.health.path}><Radio size={16} aria-hidden="true" />{tr.nav.health}</Link>
      </footer>
    </main>
  </div>
}
