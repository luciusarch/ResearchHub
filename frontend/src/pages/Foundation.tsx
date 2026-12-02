import { CircleHelp } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge, Card, DataState, PageHeader } from '../components/ui/surfaces'
import { buttonClass } from '../components/ui/controls'
import { tr } from '../i18n/tr'
import { navigation, type matchNavigation } from '../routes/navigation'

export function ModulePage({ route }: { route: NonNullable<ReturnType<typeof matchNavigation>> }) {
  const Icon = route.icon
  return <><PageHeader title={route.label} />
    <Card className="module-card">
      <span className="shortcut-icon"><Icon size={24} aria-hidden="true" /></span>
      <Badge tone="planned">{tr.queued}</Badge>
      <p>Bu modülün çalışma ekranı ileride açılacak.</p>
      <Link className={buttonClass('outline')} to={navigation.dashboard.path}>{tr.nav.dashboard}</Link>
    </Card>
  </>
}

export function AccessDenied() {
  return <><PageHeader title={tr.denied} />
    <Card><DataState state="denied" />
      <Link className={buttonClass('outline')} to={navigation.dashboard.path}>{tr.nav.dashboard}</Link>
    </Card>
  </>
}

export function NotFound({ href }: { href: string }) {
  return <div className="standalone-state"><CircleHelp size={30} aria-hidden="true" />
    <PageHeader title="Sayfa bulunamadı" description="Adres değişmiş olabilir. Başlangıç sayfasına dönebilirsiniz." />
    <Link className={buttonClass()} to={href}>Başlangıca dön</Link>
  </div>
}
