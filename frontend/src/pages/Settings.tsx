import { PasswordSettings } from '../features/administration/PasswordSettings'
import '../features/administration/administration.css'
import { useState } from 'react'
import { ApiError } from '../api/http'
import { useAuthentication } from '../auth/AuthProvider'
import { Button } from '../components/ui/controls'
import { Alert, Card, PageHeader } from '../components/ui/surfaces'
import { tr } from '../i18n/tr'
import { ParticipationSettings } from '../features/teamBuilder/ParticipationSettings'

export function Settings() {
  const { session, state } = useAuthentication()
  const [check, setCheck] = useState<'idle' | 'pending' | 'success' | 'error' | 'denied'>('idle')
  if (state.phase !== 'authenticated') return null
  return <>
    <PageHeader title={tr.nav.settings} description="Hesap ve oturum bilgileri." />
    <Card className="identity-card">
      <dl>
        <div><dt>Ad</dt><dd>{state.identity.display_name}</dd></div>
        <div><dt>Kullanıcı kimliğiniz</dt><dd>{String(state.identity.id)}</dd></div>
        <div><dt>Etkin roller</dt><dd>{state.identity.roles.map((role) => tr.roles[role]).join(', ') || 'Atanmış rol yok'}</dd></div>
        <div><dt>Arayüz dili</dt><dd>Türkçe</dd></div>
      </dl>
      <div className="identity-actions">
        <Button variant="outline" pending={check === 'pending'} onClick={async () => {
          setCheck('pending')
          try { await session.refreshIdentity(); setCheck('success') }
          catch (error) {
            setCheck(error instanceof ApiError && error.kind === 'forbidden' ? 'denied' : 'error')
          }
        }}>Kimliği doğrula</Button>
        <Button variant="ghost" onClick={session.logout}>{tr.logout}</Button>
      </div>
      {check === 'success' && <Alert tone="info">Kimlik doğrulandı.</Alert>}
      {check === 'denied' && <Alert>{tr.forbidden}</Alert>}
      {check === 'error' && <Alert>{tr.unavailable}</Alert>}
    </Card>
    <PasswordSettings key={state.generation} session={session} generation={state.generation} />
    {state.identity.roles.includes('student') &&
      <ParticipationSettings key={state.generation} session={session} generation={state.generation} />}
  </>
}
