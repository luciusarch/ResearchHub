import { Badge, Card } from '../../components/ui/surfaces'
import { formatMoney, formatPercent } from '../../utils/format'
import type { verifiedBudget } from './data'

export function BudgetSummary({ report }: { report: ReturnType<typeof verifiedBudget> }) {
  const { budget, ratio } = report
  const percent = formatPercent(budget.utilization_pct)
  return <Card className="workflow-card budget-report">
    <div className="budget-row"><h2>Kanonik bütçe özeti</h2><Badge>{budget.currency}</Badge></div>
    <p>Tutarlar projenin tam yetkili bütçe raporundan gelir.</p>
    <dl className="budget-amounts">
      <div><dt>Toplam tahsis</dt><dd>{formatMoney(budget.allocated_amount, budget.currency)}</dd></div>
      <div><dt>Onaylı giderler</dt><dd>{formatMoney(budget.approved_amount, budget.currency)}</dd></div>
      <div className="budget-balance"><dt>Kalan bütçe</dt><dd>{formatMoney(budget.remaining_amount, budget.currency)}</dd></div>
    </dl>
    <div className="budget-utilization">
      <div className="budget-row"><h3 id="budget-usage">Tahsis kullanımı</h3><strong>{percent}</strong></div>
      {budget.allocated_amount === '0.00' ? <p>Tahsis edilen tutar sıfır.</p>
        : <>
          <progress className="sr-only" aria-labelledby="budget-usage" aria-valuetext={percent} value={Number(ratio)} max={10_000} />
          <div className="budget-track" aria-hidden="true">
            <span style={{ width: `${Number(ratio) / 100}%` }} />
          </div>
        </>}
    </div>
    <dl className="budget-pending"><div><dt>Bekleyen giderler</dt><dd>{formatMoney(budget.pending_amount, budget.currency)}</dd></div></dl>
    <p>Bekleyen giderler kalan bütçeden düşülmez.</p>
  </Card>
}
