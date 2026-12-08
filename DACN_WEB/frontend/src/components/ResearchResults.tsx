import { Badge } from './ui'
import { fmt, percent } from './format'
import type { DemoResult, DemoRun } from '../types/demo'

export function ResearchResults({ rows, runs, reveal = false }: {rows: DemoResult[]; runs: DemoRun[]; reveal?: boolean}) {
  return <div className="table-wrap"><table className="compare-table"><thead><tr>
    <th>Giao dịch</th><th>Số tiền</th>{reveal && <th>Class thực tế</th>}
    {runs.map(run => <th key={run.id}>{run.model.label}</th>)}
  </tr></thead><tbody>{rows.map(row => <tr key={row.id}>
    <td><strong>#{row.id}</strong>{row.source_reference && <small className="cell-note">{row.source_reference}</small>}
      {row.time != null && <small className="cell-note">Time {fmt(row.time)} s</small>}</td><td>{fmt(row.amount)}</td>
    {reveal && <td>{row.ground_truth_class == null ? '—' : row.ground_truth_class === 1 ? '1 · Gian lận' : '0 · Hợp lệ'}</td>}
    {runs.map(run => {
      const prediction = row.predictions.find(item => item.test_run_id === run.id)
      if (!prediction) return <td key={run.id}>—</td>
      const score = prediction.raw_score ?? prediction.predicted_prob
      const positive = score != null && run.model.threshold != null ? Number(score >= run.model.threshold) : null
      const correct = reveal && positive != null && row.ground_truth_class != null ? positive === row.ground_truth_class : null
      return <td key={run.id}><Badge value={prediction.system_decision}/>
        {prediction.raw_score != null && <small className="cell-note">Điểm bất thường {fmt(prediction.raw_score)}</small>}
        {prediction.predicted_prob != null && <small className="cell-note">Xác suất thô {percent(prediction.predicted_prob)}</small>}
        {prediction.calibrated_prob != null && <small className="cell-note">Đã hiệu chỉnh {percent(prediction.calibrated_prob)}</small>}
        {prediction.system_decision && prediction.expected_costs_json && <small className="cell-note">
          Chi phí kỳ vọng {fmt(prediction.expected_costs_json[prediction.system_decision])}</small>}
        {correct != null && <small className={'cell-note ' + (correct ? 'result-correct' : 'result-incorrect')}>
          {correct ? 'Phân loại đúng' : 'Phân loại sai'} · dự đoán {positive}</small>}
      </td>
    })}
  </tr>)}</tbody></table></div>
}
