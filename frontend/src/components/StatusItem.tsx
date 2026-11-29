import { CircleCheck, CircleMinus, Clock3, type LucideIcon } from 'lucide-react'

type Status = 'running' | 'loading' | 'connected' | 'unavailable'

const indicator = {
  running: { label: 'Çalışıyor', icon: CircleCheck },
  loading: { label: 'Kontrol ediliyor', icon: Clock3 },
  connected: { label: 'Bağlı', icon: CircleCheck },
  unavailable: { label: 'Erişilemiyor', icon: CircleMinus },
} satisfies Record<Status, { label: string; icon: LucideIcon }>

export function StatusItem({
  label,
  status,
  icon: Icon,
}: {
  label: string
  status: Status
  icon: LucideIcon
}) {
  const { icon: Indicator, label: statusLabel } = indicator[status]
  return (
    <div className="status-item">
      <dt><Icon aria-hidden="true" size={20} />{label}</dt>
      <dd className={`indicator ${status}`} aria-live="polite">
        <Indicator aria-hidden="true" size={16} />
        {statusLabel}
      </dd>
    </div>
  )
}
