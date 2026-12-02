import { ChevronRight, Menu, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { tr } from '../../i18n/tr'
import { matchNavigation, navigation } from '../../routes/navigation'
import { IconButton } from '../ui/controls'
import { Brand } from './Brand'
import { Modal } from './Modal'
import { Navigation } from './Navigation'
import { UserMenu, type Viewer } from './UserMenu'

export function AppShell({ viewer, logout, children }: { viewer: Viewer; logout: () => void; children: ReactNode }) {
  const { pathname } = useLocation()
  const route = matchNavigation(pathname)
  const [compact, setCompact] = useState(false)
  const [drawerPath, setDrawerPath] = useState<string>()
  const drawer = drawerPath === pathname
  const main = useRef<HTMLElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const lastPath = useRef(pathname)

  useEffect(() => {
    if (lastPath.current !== pathname) {
      lastPath.current = pathname
      main.current?.focus()
    }
  }, [pathname])

  useEffect(() => {
    if (!drawer) return
    const desktop = window.matchMedia('(min-width: 900px)')
    function resize() { if (desktop.matches) setDrawerPath(undefined) }
    desktop.addEventListener('change', resize)
    return () => desktop.removeEventListener('change', resize)
  }, [drawer])

  return <div className={`app-shell${compact ? ' app-shell--compact' : ''}`}>
    <a className="skip-link" href="#content" onClick={() => main.current?.focus()}>{tr.skip}</a>
    <aside className="desktop-sidebar">
      <Link className="sidebar-brand" to={navigation.dashboard.path}><Brand compact={compact} /></Link>
      <Navigation roles={viewer.roles} compact={compact} />
      <div className="sidebar-bottom">
        <IconButton icon={compact ? PanelLeftOpen : PanelLeftClose} label={compact ? tr.expandNav : tr.collapseNav}
          onClick={() => setCompact(!compact)} />
      </div>
    </aside>
    <div className="workspace">
      <header className="topbar">
        <div className="topbar-context">
          <IconButton icon={Menu} label={tr.openNav} ref={trigger} className="mobile-toggle" aria-haspopup="dialog"
            aria-expanded={drawer} onClick={() => setDrawerPath(pathname)} />
          <nav aria-label="Sayfa konumu" className="breadcrumb">
            <span>{route?.group === 'system' ? tr.system : tr.workspace}</span>
            <ChevronRight size={14} aria-hidden="true" /><strong aria-current="page">{route?.label ?? 'Sayfa'}</strong>
          </nav>
        </div>
        <UserMenu key={pathname} viewer={viewer} logout={logout} />
      </header>
      <main id="content" tabIndex={-1} ref={main} className="workspace-main">{children}</main>
    </div>
    <Modal open={drawer} label={tr.navigation} onClose={() => setDrawerPath(undefined)} trigger={trigger} className="mobile-drawer">
      <div className="drawer-panel">
        <div className="drawer-header"><Brand /><IconButton icon={X} label={tr.closeNav}
          onClick={() => setDrawerPath(undefined)} autoFocus /></div>
        <Navigation roles={viewer.roles} onNavigate={() => setDrawerPath(undefined)} />
      </div>
    </Modal>
  </div>
}
