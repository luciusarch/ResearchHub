import {
  BarChart3, BellRing, BookOpen, BriefcaseBusiness, ClipboardList, Database, FolderKanban, GraduationCap,
  LayoutDashboard, Settings, ShieldCheck, UsersRound, Wallet, type LucideIcon,
} from 'lucide-react'
import { tr, type Role } from '../i18n/tr'
import { parseId } from '../utils/identifier'

type RouteItem = {
  path: string
  label: string
  icon: LucideIcon
  group: 'workspace' | 'system'
  phase?: string
  required?: readonly Role[]
}

export const navigation = {
  dashboard: { path: '/dashboard', label: tr.nav.dashboard, icon: LayoutDashboard, group: 'workspace' },
  opportunities: { path: '/opportunities', label: tr.nav.opportunities, icon: BellRing, group: 'workspace' },
  team: { path: '/team-builder', label: tr.nav.team, icon: UsersRound, group: 'workspace' },
  projects: { path: '/projects', label: tr.nav.projects, icon: FolderKanban, group: 'workspace' },
  library: { path: '/library', label: tr.nav.library, icon: BookOpen, group: 'workspace' },
  mentors: { path: '/mentors', label: tr.nav.mentors, icon: GraduationCap, group: 'workspace' },
  budgets: { path: '/budgets', label: tr.nav.budgets, icon: Wallet, group: 'workspace' },
  applications: { path: '/applications', label: tr.nav.applications, icon: BriefcaseBusiness, group: 'workspace' },
  analytics: { path: '/analytics', label: tr.nav.analytics, icon: BarChart3, group: 'workspace' },
  observatory: { path: '/observatory', label: tr.nav.observatory, icon: Database, group: 'system', required: ['admin'] },
  admin: { path: '/admin', label: tr.nav.admin, icon: ShieldCheck, group: 'system', phase: 'RH-023', required: ['admin'] },
  settings: { path: '/settings', label: tr.nav.settings, icon: Settings, group: 'system' },
  health: { path: '/system-status', label: tr.nav.health, icon: ClipboardList, group: 'system' },
} satisfies Record<keyof typeof tr.nav, RouteItem>

export const routeList: readonly RouteItem[] = Object.values(navigation)

export const paths = {
  login: '/login',
  teamDetail: '/team-builder/:projectId',
  projectDetail: '/projects/:projectId',
  budgetDetail: '/budgets/:projectId',
  libraryDetail: '/library/:projectId',
  mentorDetail: '/mentors/:projectId',
  analyticsDetail: '/analytics/:projectId',
  opportunityDetail: '/opportunities/:opportunityId',
  applicationDetail: '/applications/:applicationId',
}

export function canVisit(route: RouteItem, roles: readonly Role[]) {
  return !route.required || route.required.some((role) => roles.includes(role))
}

export function matchNavigation(pathname: string) {
  const detail = /^\/(projects|opportunities|applications|budgets|library|mentors|analytics|team-builder)\/([^/]+)$/.exec(pathname)
  if (detail?.[1] === 'team-builder' && parseId(detail[2])) return navigation.team
  if (detail && parseId(detail[2])) return navigation[detail[1] as 'projects' | 'opportunities' | 'applications' | 'budgets' | 'library' | 'mentors' | 'analytics']
  return routeList.find(({ path }) => path === pathname)
}
