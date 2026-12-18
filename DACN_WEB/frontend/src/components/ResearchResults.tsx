import { Badge } from './ui'
import { count, percent, txTime, usd } from './format'
import type { DemoResult, DemoRun } from '../types/demo'

const DECISIONS = [['APPROVE', 'Duyệt', 'green'], ['REVIEW', 'Cần kiểm tra', 'amber'], ['RECOMMEND_BLOCK', 'Chặn', 'red']] as const

export function DecisionSummary({ counts }: {counts: Record<string, number>}) {
  const total = DECISIONS.reduce((sum, [key]) => sum + (counts[key] ?? 0), 0)
  return <div className="decision-summary">{DECISIONS.map(([key, title, tone]) =>
    <div key={key} className={'decision-tile ' + tone}><span>{title}</span><strong>{count(counts[key] ?? 0)}</strong>
      <small>{total ? percent((counts[key] ?? 0) / total) : '—'}</small></div>)}</div>
}

function ProbabilityBar({ value }: {value: number | null}) {
  if (value == null) return <>—</>
  return <span className="prob"><span className="prob-track"><span className="prob-fill" style={{width: `${Math.max(2, value * 100)}%`}}/></span>
    <span>{percent(value)}</span></span>
}

export function ResearchResults({ rows, runs, reveal = false }: {rows: DemoResult[]; runs: DemoRun[]; reveal?: boolean}) {
  const run = runs[0]
  return <div className="table-wrap"><table className="compare-table"><thead><tr>
    <th>Giao dịch</th><th>Thời điểm</th><th>Số tiền</th><th>Xác suất gian lận</th><th>Quyết định</th>{reveal && <th>Thực tế</th>}
  </tr></thead><tbody>{rows.map(row => {
    const prediction = row.predictions.find(item => item.test_run_id === run?.id)
    const fraud = row.ground_truth_class
    const decision = prediction?.system_decision
    const outcome = !reveal || fraud == null || !decision ? null
      : fraud === 1 ? (decision === 'APPROVE' ? ['Bỏ sót', 'result-incorrect'] : ['Bắt được', 'result-correct'])
      : decision === 'RECOMMEND_BLOCK' ? ['Chặn nhầm', 'result-incorrect'] : decision === 'REVIEW' ? ['Kiểm tra nhầm', 'result-warning'] : null
    return <tr key={row.id}>
      <td><strong>{row.source_reference?.replace('TransactionID ', '#') ?? '#' + row.id}</strong></td>
      <td>{txTime(row.time)}</td><td>{usd(row.amount)}</td>
      <td><ProbabilityBar value={prediction?.calibrated_prob ?? null}/></td>
      <td>{prediction ? <Badge value={decision}/> : '—'}</td>
      {reveal && <td>{fraud == null ? '—' : fraud === 1 ? 'Gian lận' : 'Hợp lệ'}
        {outcome && <small className={'cell-note ' + outcome[1]}>{outcome[0]}</small>}</td>}
    </tr>
  })}</tbody></table></div>
}
