import { useQuery } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import type { ApiSchemas } from '../../api/generated'
import { Button, buttonClass } from '../../components/ui/controls'
import { Alert, Badge, Card, PageHeader } from '../../components/ui/surfaces'
import { formatCount, formatDate, formatPercent } from '../../utils/format'
import { ReadState } from '../opportunities/controls'
import { workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels, TEAM_PAGE } from './data'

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

function ProjectDetails({ auth, project }: { auth: WorkflowSession; project: ApiSchemas['ProjectDetail'] }) {
  const members = useQuery(workflowRead(auth, 'list_project_members', { path: { project_id: project.id }, query: { limit: TEAM_PAGE, offset: 0 } }))
  const actor = String(auth.identity.id)
  const relation = !members.isError && members.data?.kind === 'ready'
    ? members.data.value.items.find((row) => row.user_id === actor) : undefined
  const opportunity = useQuery({
    ...workflowRead(auth, 'get_opportunity', { path: { opportunity_id: project.opportunity_id ?? '' }, query: { scope: 'published' } }),
    enabled: !!project.opportunity_id,
  })
  const linked = !opportunity.isError && opportunity.data?.kind === 'ready' && opportunity.data.value.opportunity_id === project.opportunity_id
    ? opportunity.data.value : undefined
  return <>
    <Card className="workflow-card">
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
    </Card>
    <ProjectProgress auth={auth} id={project.id} />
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
      <ProjectDetails auth={auth} project={project} />
    </> : <Card><ReadState kind={query.isError ? 'error' : query.data?.kind}
      missing="Proje bu kapsamda kullanılamıyor." retry={refresh} /></Card>}
  </>
}
