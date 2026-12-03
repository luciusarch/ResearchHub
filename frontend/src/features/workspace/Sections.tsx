import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Badge, Card, DataState } from '../../components/ui/surfaces'
import { formatCount, formatDate } from '../../utils/format'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import { TEAM_PAGE, type Member } from './data'

type PageOperation = 'list_project_members' | 'list_project_milestones' | 'list_project_skills' | 'list_project_workload'
export const memberName = (id: string, members: readonly Member[]) => members.find((member) => member.user_id === id)?.display_name ?? `Üye #${id}`

export function useProjectPage<K extends PageOperation>(auth: WorkflowSession, id: string, operation: K, limit = PAGE_SIZE) {
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, operation, { path: { project_id: id }, query: { limit, offset: paging.offset } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const state = query.isError ? 'error' : query.data?.kind
  return {
    page, state, paging, query, retry: () => void query.refetch(),
    next: page && pageNext(page, paging.offset),
  }
}

export function SectionRows({ hasItems, state, retry, noun, children }: {
  hasItems?: boolean; state?: string; retry: () => void; noun: string; children: ReactNode
}) {
  if (hasItems === undefined) return <ReadState kind={state} missing="Bu bölüm bu kapsamda kullanılamıyor." retry={retry} />
  return hasItems ? children : <DataState state="empty" message={`Bu sayfada görüntülenebilir ${noun} bulunmuyor.`} />
}

const milestoneLabels = { open: 'Açık', done: 'Tamamlandı', cancelled: 'İptal edildi' }
export function Milestones({ auth, id }: { auth: WorkflowSession; id: string }) {
  const { page, state, retry, next, paging } = useProjectPage(auth, id, 'list_project_milestones')
  return <Card className="workflow-card">
    <h2>Kilometre Taşları</h2>
    <SectionRows hasItems={page && !!page.items.length} state={state} retry={retry} noun="kilometre taşı">
      <ul className="workspace-data">{page?.items.map((row) => <li key={row.id} className="workspace-row">
        <div className="workspace-between"><strong>{row.title}</strong><Badge>{milestoneLabels[row.status]}</Badge></div>
        <p><time dateTime={row.due_at}>{formatDate(row.due_at, true)}</time></p>
      </li>)}</ul>
    </SectionRows>
    {page && <Pagination count={page.items.length} noun="kilometre taşı" hasMore={page.has_more} next={next} paging={paging} />}
  </Card>
}

export function Skills({ auth, id }: { auth: WorkflowSession; id: string }) {
  const { page, state, retry, next, paging } = useProjectPage(auth, id, 'list_project_skills')
  return <Card className="workflow-card">
    <h2>Gerekli Beceriler</h2>
    <SectionRows hasItems={page && !!page.items.length} state={state} retry={retry} noun="beceri">
      <ul className="workspace-data">{page?.items.map((row) => <li key={row.skill_id} className="workspace-row">
        <strong>{row.label}</strong>
        <p>Gerekli seviye {formatCount(row.required_level)} · Gerekli kişi {formatCount(row.required_count)}</p>
      </li>)}</ul>
    </SectionRows>
    {page && <Pagination count={page.items.length} noun="beceri" hasMore={page.has_more} next={next} paging={paging} />}
  </Card>
}

export function Workload({ auth, id, members }: { auth: WorkflowSession; id: string; members: readonly Member[] }) {
  const { page, state, retry, next, paging } = useProjectPage(auth, id, 'list_project_workload')
  const rows = page?.items.filter((row) => row.project_id === id)
  return <Card className="workflow-card">
    <h2>Takım İş Yükü</h2>
    <p>Yetkili proje raporundaki görev adetleri.</p>
    <SectionRows hasItems={rows && !!rows.length} state={state} retry={retry} noun="iş yükü satırı">
      <table className="workspace-table">
        <caption className="sr-only">Takım görev iş yükü</caption>
        <thead><tr><th scope="col">Üye</th><th scope="col">Açık görev</th><th scope="col">Tamamlanan</th></tr></thead>
        <tbody>{rows?.map((row) => <tr key={row.user_id}>
          <th scope="row">{memberName(row.user_id, members)}</th><td>{formatCount(row.open_count)}</td><td>{formatCount(row.done_count)}</td>
        </tr>)}</tbody>
      </table>
    </SectionRows>
    {page && <Pagination count={rows?.length ?? 0} noun="üye" hasMore={page.has_more} next={next} paging={paging} />}
  </Card>
}

export function memberPage(auth: WorkflowSession, id: string, offset = 0) {
  return workflowRead(auth, 'list_project_members', { path: { project_id: id }, query: { limit: TEAM_PAGE, offset } })
}
