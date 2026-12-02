import { Network } from 'lucide-react'
import { tr } from '../../i18n/tr'

export function Brand({ compact = false }: { compact?: boolean }) {
  return <span className="brand-lockup">
    <span className="brand-icon" aria-hidden="true"><Network size={23} strokeWidth={1.9} /></span>
    <span className={compact ? 'sr-only' : 'brand-name'}>{tr.brand}</span>
  </span>
}
