import { ArrowRight, CircleHelp, Radio, Settings } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge, Card, DataState, PageHeader } from '../components/ui/surfaces'
import { buttonClass } from '../components/ui/controls'
import { tr } from '../i18n/tr'
import { navigation, type matchNavigation } from '../routes/navigation'

export function Dashboard({ name }: { name: string }) {
  return <>
    <PageHeader title={tr.nav.dashboard} />
    <section className="welcome-panel" aria-labelledby="welcome-heading">
      <div className="brand-pattern" aria-hidden="true"><span /><span /><span /></div>
      <div>
        <h2 id="welcome-heading">Hoş geldiniz, {name}</h2>
        <p>Proje, fırsat ve araştırma çalışmalarınız için tek bir çalışma alanı.</p>
      </div>
    </section>
    <div className="quick-links">
      <Link to={navigation.settings.path} className="shortcut-card">
        <span className="shortcut-icon"><Settings size={21} aria-hidden="true" /></span>
        <div><h2>Hesap bilgileri</h2><p>Etkin rollerinizi ve oturum bilgilerinizi görün.</p></div>
        <ArrowRight size={19} aria-hidden="true" />
      </Link>
      <Link to={navigation.health.path} className="shortcut-card">
        <span className="shortcut-icon shortcut-icon--teal"><Radio size={21} aria-hidden="true" /></span>
        <div><h2>{tr.nav.health}</h2><p>API ve veritabanı bağlantısını kontrol edin.</p></div>
        <ArrowRight size={19} aria-hidden="true" />
      </Link>
    </div>
  </>
}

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
    <Card><DataState state="denied" message={tr.forbidden} />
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
