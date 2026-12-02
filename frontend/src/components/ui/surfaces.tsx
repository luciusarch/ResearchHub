import { AlertCircle, Inbox, LoaderCircle, ShieldOff, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { tr } from '../../i18n/tr'
import { Button } from './controls'

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{children}</section>
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'good' | 'planned' }) {
  return <span className={`badge badge--${tone}`}>{children}</span>
}

export function Alert({ children, tone = 'danger' }: { children: ReactNode; tone?: 'danger' | 'info' }) {
  return <div className={`alert alert--${tone}`} role={tone === 'danger' ? 'alert' : 'status'}>
    <AlertCircle size={18} aria-hidden="true" /><div>{children}</div>
  </div>
}

export function PageHeader({ title, description }: { title: string; description?: string }) {
  return <header className="page-heading"><h1>{title}</h1>{description && <p>{description}</p>}</header>
}

const states = {
  loading: { icon: LoaderCircle, heading: tr.loading },
  error: { icon: AlertCircle, heading: 'Veriler alınamadı.' },
  empty: { icon: Inbox, heading: tr.empty },
  denied: { icon: ShieldOff, heading: tr.forbidden },
} satisfies Record<string, { icon: LucideIcon; heading: string }>

export function DataState({ state, message, retry }: {
  state: keyof typeof states; message?: string; retry?: () => void
}) {
  const { icon: Icon, heading } = states[state]
  return <div className="data-state" role={state === 'error' ? 'alert' : 'status'} aria-busy={state === 'loading' || undefined}>
    <Icon className={state === 'loading' ? 'spinner' : undefined} size={25} aria-hidden="true" />
    <p className="data-state-title">{heading}</p>
    {message && <p>{message}</p>}
    {retry && <Button variant="outline" onClick={retry}>{tr.retry}</Button>}
  </div>
}
