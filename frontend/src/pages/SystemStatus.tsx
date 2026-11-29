import { useQuery } from '@tanstack/react-query'
import { Database, Monitor, Server } from 'lucide-react'

import { checkHealth } from '../api/health'
import { StatusItem } from '../components/StatusItem'

const queryOptions = { retry: false, refetchInterval: 5000 }

export function SystemStatus() {
  const backend = useQuery({
    ...queryOptions,
    queryKey: ['health', 'live'],
    queryFn: ({ signal }) => checkHealth('live', signal),
  })
  const database = useQuery({
    ...queryOptions,
    queryKey: ['health', 'ready'],
    queryFn: ({ signal }) => checkHealth('ready', signal),
  })

  return (
    <main className="status-page">
      <header className="brand">
        <p>From Ideas to Impact</p>
        <h1>ResearchHub</h1>
      </header>
      <section className="status-panel" aria-labelledby="status-heading">
        <h2 id="status-heading">Sistem durumu</h2>
        <dl>
          <StatusItem label="Ön yüz" icon={Monitor} status="running" />
          <StatusItem label="API bağlantısı" icon={Server}
            status={backend.isPending ? 'loading' : backend.isError ? 'unavailable' : 'connected'} />
          <StatusItem label="Veritabanı bağlantısı" icon={Database}
            status={database.isPending ? 'loading' : database.isError ? 'unavailable' : 'connected'} />
        </dl>
      </section>
    </main>
  )
}
