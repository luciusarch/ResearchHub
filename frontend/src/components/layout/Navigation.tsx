import { NavLink } from 'react-router-dom'
import { tr, type Role } from '../../i18n/tr'
import { canVisit, routeList } from '../../routes/navigation'

export function Navigation({ roles, compact, onNavigate }: {
  roles: readonly Role[]; compact?: boolean; onNavigate?: () => void
}) {
  return <nav aria-label={tr.navigation} className="sidebar-nav">
    {(['workspace', 'system'] as const).map((group) => (
      <div key={group} className="nav-group">
        <p className={compact ? 'sr-only' : 'nav-group-label'}>{tr[group]}</p>
        {routeList.filter((item) => item.group === group && canVisit(item, roles)).map(({ path, label, icon: Icon }) => (
          <NavLink key={path} to={path} end={!['/projects', '/opportunities', '/applications', '/library', '/mentors', '/analytics'].includes(path)} onClick={onNavigate}
            title={compact ? label : undefined} className="nav-link">
            <Icon size={18} aria-hidden="true" /><span className={compact ? 'sr-only' : undefined}>{label}</span>
          </NavLink>
        ))}
      </div>
    ))}
  </nav>
}
