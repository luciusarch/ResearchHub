import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api/http'
import { privateScope } from '../../app/queryClient'
import { Button, FormField } from '../../components/ui/controls'
import { Alert, Badge, Card, DataState } from '../../components/ui/surfaces'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels, writeFailure } from '../workspace/data'
import { findAssignment, targetProject, type Intent } from './commands'
import { MentorEditor, MentorSaveNotice } from './MentorEditor'
import { useMentorWrites } from './useMentorWrites'
import { checkedMentorPage, checkedSessions, formatMentorTime, MENTOR_ZONE, sessionLabels, type SessionWindow } from './data'

export function AdvisorActivity({ auth, reloadWorkload }: { auth: WorkflowSession; reloadWorkload: () => Promise<boolean> }) {
  const client = useQueryClient()
  const base = [...privateScope, auth.generation]
  const [hiddenProjects, setHiddenProjects] = useState<string[]>([])
  const verifiedProject = useRef<string>(undefined)
  const [probe, setProbe] = useState<{ id: string; offset: number }>()
  const assignments = useOffsets()
  const sessions = useOffsets()
  const [window, setWindow] = useState<SessionWindow>('upcoming')
  const [selectedProjectId, setSelectedProjectId] = useState('')
  const assignmentQuery = useQuery({
    ...workflowRead(auth, 'list_mentor_assigned_projects', { query: { limit: PAGE_SIZE, offset: assignments.offset } }),
    refetchInterval: 15_000,
    select: (data) => data.kind === 'ready' ? { kind: 'ready' as const, value: checkedMentorPage(data.value, assignments.offset) } : data,
  })
  const sessionQuery = useQuery({
    ...workflowRead(auth, 'list_managed_mentor_sessions', { query: { limit: PAGE_SIZE, offset: sessions.offset, window } }),
    refetchInterval: 15_000,
    select: (data) => data.kind === 'ready'
      ? { kind: 'ready' as const, value: checkedSessions(data.value, sessions.offset, String(auth.identity.id), window) } : data,
  })
  const assigned = !assignmentQuery.isError && assignmentQuery.data?.kind === 'ready' ? assignmentQuery.data.value : undefined
  const selectedProject = assigned?.items.find((project) => project.project_id === selectedProjectId)
  const records = sessionQuery.isFetchedAfterMount && !sessionQuery.isError && sessionQuery.data?.kind === 'ready'
    ? sessionQuery.data.value : undefined
  const assignmentDenied = assignmentQuery.data?.kind === 'denied' || assignmentQuery.data?.kind === 'missing'
  const rows = (records?.items ?? []).filter((item) => !assignmentDenied && !hiddenProjects.includes(item.project_id))
  const position = { offset: sessions.offset, window }
  const proof = useQuery({
    queryKey: [...base, 'mentor-write-assignment', probe],
    queryFn: ({ signal }) => {
      if (!probe) throw new ApiError('cancelled')
      return findAssignment(auth, probe.id, probe.offset, signal)
    },
    enabled: !!probe,
    refetchInterval: 15_000,
    refetchOnMount: 'always',
  })

  function loseProject(projectId: string) {
    setHiddenProjects((projects) => projects.includes(projectId) ? projects : [...projects, projectId])
    setSelectedProjectId((selected) => selected === projectId ? '' : selected)
    setProbe(undefined)
    verifiedProject.current = undefined
    const managed = [...base, 'list_managed_mentor_sessions']
    client.removeQueries({ queryKey: managed, type: 'inactive' })
    client.removeQueries({ queryKey: [...base, 'list_completed_mentor_feedback', { path: { project_id: projectId } }] })
    client.removeQueries({ queryKey: [...base, 'mentor-write-assignment'], type: 'inactive' })
    void client.resetQueries({ queryKey: managed })
    void assignmentQuery.refetch()
  }

  const flow = useMentorWrites(auth, {
    position, reloadWorkload, loseProject,
    reloadSessions: async () => {
      const fresh = await sessionQuery.refetch()
      return !fresh.isError && fresh.data?.kind === 'ready' ? fresh.data.value : undefined
    },
  })
  const intentProject = flow.intent && targetProject(flow.intent)
  const sessionDenied = sessionQuery.data?.kind === 'denied' || sessionQuery.data?.kind === 'missing'
  const probeLost = !proof.isFetching && (proof.data?.kind === 'missing' || writeFailure(proof.error) === 'denied')
  const activeProbeLost = probeLost && probe?.id === intentProject
  const revoke = flow.revoke
  useEffect(() => {
    if (proof.data?.kind === 'found') verifiedProject.current = proof.data.item.project_id
    if (intentProject && (assignmentDenied || sessionDenied || activeProbeLost)) {
      revoke(intentProject)
    } else if (probe?.id && probeLost && verifiedProject.current === probe.id) {
      revoke(probe.id)
    }
  }, [activeProbeLost, assignmentDenied, intentProject, probe?.id, probeLost, proof.data, revoke, sessionDenied])
  useEffect(() => {
    if (assignmentDenied || sessionDenied) {
      client.removeQueries({ queryKey: [...privateScope, auth.generation, 'list_managed_mentor_sessions'], type: 'inactive' })
    }
  }, [assignmentDenied, sessionDenied, auth.generation, client])

  const assignmentReady = !!assigned && !assignmentQuery.isFetching && !assignmentQuery.isStale
  const sessionReady = !!records && !sessionQuery.isFetching && !sessionQuery.isStale
  const verified = !proof.isError && !proof.isFetching && !proof.isStale && proof.data?.kind === 'found' ? proof.data : undefined

  function assignmentOffset(projectId: string) {
    if (hiddenProjects.includes(projectId) || assignmentDenied || sessionDenied) return undefined
    if (probe?.id === projectId && probeLost) return undefined
    if (assignmentReady && assigned?.items.some((project) => project.project_id === projectId)) return assignments.offset
    return verified?.item.project_id === projectId ? verified.offset : undefined
  }

  function open(source: HTMLButtonElement, intent: Intent) {
    setProbe({ id: targetProject(intent), offset: intent.assignmentOffset })
    flow.open(source, intent)
  }

  const switchToAll = () => { setWindow('all'); sessions.reset() }

  return <>
    {flow.scopeNotice && <Alert>Bu işlem için güncel yazma kapsamı yok. İlgili görüşmeler gizlendi.</Alert>}
    <MentorSaveNotice flow={flow} rows={rows} showAll={switchToAll} />
    <Card className="workflow-card">
      <div className="mentor-heading">
        <h2>Atandığım projeler</h2>
        <Button variant="outline" disabled={assignmentQuery.isFetching || flow.busy} onClick={async () => {
          const fresh = await assignmentQuery.refetch()
          if (!fresh.isError && fresh.data?.kind === 'ready') {
            const restored = fresh.data.value.items
            await sessionQuery.refetch()
            setHiddenProjects((projects) => projects.filter((id) => !restored.some((project) => project.project_id === id)))
          }
        }}>Atamaları yenile</Button>
      </div>
      {assigned ? <>
        {assignmentQuery.isStale && <p role="status">Atama bilgisi güncel olana kadar görüşme işlemleri bekler.</p>}
        {assigned.items.length > 0 && <FormField id="mentor-assigned-project" label="Atandığım projeyi seç">
          <select className="input" id="mentor-assigned-project" value={selectedProject?.project_id ?? ''}
            onChange={(event) => setSelectedProjectId(event.currentTarget.value)}>
            <option value="">Proje seçin</option>
            {assigned.items.map((project) => <option key={project.project_id} value={project.project_id}>{project.title}</option>)}
          </select>
        </FormField>}
        {selectedProject && <div className="workflow-actions">
          <Button disabled={flow.busy || !assignmentReady || assignmentOffset(selectedProject.project_id) === undefined}
            onClick={(event) => open(event.currentTarget, { kind: 'schedule', projectId: selectedProject.project_id,
              title: selectedProject.title, assignmentOffset: assignments.offset })}>Görüşme planla</Button>
        </div>}
        {assigned.items.length ? <ul className="mentor-rows">
          {assigned.items.map((project) => <li key={project.project_id} className="mentor-heading">
            <Link to={'/mentors/' + project.project_id}>{project.title}</Link>
            <Badge>{projectLabels[project.status]}</Badge>
          </li>)}
        </ul> : <DataState state="empty" message="Bu sayfada güncel danışman atamanız bulunmuyor." />}
        <Pagination count={assigned.items.length} noun="atama" hasMore={assigned.has_more}
          next={pageNext(assigned, assignments.offset)} paging={assignments} disabled={assignmentQuery.isFetching || flow.busy} />
      </> : <ReadState kind={assignmentQuery.isError || assignmentQuery.data?.kind === 'ready' ? 'error' : assignmentQuery.data?.kind}
        missing="Danışman atamaları görüntülenemiyor." retry={() => void assignmentQuery.refetch()} />}
    </Card>
    <Card className="workflow-card">
      <div className="mentor-heading">
        <div><h2>Görüşmelerim</h2><p>Saat dilimi {MENTOR_ZONE}</p></div>
        <div className="workflow-actions">
          <FormField id="mentor-session-window" label="Görüşme aralığı">
            <select className="input" id="mentor-session-window" value={window} disabled={flow.busy} onChange={(event) => {
              setWindow(event.currentTarget.value === 'all' ? 'all' : 'upcoming')
              sessions.reset()
            }}><option value="upcoming">Yaklaşan</option><option value="all">Tümü</option></select>
          </FormField>
          <Button variant="outline" disabled={sessionQuery.isFetching || flow.busy} onClick={() => void sessionQuery.refetch()}>Görüşmeleri yenile</Button>
        </div>
      </div>
      {records && !assignmentDenied ? <>
        {sessionQuery.isStale && <p role="status">Görüşme listesi güncel olana kadar düzenleme işlemleri bekler.</p>}
        {rows.length ? <ul className="mentor-rows" aria-label="Görüşmelerim">
          {rows.map((item) => {
            const offset = assignmentOffset(item.project_id)
            return <li key={item.id}>
              <div className="mentor-heading">
                <h3>Görüşme #{item.id}</h3>
                <Badge tone={item.status === 'completed' ? 'good' : 'neutral'}>{sessionLabels[item.status]}</Badge>
              </div>
              <div className="mentor-heading">
                <time dateTime={item.scheduled_at}>{formatMentorTime(item.scheduled_at)}</time>
                <Link to={'/mentors/' + item.project_id}>Proje geri bildirimi</Link>
              </div>
              {item.feedback !== null && <p className="mentor-feedback">{item.feedback}</p>}
              {item.status === 'scheduled' && <div className="workflow-actions">
                {offset !== undefined ? (['reschedule', 'complete', 'cancel'] as const).map((kind) => (
                  <Button key={kind} variant="outline" disabled={!sessionReady || flow.busy} onClick={(event) =>
                    open(event.currentTarget, { kind, session: item, assignmentOffset: offset, position })}>
                    {{ reschedule: 'Yeniden planla', complete: 'Tamamla', cancel: 'Görüşmeyi iptal et' }[kind]}
                  </Button>
                )) : <Button variant="outline" disabled={!sessionReady || flow.busy || (probe?.id === item.project_id && proof.isFetching)}
                  onClick={() => {
                    if (probe?.id === item.project_id) void proof.refetch()
                    else setProbe({ id: item.project_id, offset: assignments.offset })
                  }}>Atamayı doğrula</Button>}
                {offset === undefined && probe?.id === item.project_id && !proof.isFetching &&
                  <p>Bu proje için güncel atama doğrulanamadı.</p>}
              </div>}
            </li>
          })}
        </ul> : <DataState state="empty" message="Bu aralıkta görüntülenebilen görüşme bulunmuyor." />}
        <Pagination count={rows.length} noun="görüşme" hasMore={records.has_more}
          next={pageNext(records, sessions.offset)} paging={sessions} disabled={sessionQuery.isFetching || flow.busy} />
      </> : <ReadState kind={assignmentDenied ? 'denied' : sessionQuery.isError ? 'error'
        : sessionQuery.data?.kind === 'ready' ? undefined : sessionQuery.data?.kind}
        missing="Görüşmeler görüntülenemiyor." retry={() => void sessionQuery.refetch()} />}
    </Card>
    {flow.intent && intentProject && !activeProbeLost && !assignmentDenied && !sessionDenied &&
      <MentorEditor flow={flow} intent={flow.intent} canWrite={assignmentOffset(intentProject) !== undefined} />}
  </>
}
