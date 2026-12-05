import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { ApiSchemas } from '../../api/generated'
import { ApiError } from '../../api/http'
import { privateOperation } from '../../api/operations'
import { Modal } from '../../components/layout/Modal'
import { Button, Input } from '../../components/ui/controls'
import { Alert, Card, PageHeader } from '../../components/ui/surfaces'
import { tr } from '../../i18n/tr'
import { formatDate } from '../../utils/format'
import { parseId } from '../../utils/identifier'
import { Pagination, ReadState, useOffsets } from '../opportunities/controls'
import { pageNext, workflowRead, type WorkflowSession } from '../opportunities/data'
import './administration.css'

type Account = ApiSchemas['Account']
type Role = Account['roles'][number]
const areas = ['Genel bakış', 'Kullanıcılar', 'Roller ve izinler', 'Denetim kayıtları'] as const
const events = {
  user_role_assigned: 'Rol atandı', user_role_revoked: 'Rol kaldırıldı',
  user_account_status_changed: 'Hesap durumu değişti', password_changed: 'Parola değişti',
  project_created: 'Proje oluşturuldu', application_submitted: 'Başvuru gönderildi',
  member_added: 'Üye eklendi', task_status_changed: 'Görev durumu değişti', expense_approved: 'Gider onaylandı',
} satisfies Record<ApiSchemas['AuditEvent']['action'], string>

function useAdminDenial(auth: WorkflowSession, denied: boolean) {
  const cache = useQueryClient()
  useEffect(() => {
    if (!denied) return
    void auth.session.refreshIdentity().catch(() => undefined)
    void cache.cancelQueries({ predicate: (q) => typeof q.queryKey[2] === 'string' && q.queryKey[2].includes('_admin_') })
  }, [denied, auth.session, cache])
}

function Audit({ auth, compact = false }: { auth: WorkflowSession; compact?: boolean }) {
  const [action, setAction] = useState<keyof typeof events>()
  const [actor, setActor] = useState<string>()
  const [invalid, setInvalid] = useState(false)
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_admin_audit_events', {
    query: { limit: compact ? 5 : 12, offset: paging.offset, action, actor_id: actor, entity_type: compact ? 'user' : undefined },
  }))
  useAdminDenial(auth, query.data?.kind === 'denied')
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  return <>
    <h2>{compact ? 'Son yönetim olayları' : 'Denetim kayıtları'}</h2>
    {!compact && <form className="admin-filters" onSubmit={(e) => {
      e.preventDefault()
      const form = new FormData(e.currentTarget)
      const raw = String(form.get('actor')).trim()
      const id = raw ? parseId(raw) : undefined
      setInvalid(Boolean(raw && !id))
      if (raw && !id) return
      setActor(id)
      setAction((form.get('action') || undefined) as keyof typeof events | undefined)
      paging.reset()
    }}>
      <label>Olay <select name="action"><option value="">Tümü</option>
        {Object.entries(events).map(([code, label]) => <option key={code} value={code}>{label}</option>)}</select></label>
      <label>Aktör kimliği <Input name="actor" inputMode="numeric" /></label>
      <Button type="submit" variant="outline">Olayları filtrele</Button>
    </form>}
    {invalid && <Alert>Kanonik aktör kimliği girin.</Alert>}
    {page ? <>
      {page.items.length === 0 ? <p>Bu kapsamda denetim kaydı yok.</p> : <table className="admin-table">
        <caption>Olay metadata’sı</caption>
        <thead><tr><th scope="col">Olay</th><th scope="col">Aktör</th><th scope="col">Hedef</th><th scope="col">Zaman</th></tr></thead>
        <tbody>{page.items.map((event) => <tr key={event.id}><th scope="row">{events[event.action]}</th>
          <td>{event.actor_id}</td><td>{event.entity_type} {event.entity_id}</td>
          <td>{formatDate(event.occurred_at, true)}</td></tr>)}</tbody>
      </table>}
      {!compact && <Pagination count={page.items.length} noun="olay" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />}
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind}
      missing="Denetim kaydı bulunamadı." retry={() => void query.refetch()} />}
  </>
}

function Summary({ auth }: { auth: WorkflowSession }) {
  const query = useQuery(workflowRead(auth, 'get_admin_summary', {}))
  useAdminDenial(auth, query.data?.kind === 'denied')
  if (query.isError || query.data?.kind !== 'ready') return <ReadState kind={query.isError ? 'error' : query.data?.kind}
    missing="Özet bulunamadı." retry={() => void query.refetch()} />
  const summary = query.data.value
  return <>
    <h2>Hesap özeti</h2>
    <dl className="admin-metrics">
      <div><dt>Toplam kullanıcı</dt><dd>{summary.accounts}</dd></div>
      <div><dt>Etkin</dt><dd>{summary.active_accounts}</dd></div>
      <div><dt>Devre dışı</dt><dd>{summary.accounts - summary.active_accounts}</dd></div>
      <div><dt>Etkin yönetici</dt><dd>{summary.active_admins}</dd></div>
    </dl>
    <h3>Rol dağılımı</h3>
    <ul>{summary.role_counts.map((row) => <li key={row.role}>{tr.roles[row.role]} · {row.accounts}</li>)}</ul>
    <Audit auth={auth} compact />
  </>
}

function Roles({ auth }: { auth: WorkflowSession }) {
  const query = useQuery(workflowRead(auth, 'list_admin_roles', {}))
  useAdminDenial(auth, query.data?.kind === 'denied')
  return <>
    <h2>Roller ve izinler</h2>
    <p>Bu roller uygulama yetkilerini belirler. PostgreSQL bağlantı ve sahiplik rolleri veritabanı işletimine aittir.</p>
    {!query.isError && query.data?.kind === 'ready' ? <ul>
      {query.data.value.map((role) => <li key={role.id}>{tr.roles[role.code]} · <code>{role.code}</code></li>)}
    </ul> : <ReadState kind={query.isError ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind}
      missing="Rol kataloğu bulunamadı." retry={() => void query.refetch()} />}
  </>
}

type Action = { kind: 'role'; role: Role; assigned: boolean } | { kind: 'status'; active: boolean }
type Filters = { q?: string; role?: Role; is_active?: boolean; user_id?: string }
const describe = (action: Action) => action.kind === 'role'
  ? `${tr.roles[action.role]} rolünü ${action.assigned ? 'ata' : 'kaldır'}`
  : action.active ? 'Hesabı etkinleştir' : 'Hesabı devre dışı bırak'

function AccountDetail({ auth, id }: { auth: WorkflowSession; id: string }) {
  const [role, setRole] = useState<Role>('student')
  const [action, setAction] = useState<Action>()
  const [notice, setNotice] = useState('')
  const [pending, setPending] = useState(false)
  const lock = useRef(false)
  const trigger = useRef<HTMLElement | null>(null)
  const cache = useQueryClient()
  const users = useQuery(workflowRead(auth, 'get_admin_account', { path: { user_id: id } }))
  const roles = useQuery(workflowRead(auth, 'list_admin_roles', {}))
  useAdminDenial(auth, users.data?.kind === 'denied' || roles.data?.kind === 'denied')
  const account = !users.isError && users.data?.kind === 'ready' ? users.data.value : undefined
  const options = !roles.isError && roles.data?.kind === 'ready' ? roles.data.value : []
  if (!account) return <ReadState kind={users.isError ? 'error' : users.data?.kind === 'ready' ? undefined : users.data?.kind}
    missing="Kullanıcı bulunamadı." retry={() => void users.refetch()} />

  async function confirm(selected: Account, command: Action) {
    if (lock.current) return
    lock.current = true
    setPending(true)
    setNotice('')
    const path = { user_id: id }
    try {
      let verifiedWrite = false
      let conflict = false
      try {
        if (command.kind === 'role') {
          await privateOperation(auth.session, auth.generation, 'set_admin_account_role', {
            path, body: { role: command.role, assigned: command.assigned },
          })
        } else {
          await privateOperation(auth.session, auth.generation, 'set_admin_account_status', {
            path, body: { expected_active: selected.is_active, is_active: command.active },
          })
        }
        verifiedWrite = true
      } catch (error) {
        if (error instanceof ApiError && error.kind === 'forbidden') {
          await auth.session.refreshIdentity().catch(() => undefined)
          setNotice('Bu işlem için güncel yönetim yetkisi gerekiyor.')
          return
        }
        if (error instanceof ApiError && ['authentication', 'cancelled'].includes(error.kind)) return
        conflict = error instanceof ApiError && error.kind === 'conflict'
      }
      const result = await users.refetch()
      await cache.invalidateQueries({ predicate: (q) =>
        q.queryKey[1] === auth.generation && ['get_admin_summary', 'list_admin_accounts', 'list_admin_audit_events'].includes(String(q.queryKey[2])),
      })
      if (result.isError || result.data?.kind !== 'ready') {
        setNotice('Güncel durum doğrulanamadı. Yeniden okumayı deneyin.')
      } else if (conflict) {
        setNotice('İşlem çakıştı. Güncel hesap bilgileri yüklendi.')
      } else {
        const current = result.data.value
        const matches = command.kind === 'role' ? current.roles.includes(command.role) === command.assigned : current.is_active === command.active
        setNotice(verifiedWrite && matches ? 'Değişiklik kaydedildi ve doğrulandı.'
          : matches ? 'İstenen durum sunucuda görüldü. İşlemin kaynağı doğrulanamadı.'
            : 'İşlem doğrulanamadı. Güncel hesap bilgileri yüklendi.')
      }
    } finally {
      lock.current = false
      setPending(false)
      setAction(undefined)
    }
  }

  const own = String(auth.identity.id) === id
  const assigned = account.roles.includes(role)
  return <section>
    <h3>{account.display_name}</h3>
    <p>Kimlik {account.id} · {account.is_active ? 'Etkin' : 'Devre dışı'} · {formatDate(account.created_at)}</p>
    <p>Roller {account.roles.map((r) => tr.roles[r]).join(', ') || 'Atanmış rol yok'}</p>
    <div className="admin-filters">
      <label>Uygulama rolü <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
        {options.map((item) => <option key={item.id} value={item.code}>{tr.roles[item.code]}</option>)}</select></label>
      <Button variant="outline" disabled={!options.length || (own && role === 'admin' && assigned)} onClick={(e) => {
        trigger.current = e.currentTarget
        setAction({ kind: 'role', role, assigned: !assigned })
      }}>{assigned ? 'Rolü kaldır' : 'Rol ata'}</Button>
      <Button variant="outline" disabled={own && account.is_active} onClick={(e) => {
        trigger.current = e.currentTarget
        setAction({ kind: 'status', active: !account.is_active })
      }}>{account.is_active ? 'Hesabı devre dışı bırak' : 'Hesabı etkinleştir'}</Button>
    </div>
    {notice && <p role="status">{notice}</p>}
    <Modal open={Boolean(action)} label="Yönetim işlemini onayla" trigger={trigger}
      className="admin-dialog" onClose={() => { if (!lock.current) setAction(undefined) }}>
      {action && <>
        <h3>{describe(action)}</h3>
        <p>Hedef {account.display_name} ({account.id})</p>
        <div className="admin-filters">
          <Button variant="outline" disabled={pending} autoFocus onClick={() => setAction(undefined)}>İptal</Button>
          <Button pending={pending} onClick={() => void confirm(account, action)}>Onayla</Button>
        </div>
      </>}
    </Modal>
  </section>
}

function Users({ auth }: { auth: WorkflowSession }) {
  const [filter, setFilter] = useState<Filters>({})
  const [selected, setSelected] = useState<string>()
  const [invalid, setInvalid] = useState(false)
  const paging = useOffsets()
  const query = useQuery(workflowRead(auth, 'list_admin_accounts', {
    query: { ...filter, offset: paging.offset, limit: 12 },
  }))
  useAdminDenial(auth, query.data?.kind === 'denied')
  function filterUsers(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const data = new FormData(e.currentTarget)
    const raw = String(data.get('user_id')).trim()
    const id = raw ? parseId(raw) : undefined
    setInvalid(Boolean(raw && !id))
    if (raw && !id) return
    const active = String(data.get('status'))
    setFilter({ q: String(data.get('q')).trim() || undefined, user_id: id,
      role: (data.get('role') || undefined) as Role | undefined,
      is_active: active ? active === 'active' : undefined })
    setSelected(undefined)
    paging.reset()
  }
  const page = !query.isError && query.data?.kind === 'ready' ? query.data.value : undefined
  return <>
    <h2>Kullanıcılar</h2>
    <form className="admin-filters" onSubmit={filterUsers}>
      <label>Görünen ad <Input name="q" type="search" maxLength={120} /></label>
      <label>Kullanıcı kimliği <Input name="user_id" inputMode="numeric" /></label>
      <label>Rol <select name="role"><option value="">Tümü</option>{Object.entries(tr.roles)
        .map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>Hesap durumu <select name="status"><option value="">Tümü</option>
        <option value="active">Etkin</option><option value="inactive">Devre dışı</option></select></label>
      <Button variant="outline" type="submit">Kullanıcı ara</Button>
    </form>
    {invalid && <Alert>Kanonik kullanıcı kimliği girin.</Alert>}
    {page ? <>
      {page.items.length === 0 ? <p>Aramayla eşleşen kullanıcı yok.</p> : <table className="admin-table">
        <caption>Sınırlı hesap bilgileri</caption>
        <thead><tr><th scope="col">Kullanıcı</th><th scope="col">Durum</th><th scope="col">Roller</th></tr></thead>
        <tbody>{page.items.map((item) => <tr key={item.id}><th scope="row">
          <Button variant="outline" aria-pressed={selected === item.id} onClick={() => setSelected(item.id)}>{item.display_name}</Button>
        </th><td>{item.is_active ? 'Etkin' : 'Devre dışı'}</td>
          <td>{item.roles.map((r) => tr.roles[r]).join(', ') || '—'}</td></tr>)}</tbody>
      </table>}
      <Pagination count={page.items.length} noun="kullanıcı" hasMore={page.has_more} next={pageNext(page, paging.offset)} paging={paging} />
      {selected && <AccountDetail key={selected} auth={auth} id={selected} />}
    </> : <ReadState kind={query.isError ? 'error' : query.data?.kind === 'ready' ? undefined : query.data?.kind}
      missing="Kullanıcı listesi bulunamadı." retry={() => void query.refetch()} />}
  </>
}

export default function Administration(auth: WorkflowSession) {
  const [area, setArea] = useState<typeof areas[number]>('Genel bakış')
  return <div className="administration">
    <PageHeader title="Yönetim Merkezi" />
    <nav className="admin-filters" aria-label="Yönetim bölümleri">
      {areas.map((name) => <Button key={name} variant="outline" aria-pressed={area === name} onClick={() => setArea(name)}>{name}</Button>)}
    </nav>
    <Card className="admin-surface">
      {area === 'Genel bakış' && <Summary auth={auth} />}
      {area === 'Kullanıcılar' && <Users auth={auth} />}
      {area === 'Roller ve izinler' && <Roles auth={auth} />}
      {area === 'Denetim kayıtları' && <Audit auth={auth} />}
    </Card>
  </div>
}
