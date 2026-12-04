import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert, Card, PageHeader } from '../../components/ui/surfaces'
import { parseId } from '../../utils/identifier'
import { NotFound } from '../../pages/Foundation'
import { AnalyticsDetail, MentorWorkload } from './AnalyticsDetail'
import { available, Stale } from './readState'
import { FinanceValues, ProjectValues, rate, unavailable, type ProjectReport } from './values'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, searchValue, workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels } from '../workspace/data'
import '../opportunities/workflow.css'
import './analytics.css'

function Overview({ auth }: { auth: WorkflowSession }) {
  const query = useQuery(workflowRead(auth, 'get_analytics_summary', {}))
  const summary = available(query)
  if (!summary) return <Card><ReadState kind={query.isError ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind}
    missing={unavailable} retry={() => void query.refetch()} /></Card>
  const status = (Object.keys(projectLabels) as Array<keyof typeof projectLabels>)
    .map((key) => ({ label: projectLabels[key], count: summary.projects_by_status[key] ?? 0 }))
  return <>
    <Card className="workflow-card analytics-overview">
      <div className="workflow-actions"><h2>Tüm yetkili projeler</h2>
        <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>Özeti yenile</Button></div>
      <Stale query={query} />
      <dl className="analytics-values">
        <div><dt>Yetkili projeler</dt><dd>{summary.project_count}</dd></div>
        <div><dt>Genel görev ilerlemesi</dt><dd>{rate(summary.progress_pct)} · {summary.done_count} / {summary.eligible_count} görev</dd></div>
        <div><dt>Başvuru kabul oranı</dt><dd>{rate(summary.acceptance_pct)} · {summary.accepted_count} / {summary.application_count} başvuru</dd></div>
        <div><dt>Yetkili başvurular</dt><dd>{summary.application_count}</dd></div>
        <div><dt>İlerleme kapsamı</dt><dd>{summary.progress_project_count} / {summary.project_count} proje</dd></div>
        <div><dt>Başarı kapsamı</dt><dd>{summary.success_project_count} / {summary.project_count} proje</dd></div>
        <div><dt>Finans kapsamı</dt><dd>{summary.finance_project_count} / {summary.project_count} proje</dd></div>
      </dl>
      <h3>Proje durumu dağılımı</h3>
      {summary.project_count > 0 ? <>
        <div aria-hidden="true" className="analytics-chart">
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={status} accessibilityLayer={false}><XAxis dataKey="label" /><YAxis allowDecimals={false} />
              <Bar dataKey="count" fill="#2563EB" isAnimationActive={false} /></BarChart>
          </ResponsiveContainer>
        </div>
        <dl className="analytics-values">{status.map(({ label, count }) => <div key={label}><dt>{label}</dt><dd>{count}</dd></div>)}</dl>
      </> : <p>Veri yok</p>}
    </Card>
    <Card className="workflow-card">
      <h2>Para birimine göre finans</h2>
      {summary.finance_by_currency.length === 0 && <p>{unavailable}</p>}
      {summary.finance_by_currency.map((report) => <section key={report.currency}>
        <h3>{report.currency} · {report.project_count} proje</h3>
        <FinanceValues report={report} currency={report.currency} />
      </section>)}
    </Card>
  </>
}

function Projects({ auth }: { auth: WorkflowSession }) {
  const paging = useOffsets()
  const [q, setQuery] = useState<string>()
  const [status, setStatus] = useState<ProjectReport['status']>()
  const [invalid, setInvalid] = useState(false)
  const query = useQuery(workflowRead(auth, 'list_analytics_projects', { query: { q, status, limit: PAGE_SIZE, offset: paging.offset } }))
  const page = available(query)
  return <Card className="workflow-card analytics-collection">
    <h2>Proje raporları</h2>
    <form aria-label="Proje filtreleri" className="workflow-actions" onSubmit={(event) => {
      event.preventDefault()
      const value = searchValue(String(new FormData(event.currentTarget).get('title') ?? ''), 120)
      setInvalid(value === null)
      if (value !== null) { setQuery(value); paging.reset() }
    }}>
      <FormField id="analytics-title" label="Proje başlığı">
        <Input id="analytics-title" name="title" type="search" maxLength={120} />
      </FormField>
      <FormField id="analytics-status" label="Proje durumu">
        <select id="analytics-status" className="input" value={status ?? ''} onChange={(event) => {
          setStatus((event.target.value || undefined) as ProjectReport['status'] | undefined)
          paging.reset()
        }}>
          <option value="">Tüm durumlar</option>
          {Object.entries(projectLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </FormField>
      <Button type="submit">Ara</Button>
      <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>Projeleri yenile</Button>
    </form>
    {invalid && <Alert>Arama metnini kontrol edin.</Alert>}
    {page ? <>
      <Stale query={query} />
      <p>Gösterilen proje sayısı {page.items.length}</p>
      <PageComparison items={page.items} />
      {page.items.length === 0 && <p>Veri yok</p>}
      <ul className="analytics-projects">{page.items.map((report) => <li key={report.id}>
        <h3><Link to={'/analytics/' + report.id}>{report.title}</Link></h3>
        <ProjectValues report={report} />
      </li>)}</ul>
      <Pagination count={page.items.length} noun="proje" hasMore={page.has_more}
        next={pageNext(page, paging.offset)} paging={paging} disabled={query.isFetching} />
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind} missing={unavailable}
      retry={() => void query.refetch()} />}
  </Card>
}

function PageComparison({ items }: { items: ProjectReport[] }) {
  const values = items.flatMap((item) => {
    const percent = item.progress_pct
    if (percent === null || !/^\d{1,3}\.\d{2}$/.test(percent) || Number(percent) > 100) return []
    return [{ id: item.id, title: item.title, label: rate(percent), value: Number(percent) }]
  })
  return <section aria-label="Bu sayfadaki proje ilerlemeleri">
    <h3>Bu sayfadaki proje ilerlemeleri</h3>
    {values.length === 0 ? <p>Veri yok</p> : <ul className="analytics-comparison">{values.map((row) => <li key={row.id}>
      <span>{row.title} · {row.label}</span>
      <meter min={0} max={100} value={row.value} aria-label={row.title + ' ilerlemesi'} aria-valuetext={row.label} />
    </li>)}</ul>}
  </section>
}

export default function AnalyticsCenter(auth: WorkflowSession) {
  const { projectId } = useParams()
  const { pathname } = useLocation()
  const id = parseId(projectId)
  if (projectId !== undefined && (!id || pathname !== '/analytics/' + id)) return <NotFound href="/analytics" />
  const mentor = auth.identity.roles.includes('advisor') || auth.identity.roles.includes('coordinator')
  return <div className="workflow analytics">
    {id ? <AnalyticsDetail key={id} auth={auth} id={id} /> : <>
      <PageHeader title="Analitik ve Başarı Raporları" />
      <Overview auth={auth} />
      <Projects auth={auth} />
      {mentor && <MentorWorkload auth={auth} />}
    </>}
  </div>
}
