import { lazy, Suspense } from 'react'
import { Link, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { useAuthentication } from '../auth/AuthProvider'
import { AppShell } from '../components/layout/AppShell'
import { buttonClass } from '../components/ui/controls'
import { DataState } from '../components/ui/surfaces'
import { tr } from '../i18n/tr'
import { AccessDenied, ModulePage, NotFound } from '../pages/Foundation'
import { Login } from '../pages/Login'
import { Settings } from '../pages/Settings'
import { SystemStatus } from '../pages/SystemStatus'
import { canVisit, navigation, paths, routeList } from '../routes/navigation'
import { safeReturnPath } from '../routes/returnPath'

function Protected() {
  const { session, state } = useAuthentication()
  const { pathname } = useLocation()
  if (state.phase === 'authenticating' || state.phase === 'verifying') {
    return <main className="standalone-state"><DataState state="loading" /></main>
  }
  if (state.phase !== 'authenticated') return <Navigate to={paths.login} replace state={{ returnTo: safeReturnPath(pathname) }} />
  return <AppShell key={state.identity.id} viewer={state.identity} logout={session.logout}><Outlet /></AppShell>
}

const OpportunityCenter = lazy(() => import('../features/opportunities/OpportunityCenter'))
const ApplicationCenter = lazy(() => import('../features/applications/ApplicationCenter'))
const ProjectCenter = lazy(() => import('../features/workspace/ProjectCenter'))
const BudgetCenter = lazy(() => import('../features/budgets/BudgetCenter'))
const TeamBuilder = lazy(() => import('../features/teamBuilder/TeamBuilder'))
const LibraryCenter = lazy(() => import('../features/library/LibraryCenter'))
const MentorCenter = lazy(() => import('../features/mentor/MentorCenter'))
const AnalyticsCenter = lazy(() => import('../features/analytics/AnalyticsCenter'))
const Observatory = lazy(() => import('../features/observatory/Observatory'))
const Administration = lazy(() => import('../features/administration/Administration'))
const workflowViews = { opportunities: OpportunityCenter, applications: ApplicationCenter, projects: ProjectCenter, budgets: BudgetCenter, team: TeamBuilder, library: LibraryCenter, mentors: MentorCenter, analytics: AnalyticsCenter, observatory: Observatory, admin: Administration }

function Workflow({ kind }: { kind: keyof typeof workflowViews }) {
  const { session, state } = useAuthentication()
  const View = workflowViews[kind]
  if ((kind === 'observatory' || kind === 'admin') && state.phase === 'authenticated' && !canVisit(navigation[kind], state.identity.roles)) return <AccessDenied />
  return state.phase === 'authenticated' ? <Suspense fallback={<DataState state="loading" />}>
    <View key={state.generation} session={session} generation={state.generation} identity={state.identity} />
  </Suspense> : null
}

const Dashboard = lazy(() => import('../features/dashboard/DashboardPage'))

function Home() {
  const { session, state } = useAuthentication()
  if (state.phase !== 'authenticated') return null
  return <Suspense fallback={<DataState state="loading" />}>
    <Dashboard key={state.generation} session={session} generation={state.generation} name={state.identity.display_name} />
  </Suspense>
}

function Module({ route }: { route: (typeof routeList)[number] }) {
  const { state } = useAuthentication()
  return state.phase === 'authenticated' && canVisit(route, state.identity.roles) ? <ModulePage route={route} /> : <AccessDenied />
}

function Health() {
  const { state } = useAuthentication()
  return <>
    <SystemStatus />
    <div className="health-return"><Link className={buttonClass('outline')}
      to={state.phase === 'authenticated' ? navigation.dashboard.path : paths.login}>
      {state.phase === 'authenticated' ? tr.nav.dashboard : tr.login}
    </Link></div>
  </>
}

function Unknown() {
  const { state } = useAuthentication()
  return <main><NotFound href={state.phase === 'authenticated' ? navigation.dashboard.path : paths.login} /></main>
}

export function App() {
  return <Routes>
    <Route path="/" element={<Navigate replace to={navigation.dashboard.path} />} />
    <Route path={paths.login} element={<Login />} />
    <Route path={navigation.health.path} element={<Health />} />
    <Route element={<Protected />}>
      <Route path={navigation.dashboard.path} element={<Home />} />
      <Route path={navigation.settings.path} element={<Settings />} />
      <Route path={navigation.opportunities.path} element={<Workflow kind="opportunities" />} />
      <Route path={paths.opportunityDetail} element={<Workflow kind="opportunities" />} />
      <Route path={navigation.applications.path} element={<Workflow kind="applications" />} />
      <Route path={paths.applicationDetail} element={<Workflow kind="applications" />} />
      <Route path={navigation.team.path} element={<Workflow kind="team" />} />
      <Route path={paths.teamDetail} element={<Workflow kind="team" />} />
      <Route path={navigation.projects.path} element={<Workflow kind="projects" />} />
      <Route path={paths.projectDetail} element={<Workflow kind="projects" />} />
      <Route path={navigation.budgets.path} element={<Workflow kind="budgets" />} />
      <Route path={paths.budgetDetail} element={<Workflow kind="budgets" />} />
      <Route path={navigation.library.path} element={<Workflow kind="library" />} />
      <Route path={paths.libraryDetail} element={<Workflow kind="library" />} />
      <Route path={navigation.mentors.path} element={<Workflow kind="mentors" />} />
      <Route path={paths.mentorDetail} element={<Workflow kind="mentors" />} />
      <Route path={navigation.analytics.path} element={<Workflow kind="analytics" />} />
      <Route path={paths.analyticsDetail} element={<Workflow kind="analytics" />} />
      <Route path={navigation.observatory.path} element={<Workflow kind="observatory" />} />
      <Route path={navigation.admin.path} element={<Workflow kind="admin" />} />
      {routeList.filter(({ phase }) => phase).map((route) => <Route key={route.path} path={route.path} element={<Module route={route} />} />)}
    </Route>
    <Route path="*" element={<Unknown />} />
  </Routes>
}
