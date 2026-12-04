import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, FormField } from '../../components/ui/controls'
import { Badge, Card, DataState } from '../../components/ui/surfaces'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels } from '../workspace/data'
import { checkedMentorPage, checkedSessions, formatMentorTime, MENTOR_ZONE, sessionLabels, type SessionWindow } from './data'

export function AdvisorActivity({ auth }: { auth: WorkflowSession }) {
  const assignments = useOffsets()
  const sessions = useOffsets()
  const [window, setWindow] = useState<SessionWindow>('upcoming')
  const [selectedProjectId, setSelectedProjectId] = useState('')
  const assignmentQuery = useQuery({
    ...workflowRead(auth, 'list_mentor_assigned_projects', { query: { limit: PAGE_SIZE, offset: assignments.offset } }),
    select: (data) => data.kind === 'ready' ? { kind: 'ready' as const, value: checkedMentorPage(data.value, assignments.offset) } : data,
  })
  const sessionQuery = useQuery({
    ...workflowRead(auth, 'list_managed_mentor_sessions', { query: { limit: PAGE_SIZE, offset: sessions.offset, window } }),
    select: (data) => data.kind === 'ready'
      ? { kind: 'ready' as const, value: checkedSessions(data.value, sessions.offset, String(auth.identity.id), window) } : data,
  })
  const assigned = !assignmentQuery.isError && assignmentQuery.data?.kind === 'ready' ? assignmentQuery.data.value : undefined
  const selectedProject = assigned?.items.find((project) => project.project_id === selectedProjectId)
  const records = !sessionQuery.isError && sessionQuery.data?.kind === 'ready' ? sessionQuery.data.value : undefined

  return <>
    <Card className="workflow-card">
      <div className="mentor-heading">
        <h2>Atandığım projeler</h2>
        <Button variant="outline" disabled={assignmentQuery.isFetching} onClick={() => void assignmentQuery.refetch()}>Atamaları yenile</Button>
      </div>
      {assigned ? <>
        {assigned.items.length > 0 && <FormField id="mentor-assigned-project" label="Atandığım projeyi seç">
          <select className="input" id="mentor-assigned-project" value={selectedProject?.project_id ?? ''}
            onChange={(event) => setSelectedProjectId(event.currentTarget.value)}>
            <option value="">Proje seçin</option>
            {assigned.items.map((project) => <option key={project.project_id} value={project.project_id}>{project.title}</option>)}
          </select>
        </FormField>}
        {assigned.items.length ? <ul className="mentor-rows">
          {assigned.items.map((project) => <li key={project.project_id} className="mentor-heading">
            <Link to={'/mentors/' + project.project_id}>{project.title}</Link>
            <Badge>{projectLabels[project.status]}</Badge>
          </li>)}
        </ul> : <DataState state="empty" message="Bu sayfada güncel danışman atamanız bulunmuyor." />}
        <Pagination count={assigned.items.length} noun="atama" hasMore={assigned.has_more}
          next={pageNext(assigned, assignments.offset)} paging={assignments} disabled={assignmentQuery.isFetching} />
      </> : <ReadState kind={assignmentQuery.isError || assignmentQuery.data?.kind === 'ready' ? 'error' : assignmentQuery.data?.kind}
        missing="Danışman atamaları görüntülenemiyor." retry={() => void assignmentQuery.refetch()} />}
    </Card>
    <Card className="workflow-card">
      <div className="mentor-heading">
        <div><h2>Görüşmelerim</h2><p>Saat dilimi {MENTOR_ZONE}</p></div>
        <div className="workflow-actions">
          <FormField id="mentor-session-window" label="Görüşme aralığı">
            <select className="input" id="mentor-session-window" value={window} onChange={(event) => {
              setWindow(event.currentTarget.value === 'all' ? 'all' : 'upcoming')
              sessions.reset()
            }}><option value="upcoming">Yaklaşan</option><option value="all">Tümü</option></select>
          </FormField>
          <Button variant="outline" disabled={sessionQuery.isFetching} onClick={() => void sessionQuery.refetch()}>Görüşmeleri yenile</Button>
        </div>
      </div>
      {records ? <>
        {records.items.length ? <ul className="mentor-rows" aria-label="Görüşmelerim">
          {records.items.map((item) => <li key={item.id}>
            <div className="mentor-heading">
              <h3>Görüşme #{item.id}</h3>
              <Badge tone={item.status === 'completed' ? 'good' : 'neutral'}>{sessionLabels[item.status]}</Badge>
            </div>
            <div className="mentor-heading">
              <time dateTime={item.scheduled_at}>{formatMentorTime(item.scheduled_at)}</time>
              <Link to={'/mentors/' + item.project_id}>Proje geri bildirimi</Link>
            </div>
            {item.feedback !== null && <p className="mentor-feedback">{item.feedback}</p>}
          </li>)}
        </ul> : <DataState state="empty" message="Bu aralıkta görüntülenebilen görüşme bulunmuyor." />}
        <Pagination count={records.items.length} noun="görüşme" hasMore={records.has_more}
          next={pageNext(records, sessions.offset)} paging={sessions} disabled={sessionQuery.isFetching} />
      </> : <ReadState kind={sessionQuery.isError || sessionQuery.data?.kind === 'ready' ? 'error' : sessionQuery.data?.kind}
        missing="Görüşmeler görüntülenemiyor." retry={() => void sessionQuery.refetch()} />}
    </Card>
  </>
}
