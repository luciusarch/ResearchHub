import { useQuery } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import type { ApiSchemas } from '../../api/generated'
import { Button, buttonClass } from '../../components/ui/controls'
import { Alert, Badge, Card, PageHeader } from '../../components/ui/surfaces'
import { formatCount, formatDate, formatPercent } from '../../utils/format'
import { ReadState } from '../opportunities/controls'
import { workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels, useWriteGuard } from './data'
import { memberPage, Milestones, Skills, Workload } from './Sections'
import { Team } from './Team'
import { Kanban } from './Kanban'

const workspaceSections = { overview: 'Genel Bakış', team: 'Ekip', kanban: 'Kanban', milestones: 'Kilometre Taşları', skills: 'Beceriler', workload: 'İş Yükü' } as const

export function ProjectProgress({ auth, id }: { auth: WorkflowSession; id: string }) {
  const progress = useQuery(workflowRead(auth, 'get_project_progress', { path: { project_id: id } }))
  const result = !progress.isError && progress.data?.kind === 'ready' && progress.data.value.project_id === id ? progress.data.value : undefined
  const percent = formatPercent(result?.progress_pct)
  return <Card className="workflow-card">
    <h2>Proje ilerlemesi</h2>
    {result && percent !== '—' ? <>
      <strong>{percent}</strong>
      <p>{formatCount(result.done_count)} / {formatCount(result.eligible_count)} uygun görev tamamlandı</p>
      <p>İlerleme, yetkili proje raporundan gelir.</p>
    </> : <ReadState kind={progress.isError ? 'error' : progress.data?.kind}
      missing="Proje ilerlemesi bu kapsamda kullanılamıyor." retry={() => void progress.refetch()} />}
  </Card>
}

function ProjectDetails({ auth, project, refreshing }: { auth: WorkflowSession; project: ApiSchemas['ProjectDetail']; refreshing: boolean }) {
  const { state } = useLocation()
  const [section, setSection] = useState<keyof typeof workspaceSections>(state?.openTeam === project.id ? 'team' : 'overview')
  const guard = useWriteGuard(auth)
  const [boardRevision, setBoardRevision] = useState(0)
  const members = useQuery(memberPage(auth, project.id))
  const actor = String(auth.identity.id)
  const visible = !members.isError && members.data?.kind === 'ready' ? members.data.value.items : []
  const relation = visible.find((row) => row.user_id === actor)
  const available = !members.isFetching && !refreshing
  const opportunity = useQuery({
    ...workflowRead(auth, 'get_opportunity', { path: { opportunity_id: project.opportunity_id ?? '' }, query: { scope: 'published' } }),
    enabled: !!project.opportunity_id,
  })
  const linked = !opportunity.isError && opportunity.data?.kind === 'ready' && opportunity.data.value.opportunity_id === project.opportunity_id
    ? opportunity.data.value : undefined
  return <>
    <div className="workspace-overview"><Card className="workflow-card">
      <div className="workflow-actions">
        <Badge tone={project.status === 'active' ? 'good' : 'neutral'}>{projectLabels[project.status]}</Badge>
        <Badge>{relation ? relation.member_role === 'leader' ? 'Etkin lider' : 'Etkin üye' : 'Üyelik doğrulanamadı'}</Badge>
      </div>
      <p className="workspace-description">{project.summary}</p>
      <dl className="workflow-meta">
        <div><dt>Başlangıç</dt><dd><time dateTime={project.starts_at}>{formatDate(project.starts_at, true)}</time></dd></div>
        <div><dt>Hedef bitiş</dt><dd>{project.target_end_at ? <time dateTime={project.target_end_at}>{formatDate(project.target_end_at, true)}</time> : 'Belirtilmemiş'}</dd></div>
        <div><dt>Fırsat</dt><dd>{linked ? <Link to={`/opportunities/${linked.opportunity_id}`}>{linked.title}</Link>
          : project.opportunity_id ? `Fırsat #${project.opportunity_id}` : 'Bağımsız proje'}</dd></div>
      </dl>
      {project.status === 'active' && relation?.member_role === 'leader' && auth.identity.roles.includes('student') &&
        <Link to={`/team-builder/${project.id}`}>Ekip önerilerini incele</Link>}
      {project.remaining_amount !== null && <Link to={`/budgets/${project.id}`}>Proje bütçesini görüntüle</Link>}
    </Card>
    <ProjectProgress auth={auth} id={project.id} /></div>
    <nav className="workspace-tabs" aria-label="Proje bölümleri">
      {Object.entries(workspaceSections).map(([key, label]) =>
        <Button key={key} aria-pressed={section === key} variant={section === key ? 'primary' : 'outline'} disabled={guard.busy}
          onClick={() => setSection(key as keyof typeof workspaceSections)}>{label}</Button>)}
    </nav>
    {section === 'team' && <Team auth={auth} project={project} role={relation?.member_role} available={available}
      guard={guard} capacity={linked?.max_team_size} />}
    {section === 'kanban' && <Kanban auth={auth} project={project} members={visible} role={relation?.member_role}
      writable={available} guard={guard} revision={boardRevision} refreshBoard={() => setBoardRevision((i) => i + 1)} />}
    {section === 'milestones' && <Milestones auth={auth} id={project.id} />}
    {section === 'skills' && <Skills auth={auth} id={project.id} />}
    {section === 'workload' && <Workload auth={auth} id={project.id} members={visible} />}
  </>
}

export function ProjectWorkspace({ auth, id }: { auth: WorkflowSession; id: string }) {
  const { state } = useLocation()
  const query = useQuery(workflowRead(auth, 'get_project', { path: { project_id: id } }))
  const project = !query.isError && query.data?.kind === 'ready' && query.data.value.id === id ? query.data.value : undefined
  const refresh = () => { void query.refetch() }
  return <>
    <div className="workflow-actions">
      <Link className={buttonClass('ghost')} to="/projects"><ArrowLeft size={16} aria-hidden="true" /> Projelere dön</Link>
      <Button variant="outline" disabled={query.isFetching} onClick={refresh}>Projeyi yenile</Button>
    </div>
    <PageHeader title={project?.title ?? 'Proje çalışma alanı'} />
    {project ? <>
      {state?.createdProject === id && <Alert tone="info">Proje oluşturuldu. Proje #{id}</Alert>}
      <ProjectDetails auth={auth} project={project} refreshing={query.isFetching} />
    </> : <Card><ReadState kind={query.isError ? 'error' : query.data?.kind}
      missing="Proje bu kapsamda kullanılamıyor." retry={refresh} /></Card>}
  </>
}
