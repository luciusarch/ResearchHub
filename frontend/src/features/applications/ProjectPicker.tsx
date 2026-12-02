import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import type { ApiSchemas } from '../../api/generated'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert, DataState } from '../../components/ui/surfaces'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, searchValue, workflowRead, type WorkflowSession } from '../opportunities/data'

export function matchesOpportunity(project: ApiSchemas['Project'], opportunityId: string) {
  return project.opportunity_id === opportunityId && (project.status === 'active' || project.status === 'planning')
}

export function ProjectPicker({ auth, opportunityId, selected, choose }: {
  auth: WorkflowSession; opportunityId: string; selected?: string; choose: (id?: string) => void
}) {
  const paging = useOffsets()
  const [q, setSearch] = useState<string>()
  const [invalid, setInvalid] = useState(false)
  const query = useQuery(workflowRead(auth, 'list_projects', { query: { limit: PAGE_SIZE, offset: paging.offset, q } }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const projects = page?.items.filter((project) => matchesOpportunity(project, opportunityId))

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = searchValue(String(new FormData(event.currentTarget).get('project-query') ?? ''), 120)
    setInvalid(value === null)
    if (value === null) return
    paging.reset()
    setSearch(value)
  }

  return <>
    <form className="workflow-actions" onSubmit={search}>
      <FormField id="project-query" label="Proje başlığıyla ara"><Input id="project-query" name="project-query" type="search" maxLength={120} /></FormField>
      <Button type="submit" variant="outline">Projeleri ara</Button>
    </form>
    {invalid && <Alert>Proje araması geçersiz.</Alert>}
    {page && projects ? <>
      {projects.length || selected ? <FormField id="submission-project" label="Fırsata bağlı proje">
        <select className="input workflow-select" id="submission-project" value={selected ?? ''} onChange={(event) => choose(event.target.value || undefined)}>
          <option value="">Bir proje seçin</option>
          {selected && !projects.some(({ id }) => id === selected) && <option value={selected}>Seçili proje #{selected}</option>}
          {projects.map((project) => <option key={project.id} value={project.id}>{project.title}</option>)}
        </select>
      </FormField> : <DataState state="empty" message="Bu sayfada fırsata bağlı, planlanan veya aktif proje yok. Proje araması veya diğer sayfaları kullanabilirsiniz." />}
      <Pagination count={projects.length} noun="bağlı proje" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind} missing="Projeler bu kapsamda kullanılamıyor." retry={() => void query.refetch()} />}
  </>
}
