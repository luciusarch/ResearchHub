import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { ApiSchemas } from '../../api/generated'
import { Button } from '../../components/ui/controls'
import { Card, PageHeader } from '../../components/ui/surfaces'
import { ReadState } from '../opportunities/controls'
import { workflowRead, type WorkflowSession } from '../opportunities/data'
import { PerformanceLab } from './PerformanceLab'
import './observatory.css'

type Catalog = ApiSchemas['CatalogSnapshot']
const views = ['Genel bakış', 'Şema ve ER', 'Kısıtlar ve indeksler', 'SQL nesneleri', 'Performans laboratuvarı', 'Güvenlik ve RLS'] as const
type View = typeof views[number]

function Overview({ data }: { data: Catalog }) {
  const o = data.overview
  const counts = [
    ['Tablolar', o.tables], ['Dış anahtarlar', o.foreign_keys], ['İndeksler', o.indexes],
    ['Prosedürler', o.procedures], ['Görünümler', o.views], ['Fonksiyonlar', o.functions],
    ['PRIMARY KEY', o.primary_keys], ['UNIQUE', o.unique_constraints], ['NOT NULL', o.not_null],
    ['CHECK', o.checks], ['Kısıt tetikleyicileri', o.constraint_triggers], ['Kısmi tekil indeksler', o.partial_unique_indexes],
    ['RLS', o.rls_tables], ['FORCE RLS', o.force_rls_tables],
  ] as const
  return <>
    <h2>Canlı PostgreSQL kataloğu</h2>
    <p>PostgreSQL {o.postgres} · Alembic <code>{o.revision}</code></p>
    <p>Beklenen head <code>{o.expected_head}</code> · {o.at_head ? 'Eşleşiyor' : 'Revizyon farklı'}</p>
    <dl className="observatory-metrics">{counts.map(([label, count]) => <div key={label}><dt>{label}</dt><dd>{count}</dd></div>)}</dl>
    <p>Bu sayımlar izinli public uygulama nesnelerini kapsar. RH-011 deney ölçümleri Performans laboratuvarı bölümündedir.</p>
  </>
}

function Schema({ data }: { data: Catalog }) {
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState(data.tables[0]?.name)
  const [zoom, setZoom] = useState(100)
  const active = data.tables.find((table) => table.name === selected)
  const links = data.constraints.filter((item) => item.kind === 'FOREIGN KEY' && item.target_table &&
    (item.table_name === selected || item.target_table === selected))
  return <>
    <h2>Şema ve ER diyagramı</h2>
    <label>Tablo ara <input value={search} onChange={(event) => setSearch(event.target.value)} /></label>
    <nav aria-label="Tablolar" className="observatory-options">
      {data.tables.filter(({name}) => name.includes(search.trim().toLowerCase())).map(({name}) =>
        <Button key={name} variant="outline" aria-pressed={name === selected} onClick={() => setSelected(name)}>{name}</Button>)}
    </nav>
    {active && <>
      <h3><code>public.{active.name}</code></h3>
      <p>{active.description}</p>
      <label>Yakınlaştır <select value={zoom} onChange={(event) => setZoom(Number(event.target.value))}>
        {[85, 100, 125].map((value) => <option key={value} value={value}>{value}%</option>)}
      </select></label>
      <div role="group" className="observatory-diagram" style={{ fontSize: `${zoom}%` }} aria-label="Seçili tablonun dış anahtar diyagramı">
        {links.map((link) => <div key={`${link.table_name}.${link.name}`}>
          <Button variant="outline" aria-pressed={selected === link.table_name} onClick={() => setSelected(link.table_name)}>{link.table_name}</Button>
          <span>FK →</span>
          <Button variant="outline" aria-pressed={selected === link.target_table} onClick={() => { if (link.target_table) setSelected(link.target_table) }}>{link.target_table}</Button>
        </div>)}
        {links.length === 0 && <p>Seçili tablo için izinli dış anahtar ilişkisi bulunamadı.</p>}
      </div>
      <details><summary>Metinsel ilişki listesi</summary>
        <ul>{links.map((link) => <li key={`${link.table_name}.${link.name}`}>
          public.{link.table_name} ({link.columns.join(', ')}) → public.{link.target_table} ({link.target_columns.join(', ')})
        </li>)}</ul>
      </details>
      <table className="observatory-table">
        <caption>Sütunlar ve anahtar üyeliği</caption>
        <thead><tr><th scope="col">Sütun</th><th scope="col">Tür</th><th scope="col">Kısıtlar</th></tr></thead>
        <tbody>{active.columns.map((column) => <tr key={column.name}><th scope="row">{column.name}</th>
          <td>{column.data_type}</td><td>{[
            column.primary_key && 'PK', column.foreign_key && 'FK', column.unique_single && 'UNIQUE',
            column.nullable ? 'NULL' : 'NOT NULL',
          ].filter(Boolean).join(' · ')}</td></tr>)}</tbody>
      </table>
    </>}
  </>
}

function Constraints({ data }: { data: Catalog }) {
  const [filter, setFilter] = useState('')
  const [index, setIndex] = useState('')
  return <>
    <h2>Kısıtlar ve indeksler</h2>
    <label>Kısıt türü <select value={filter} onChange={(event) => setFilter(event.target.value)}>
      <option value="">Tümü</option>
      {Array.from(new Set(data.constraints.map((row) => row.kind))).sort().map((k) => <option key={k}>{k}</option>)}
    </select></label>
    <ul className="observatory-records">{data.constraints.filter((row) => row.kind === filter || !filter)
      .map((row) => <li key={`${row.table_name}.${row.kind}.${row.name}`}>
        <strong>{row.kind}</strong> · {row.table_name}.{row.name} ({row.columns.join(', ')})
        {row.target_table && <> → {row.target_table} ({row.target_columns.join(', ')})</>}
        {row.deferrable && (row.initially_deferred ? ' · Başlangıçta ertelenmiş' : ' · Ertelenebilir')}
      </li>)}</ul>
    <h3>İndeksler</h3>
    <label>İndeks filtresi <select value={index} onChange={(event) => setIndex(event.target.value)}>
      <option value="">Tümü</option><option value="partial">Kısmi</option><option value="unique">Tekil</option>
      <option value="benchmark">RH-011’de kalıcılaştırılan</option>
    </select></label>
    <ul className="observatory-records">{data.indexes.filter((row) => !index || (index === 'partial' && row.partial) ||
      (index === 'unique' && row.unique) || (index === 'benchmark' && row.rh011_retained)).map((row) => <li key={row.name}>
        <strong>{row.name}</strong> · {row.table_name} · {row.method} · {row.columns.map((col) => col ?? 'ifade').join(', ')}
        {' · '}{row.bytes == null ? 'Boyut bilinmiyor' : `${row.bytes} bayt`}{row.partial && ' · Kısmi'}
        {row.primary && ' · PK'}{row.unique && ' · Tekil'}{!row.valid && ' · Geçersiz'}{!row.ready && ' · Hazır değil'}
      </li>)}</ul>
  </>
}

function Objects({ data }: { data: Catalog }) {
  const [kind, setKind] = useState('procedure')
  return <>
    <h2>SQL nesneleri</h2>
    <label>Nesne türü <select value={kind} onChange={(event) => setKind(event.target.value)}>
      <option value="procedure">Prosedür</option><option value="view">Görünüm</option><option value="function">UDF</option>
    </select></label>
    <ul className="observatory-records">{data.objects.filter((row) => row.kind === kind).map((row) => {
      const signature = row.parameters.map((parameter) => `${parameter.mode} ${parameter.data_type}`).join(', ')
      return <li key={`${row.name}(${signature})`}><strong>public.{row.name}</strong>
        {kind !== 'view' && <> ({signature})</>}{row.return_type && <> → {row.return_type}</>}
        {' · '}{row.security_definer ? 'DEFINER' : 'INVOKER'} · {row.criterion} · {row.module}
        <p>{row.description}</p>
      </li>
    })}</ul>
  </>
}

function Security({ data }: { data: Catalog }) {
  const [table, setTable] = useState('')
  return <>
    <h2>Güvenlik ve RLS</h2>
    <p>Gözlemevi etkin uygulama yöneticilerine açıktır. PostgreSQL çalışma zamanı ayrı kısıtlı LOGIN kimliklerine ve NOLOGIN sahip rollerine dayanır.</p>
    <ul className="observatory-records">{data.security.roles.map((role) => <li key={role.name}>
      {role.name} · {role.login ? 'LOGIN' : 'NOLOGIN'} · {role.bypass_rls ? 'BYPASSRLS' : 'NOBYPASSRLS'}
    </li>)}</ul>
    <label>Politika tablosu <select value={table} onChange={(event) => setTable(event.target.value)}>
      <option value="">Tümü</option>{data.tables.map((row) => <option key={row.name}>{row.name}</option>)}
    </select></label>
    <ul className="observatory-records">{data.tables.filter((row) => !table || row.name === table).map((row) =>
      <li key={row.name}><strong>{row.name}</strong> · {row.rls ? 'RLS etkin' : 'RLS kapalı'} · {row.force_rls ? 'FORCE RLS' : 'FORCE RLS kapalı'}
        <ul>{data.security.policies.filter((rule) => rule.table_name === row.name).map((rule) =>
          <li key={rule.name}>{rule.command} · {rule.name}</li>)}</ul>
      </li>)}</ul>
  </>
}

function CatalogSection({ auth, view }: { auth: WorkflowSession; view: View }) {
  const query = useQuery(workflowRead(auth, 'get_observatory_catalog', {}))
  if (query.isError || query.data?.kind !== 'ready') return <ReadState kind={query.isError ? 'error' : query.data?.kind}
    missing="Canlı katalog kullanılamıyor." retry={() => void query.refetch()} />
  const data = query.data.value
  return <>
    {view === 'Genel bakış' && <Overview data={data} />}
    {view === 'Şema ve ER' && <Schema data={data} />}
    {view === 'Kısıtlar ve indeksler' && <Constraints data={data} />}
    {view === 'SQL nesneleri' && <Objects data={data} />}
    {view === 'Güvenlik ve RLS' && <Security data={data} />}
  </>
}

export default function Observatory(auth: WorkflowSession) {
  const [view, setView] = useState<View>('Genel bakış')
  return <div className="workflow observatory">
    <PageHeader title="Veritabanı Gözlemevi" />
    <nav aria-label="Gözlemevi bölümleri" className="observatory-options">
      {views.map((item) => <Button key={item} variant="outline" aria-pressed={item === view} onClick={() => setView(item)}>{item}</Button>)}
    </nav>
    <Card className="observatory-surface">
      {view === 'Performans laboratuvarı' ? <PerformanceLab auth={auth} /> : <CatalogSection key={view} auth={auth} view={view} />}
    </Card>
  </div>
}
