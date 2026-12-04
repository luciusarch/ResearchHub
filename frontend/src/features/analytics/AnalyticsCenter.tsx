import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import type { ApiSchemas } from '../../api/generated'
import { Button, FormField, Input } from '../../components/ui/controls'
import { Alert, Card, PageHeader } from '../../components/ui/surfaces'
import { formatMoney, formatPercent } from '../../utils/format'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { PAGE_SIZE, pageNext, searchValue, workflowRead, type WorkflowSession } from '../opportunities/data'
import { projectLabels } from '../workspace/data'
import '../opportunities/workflow.css'
import './analytics.css'

export const unavailable = 'Yetkili rapor bulunamadı'
export const rate = (value: string | null) => value === null ? 'Veri yok' : formatPercent(value)
export type ProjectReport = ApiSchemas['AnalyticsProject']

export function FinanceValues({ report, currency }: {
  report: Pick<ProjectReport, 'allocated_amount' | 'approved_amount' | 'pending_amount' | 'remaining_amount'>; currency: string
}) {
  const item = (name: string, value: string | null) => <div><dt>{name}</dt><dd>{value === null ? unavailable : formatMoney(value, currency)}</dd></div>
  return <dl className="analytics-values">
    {item('Tahsis', report.allocated_amount)}
    {item('Onaylanan gider', report.approved_amount)}
    {item('Bekleyen gider', report.pending_amount)}
    {item('Kalan bakiye', report.remaining_amount)}
  </dl>
}

export function ProjectValues({ report }: { report: ProjectReport }) {
  return <>
    <p>{projectLabels[report.status]}</p>
    <p>Görev ilerlemesi {report.progress_pct === null ? unavailable : rate(report.progress_pct)}
      {report.eligible_count !== null && <> · {report.done_count} / {report.eligible_count} görev</>}</p>
    {report.application_count === null ? <p>Başarı · {unavailable}</p> : <>
      <p>{report.accepted_count} kabul / {report.application_count} başvuru</p>
      <p>{report.published_avg_score === null ? 'Değerlendirme yayımlanmamış' : 'Yayımlanmış değerlendirme puanı ' + report.published_avg_score}</p>
    </>}
    {report.currency === null ? <p>Finans · {unavailable}</p> : <>
      <h4>{report.currency}</h4>
      <FinanceValues report={report} currency={report.currency} />
      {report.allocated_amount === '0.00' ? <p>Tahsis sıfır</p> : report.utilization_pct !== null && <p>Bütçe kullanımı {rate(report.utilization_pct)}</p>}
    </>}
  </>
}

function Overview({ auth }: { auth: WorkflowSession }) {
  const query = useQuery(workflowRead(auth, 'get_analytics_summary', {}))
  const summary = query.data?.kind === 'ready' ? query.data.value : undefined
  if (!summary) return <Card><ReadState kind={query.isError ? 'error' : query.data?.kind}
    missing={unavailable} retry={() => void query.refetch()} /></Card>
  const status = (Object.keys(projectLabels) as Array<keyof typeof projectLabels>)
    .map((key) => ({ label: projectLabels[key], count: summary.projects_by_status[key] ?? 0 }))
  return <>
    <Card className="workflow-card">
      <div className="workflow-actions"><h2>Tüm yetkili projeler</h2>
        <Button variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>Özeti yenile</Button></div>
      {query.isError && <Alert>Özet güncellenemedi. Son doğrulanan değerler gösteriliyor.</Alert>}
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
            <BarChart data={status}><XAxis dataKey="label" /><YAxis allowDecimals={false} />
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
  const page = query.data?.kind === 'ready' ? query.data.value : undefined
  return <Card className="workflow-card">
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
      {query.isError && <Alert>Proje listesi güncellenemedi. Son doğrulanan değerler gösteriliyor.</Alert>}
      <p>Gösterilen proje sayısı {page.items.length}</p>
      {page.items.length === 0 && <p>Veri yok</p>}
      <ul className="analytics-projects">{page.items.map((report) => <li key={report.id}>
        <h3><Link to={'/projects/' + report.id}>{report.title}</Link></h3>
        <ProjectValues report={report} />
      </li>)}</ul>
      <Pagination count={page.items.length} noun="proje" hasMore={page.has_more}
        next={pageNext(page, paging.offset)} paging={paging} disabled={query.isFetching} />
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind} missing={unavailable}
      retry={() => void query.refetch()} />}
  </Card>
}

export default function AnalyticsCenter(auth: WorkflowSession) {
  return <div className="workflow analytics">
    <PageHeader title="Analitik ve Başarı Raporları" />
    <Overview auth={auth} />
    <Projects auth={auth} />
  </div>
}
