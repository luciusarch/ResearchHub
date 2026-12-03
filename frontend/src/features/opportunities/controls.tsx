import { useState } from 'react'
import { Button } from '../../components/ui/controls'
import { DataState } from '../../components/ui/surfaces'

export function useOffsets() {
  const [offsets, setOffsets] = useState([0])
  return {
    offset: offsets.at(-1) ?? 0,
    hasPrevious: offsets.length > 1,
    previous: () => setOffsets((trail) => trail.length > 1 ? trail.slice(0, -1) : trail),
    next: (offset: number) => setOffsets((trail) => offset > (trail.at(-1) ?? 0) ? [...trail, offset] : trail),
    reset: () => setOffsets([0]),
  }
}

export function Pagination({ count, noun, hasMore, next, paging, disabled = false }: {
  count: number; noun: string; hasMore: boolean; next?: number; disabled?: boolean; paging: ReturnType<typeof useOffsets>
}) {
  return <nav className="workflow-actions workflow-page-nav" aria-label="Liste sayfaları">
    <p role="status">Bu sayfada {count} {noun}</p>
    <div className="workflow-actions">
      <Button variant="outline" disabled={disabled || !paging.hasPrevious} onClick={paging.previous}>Önceki</Button>
      <Button variant="outline" disabled={disabled || next === undefined} onClick={() => next !== undefined && paging.next(next)}>Sonraki</Button>
    </div>
    {hasMore && next === undefined && <p>Sayfalama sınırına ulaşıldı. Sonuçları daraltmak için filtreleri kullanın.</p>}
  </nav>
}

export function ReadState({ kind, missing, retry }: { kind?: string; missing: string; retry: () => void }) {
  if (kind === 'denied') return <DataState state="denied" />
  if (kind === 'missing') return <DataState state="empty" message={missing} />
  if (kind) return <DataState state="error" retry={retry} />
  return <DataState state="loading" />
}
