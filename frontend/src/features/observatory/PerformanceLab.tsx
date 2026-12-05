import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { ApiSchemas } from '../../api/generated'
import { Button } from '../../components/ui/controls'
import { ReadState } from '../opportunities/controls'
import { workflowRead, type WorkflowSession } from '../opportunities/data'

type Case = ApiSchemas['BenchCase']
type Plan = ApiSchemas['PlanNode']

const scales = { small: '1.000 görev', medium: '10.000 görev', large: '100.000 görev' } as const
const distributions = { balanced: 'Dengeli', skewed: 'Çarpık' } as const
const workloads = ['Q01', 'Q01K', 'Q01R', 'Q02', 'Q03', 'Q04', 'Q04R', 'Q05', 'Q06', 'Q07', 'Q08', 'Q09', 'Q10', 'Q11'] as const
const configurations = ['baseline', 'optimized', 'application', 'audit_brin', 'audit_btree', 'expense', 'kanban',
  'member', 'membership', 'mentor', 'opportunity', 'page', 'skill'] as const
const display = (value: number | null | undefined) => value == null ? 'Ölçüm yok'
  : new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 3 }).format(value)

function PlanTree({ node, root = false }: { node: Plan; root?: boolean }) {
  const metrics = [
    ['Tahmini satır', node.plan_rows], ['Gerçek satır', node.actual_rows], ['Tekrar', node.loops],
    ['Başlangıç maliyeti', node.startup_cost], ['Toplam maliyet', node.total_cost],
    ['Paylaşılan isabet', node.shared_hit], ['Paylaşılan okuma', node.shared_read],
    ['Geçici okuma', node.temp_read], ['Geçici yazma', node.temp_written], ['Heap erişimi', node.heap_fetches],
  ] as const
  return <details open={root || undefined}>
    <summary>{node.node_type}{node.relation && ` · ${node.relation}`}{node.index && ` · ${node.index}`}</summary>
    <dl className="observatory-metrics">{metrics.filter(([, value]) => value != null).map(([label, value]) =>
      <div key={label}><dt>{label}</dt><dd>{display(value)}</dd></div>)}</dl>
    <ul className="observatory-plan">{node.children.map((child, position) =>
      <li key={position}><PlanTree node={child} /></li>)}</ul>
  </details>
}

function PlanResult({ auth, id }: { auth: WorkflowSession; id: string }) {
  const query = useQuery(workflowRead(auth, 'get_observatory_plan', { path: { scenario_id: id } }))
  if (query.isError || query.data?.kind !== 'ready') return <ReadState kind={query.isError ? 'error' : query.data?.kind}
    missing="Senaryonun arşiv planı bulunamadı." retry={() => void query.refetch()} />
  const { root, case: item } = query.data.value
  return <section className="observatory-plan-section">
    <h3>Sorgu planı</h3>
    <p>{item.environment === 'cloud' ? 'Bulut' : 'Windows'} · {scales[item.scale]} · {distributions[item.distribution]} · {item.workload} · {item.configuration}</p>
    <p>Plan maliyeti, PostgreSQL’in tahmin birimidir. Seq Scan küçük bir tablo için uygun olabilir.</p>
    <PlanTree node={root} root />
  </section>
}

function Measurement({ item, onPlan }: { item: Case; onPlan: () => void }) {
  const comparison = [['Baseline', item.baseline_ms], ['Seçili yapılandırma', item.median_ms]] as const
  const longest = Math.max(item.baseline_ms, item.median_ms)
  return <li className="observatory-measurement">
    <h3>{item.workload} · {item.description}</h3>
    <p>{scales[item.scale]} · {distributions[item.distribution]} · {item.configuration}</p>
    <div aria-hidden="true">{comparison.map(([label, ms]) =>
      <div className="observatory-bar-row" key={label}><span>{label}</span>
        <span className="observatory-bar" style={{ width: `${longest > 0 ? 100 * ms / longest : 0}%` }} />
      </div>)}</div>
    <table className="observatory-table"><caption>Medyan çalışma süresi (ms)</caption>
      <tbody>{comparison.map(([label, ms]) => <tr key={label}><th scope="row">{label}</th><td>{display(ms)}</td></tr>)}</tbody>
    </table>
    <p>Hızlanma {display(item.speedup)}× · Süre azalması %{display(item.reduction_percent)} · {item.equivalent ? 'Sonuçlar eşdeğer' : 'Sonuçlar farklı'}</p>
    <p>Min {display(item.min_ms)} ms · Maks {display(item.max_ms)} ms · IQR {display(item.iqr_ms)} ms · Planlama {display(item.planning_ms)} ms</p>
    <p>Medyan paylaşılan tampon isabeti {display(item.shared_hit)} · Okuma {display(item.shared_read)}</p>
    {item.indexes.length > 0 && <ul>{item.indexes.map((index) => <li key={index.name}>
      {index.name} · {index.bytes} bayt · Kurulum {display(index.build_ms)} ms
    </li>)}</ul>}
    <Button variant="outline" onClick={onPlan}>Sorgu planını aç</Button>
  </li>
}

export function PerformanceLab({ auth }: { auth: WorkflowSession }) {
  const [environment, setEnvironment] = useState<Case['environment']>('cloud')
  const [scale, setScale] = useState<Case['scale']>('small')
  const [distribution, setDistribution] = useState<Case['distribution']>('balanced')
  const [workload, setWorkload] = useState<Case['workload']>('Q07')
  const [configuration, setConfiguration] = useState<Case['configuration']>('application')
  const [plan, setPlan] = useState<string>()
  const [offset, setOffset] = useState(0)
  const query = useQuery(workflowRead(auth, 'list_observatory_benchmarks', {
    query: { environment, scale, distribution, workload, configuration, limit: 10, offset },
  }))
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  const reset = () => { setPlan(undefined); setOffset(0) }
  return <>
    <h2>Performans laboratuvarı</h2>
    <p>Arşivlenmiş RH-011 · Sentetik veri, sıcak önbellek. Süreleri aynı ortamın baseline ölçümüyle karşılaştırın. İndeks eklemek her iş yükünü hızlandırmaz.</p>
    <div className="observatory-options">
      <label>Ortam <select value={environment} onChange={(e) => { setEnvironment(e.target.value as Case['environment']); reset() }}>
        <option value="cloud">Bulut</option><option value="windows">Windows</option></select></label>
      <label>Ölçek <select value={scale} onChange={(e) => { setScale(e.target.value as Case['scale']); reset() }}>
        {Object.entries(scales).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>Dağılım <select value={distribution} onChange={(e) => { setDistribution(e.target.value as Case['distribution']); reset() }}>
        {Object.entries(distributions).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>İş yükü <select value={workload} onChange={(e) => { setWorkload(e.target.value as Case['workload']); reset() }}>
        {workloads.map((value) => <option key={value}>{value}</option>)}</select></label>
      <label>İndeks yapılandırması <select value={configuration} onChange={(e) => { setConfiguration(e.target.value as Case['configuration']); reset() }}>
        {configurations.map((value) => <option key={value}>{value}</option>)}</select></label>
    </div>
    {page ? <>
      <p>PostgreSQL {page.experiment.postgres} · {page.experiment.datasets} veri kümesi · {page.experiment.read_blocks} okuma ve {page.experiment.write_blocks} yazma bloğu · Her blokta {page.experiment.warmups} ısınma, {page.experiment.repetitions} ölçüm · {page.experiment.workloads} iş yükü · {page.experiment.candidates} aday, {page.experiment.retained} kalıcı indeks</p>
      {page.items.length === 0 ? <p>Bu filtre bileşimi için arşiv ölçümü bulunamadı.</p> :
        <ul className="observatory-records">{page.items.map((item) => <Measurement key={item.scenario_key} item={item} onPlan={() => setPlan(item.scenario_key)} />)}</ul>}
      {page.next_offset != null && <Button variant="outline" onClick={() => { setPlan(undefined); setOffset(page.next_offset ?? 0) }}>Sonraki ölçümler</Button>}
      {offset > 0 && <Button variant="outline" onClick={reset}>İlk ölçümler</Button>}
      {plan && <PlanResult key={plan} auth={auth} id={plan} />}
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind}
      missing="Arşiv kanıtı kullanılamıyor." retry={() => void query.refetch()} />}
  </>
}
