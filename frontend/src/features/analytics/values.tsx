import type { ApiSchemas } from '../../api/generated'
import { formatMoney, formatPercent } from '../../utils/format'
import { projectLabels } from '../workspace/data'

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
