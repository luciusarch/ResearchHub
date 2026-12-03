import { useQueries, useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { tr } from '../../i18n/tr'
import type { ApiSchemas } from '../../api/generated'
import { buttonClass } from '../../components/ui/controls'
import { Card, DataState, PageHeader } from '../../components/ui/surfaces'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'

const contributions = [
  ['coverage_score', 'Beceri açığı kapsamı (%55)'],
  ['availability_score', 'Uygunluk (%20)'],
  ['interest_score', 'İlgi eşleşmesi (%15)'],
  ['experience_score', 'Deneyim (%10)'],
] as const

function SkillGaps({ gaps }: { gaps: ApiSchemas['MatchedSkill'][] }) {
  return <ul className="workspace-data">{gaps.map((skill) =>
    <li key={skill.skill_id}>{skill.skill_label} · {skill.gap} açık yuva</li>)}</ul>
}

function Candidates({ auth, id }: { auth: WorkflowSession; id: string }) {
  const query = useQuery(workflowRead(auth, 'list_team_recommendations', { path: { project_id: id } }))
  const candidates = !query.isError && !query.isFetching && query.data?.kind === 'ready' ? query.data.value.items : undefined
  return <Card className="workflow-card">
    <h2>Aday önerileri</h2>
    {candidates === undefined
      ? <ReadState kind={query.isError ? 'error' : query.isFetching ? undefined : query.data?.kind}
        missing="Bu proje için öneriler artık kullanılamıyor." retry={() => void query.refetch()} />
      : candidates.length === 0
        ? <DataState state="empty" message="Önerilere katılan uygun aday bulunamadı." />
        : <>
          <p>Adayın önerilerde görünme rızası proje üyeliğini kapsamaz. Üyelik ayrı değerlendirilir.
            Elle üye ekleme işlemi, öneri rızasının hâlâ geçerli olup olmadığını denetlemez.</p>
          <ol className="workspace-data">{candidates.map((candidate) =>
            <li key={candidate.user_id} className="workspace-row">
              <h3>{candidate.display_name || 'Öğrenci'} · #{candidate.user_id}</h3>
              <p>Uyumluluk puanı <strong>{candidate.total_score}</strong></p>
              <dl className="workflow-meta">{contributions.map(([field, label]) =>
                <div key={field}><dt>{label}</dt><dd>{candidate.explanation[field]}</dd></div>)}</dl>
              <h4>Eşleşen beceriler</h4>
              {candidate.explanation.matched_skills.length
                ? <SkillGaps gaps={candidate.explanation.matched_skills} />
                : <p>Açık yuvalarla eşleşen beceri bulunamadı.</p>}
            </li>)}</ol>
        </>}
  </Card>
}

function ProjectSelection({ auth }: { auth: WorkflowSession }) {
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_projects', {
    query: { status: 'active', limit: PAGE_SIZE, offset: paging.offset },
  }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const rows = page?.items ?? []
  const contexts = useQueries({ queries: rows.map((project) => workflowRead(auth, 'get_recommendation_context',
    { path: { project_id: project.id } })) })
  if (!page) return <ReadState kind={query.isError ? 'error' : query.data?.kind}
    missing="Projeler kullanılamıyor." retry={() => void query.refetch()} />

  const loading = contexts.some((context) => context.isFetching)
  const failed = contexts.filter((context) => context.isError || context.data?.kind === 'unavailable')
  const available = rows.flatMap((project, index) => {
    const context = contexts[index]
    return !context.isFetching && !context.isError && context.data?.kind === 'ready'
      && context.data.value.project_id === project.id ? [{ project, context: context.data.value }] : []
  })

  return <Card className="workflow-card">
    <h2>Öneri alınabilecek projeler</h2>
    {loading && <DataState state="loading" />}
    {failed.length > 0 && <DataState state="error" message="Bazı projelerin öneri kapsamı doğrulanamadı."
      retry={() => { for (const context of failed) void context.refetch() }} />}
    {available.length > 0 && <ul className="workspace-data">{available.map(({ project, context }) =>
      <li key={project.id} className="workspace-row">
        <Link to={`/team-builder/${project.id}`}>{project.title}</Link>
        <p>Ekip kapasitesi: {context.active_members} / {context.capacity} kişi</p>
      </li>)}</ul>}
    {!loading && !failed.length && !available.length &&
      <DataState state="empty" message="Lideri olduğunuz, kapasitesi bulunan etkin proje bu sayfada yok." />}
    <Pagination count={available.length} noun="proje" hasMore={page.has_more}
      next={pageNext(page, paging.offset)} paging={paging} />
  </Card>
}

function SelectedProject({ auth, id }: { auth: WorkflowSession; id: string }) {
  const path = { project_id: id }
  const query = useQuery(workflowRead(auth, 'get_recommendation_context', { path }))
  const context = !query.isError && !query.isFetching && query.data?.kind === 'ready'
    && query.data.value.project_id === id ? query.data.value : undefined
  const project = useQuery({ ...workflowRead(auth, 'get_project', { path }), enabled: !!context })
  const title = !project.isError && project.data?.kind === 'ready' && project.data.value.id === id
    ? project.data.value.title : `Proje #${id}`
  if (!context) return <ReadState kind={query.isError ? 'error' : query.isFetching ? undefined : query.data?.kind ?? 'unavailable'}
    missing="Proje dolu, etkin değil veya bu oturumda kullanılamıyor." retry={() => void query.refetch()} />

  return <>
    <Card className="workflow-card">
      <h2>{title}</h2>
      <p>Ekip kapasitesi: {context.active_members} / {context.capacity} kişi · {context.remaining_capacity} boş yer</p>
      <h3>Projenin beceri açıkları</h3>
      <p>Toplam açık yuva: {context.total_gap}</p>
      {context.required_skills.length ? <ul className="workspace-data">{context.required_skills.map((skill) =>
        <li key={skill.skill_id} className="workspace-row">
          <strong>{skill.skill_label}</strong>
          <p>Gerekli seviye {skill.required_proficiency} · {skill.qualified_active_members} / {skill.required_members} uygun üye · {skill.gap} açık yuva</p>
        </li>)}</ul> : <p>Tanımlanmış beceri gereksinimi yok.</p>}
      <Link className={buttonClass('outline')} to={`/projects/${id}`} state={{ openTeam: id }}>
        Proje ekibine git ve üyeliği elle değerlendir
      </Link>
    </Card>
    <Candidates auth={auth} id={id} />
  </>
}

export default function TeamBuilder(auth: WorkflowSession) {
  const { projectId } = useParams()
  const id = parseId(projectId)
  const student = auth.identity.roles.includes('student')
  return <div className="team-builder">
    <PageHeader title={tr.nav.team} description="Projenizin beceri açıklarına göre uygun adayları inceleyin." />
    {student ? <>
      <div className="workflow-actions">
        {projectId && <Link className={buttonClass('ghost')} to="/team-builder">Proje seçimine dön</Link>}
        <Link className={buttonClass('outline')} to="/settings#recommendation-participation">Öneri katılım ayarları</Link>
      </div>
      {id ? <SelectedProject key={id} auth={auth} id={id} />
        : projectId ? <DataState state="empty" message="Bu proje kullanılamıyor." />
          : <ProjectSelection auth={auth} />}
    </> : <DataState state="denied" />}
  </div>
}
