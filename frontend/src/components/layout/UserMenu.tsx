import { ChevronDown, LogOut, Settings } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { tr, type Role } from '../../i18n/tr'
import { navigation } from '../../routes/navigation'

export type Viewer = { display_name: string; roles: readonly Role[] }

export function UserMenu({ viewer, logout }: { viewer: Viewer; logout: () => void }) {
  const [open, setOpen] = useState(false)
  const disclosure = useRef<HTMLDivElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  const roleText = viewer.roles.map((role) => tr.roles[role]).join(' · ')
  const initials = viewer.display_name.trim().split(/\s+/).slice(0, 2)
    .map((part) => Array.from(part)[0]?.toLocaleUpperCase('tr-TR')).join('')
  useEffect(() => {
    if (!open) return
    function outside(event: PointerEvent) {
      if (event.target instanceof Node && !disclosure.current?.contains(event.target)) setOpen(false)
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [open])

  return <div className="user-menu" ref={disclosure}
    onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false) }}
    onKeyDown={(event) => {
      if (event.key === 'Escape' && open) { setOpen(false); toggle.current?.focus() }
    }}>
    <button ref={toggle} type="button" className="user-toggle"
      aria-expanded={open} aria-controls={open ? 'user-disclosure' : undefined} onClick={() => setOpen(!open)}>
      <span className="avatar" aria-hidden="true" data-initials={initials} />
      <span className="user-summary"><strong>{viewer.display_name}</strong>
        <span>{roleText}</span></span>
      <span className="sr-only">{tr.account}</span>
      <ChevronDown aria-hidden="true" size={16} />
    </button>
    {open && <div id="user-disclosure" className="user-disclosure">
      <strong>{viewer.display_name}</strong>
      <p>{roleText}</p>
      <Link to={navigation.settings.path} onClick={() => setOpen(false)}><Settings size={17} aria-hidden="true" />{tr.nav.settings}</Link>
      <button type="button" onClick={logout}><LogOut size={17} aria-hidden="true" />{tr.logout}</button>
    </div>}
  </div>
}
