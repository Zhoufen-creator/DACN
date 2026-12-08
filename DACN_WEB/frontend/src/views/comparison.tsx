import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { fmt, percent } from '../components/format'
import { ResearchResults } from '../components/ResearchResults'
import { Badge, PageHeader, Pager, Section, State } from '../components/ui'
import { useQuery } from '../hooks/useQuery'
import { search } from '../services/api'
import type { DemoGroup, DemoResult, GroupSummary, ResearchStatus } from '../types/demo'

export function ComparisonPage() {
  const [params, setParams] = useSearchParams()
  const [reveal, setReveal] = useState(false)
  const [differences, setDifferences] = useState(false)
  const [offset, setOffset] = useState(0)
  const groups = useQuery<GroupSummary[]>('/demo/groups')
  const research = useQuery<ResearchStatus>('/demo/research')
  const selected = params.get('group') ?? groups.data?.[0]?.group_id
  const base = selected ? '/demo/groups/' + selected : null
  const group = useQuery<DemoGroup>(base && base + search({reveal}))
  const rows = useQuery<DemoResult[]>(base && base + '/results' + search({reveal, differences, offset}))
  const pending = group.data?.runs.some(run => ['PENDING', 'RUNNING'].includes(run.status) && !run.configuration_json.paused)
  useEffect(() => {
    if (!pending) return
    const timer = window.setInterval(() => {group.refresh(); rows.refresh()}, 1800)
    return () => window.clearInterval(timer)
  }, [pending, group.refresh, rows.refresh])

  return <>
    <PageHeader title="So sánh mô hình" description="Đối chiếu các mô hình trên cùng giao dịch, theo ngưỡng phân loại và theo quyết định của chính sách."/>
    <Section title="Kết quả chạy trên Web">
      <State loading={groups.loading && !selected} error={groups.error}>
        {!selected && <div className="form-body"><p>Chưa có đợt kiểm thử đã lưu.</p><div><Link className="button" to="/runs">Mở kiểm thử hệ thống</Link></div></div>}
        {selected && <>
          <div className="filter-bar">
            <label>Đợt kiểm thử<select value={selected} onChange={e => {
              setParams({group: e.target.value}); setReveal(false); setDifferences(false); setOffset(0)
            }}>
              {!groups.data?.some(item => item.group_id === selected) && <option value={selected}>{selected.slice(0, 8)}</option>}
              {groups.data?.map(item => <option key={item.group_id} value={item.group_id}>{item.name} · {item.group_id.slice(0, 8)}</option>)}
            </select></label>
            <button className="primary" type="button" aria-pressed={reveal} onClick={() => setReveal(value => !value)}>
              {reveal ? 'Ẩn đáp án thực tế' : 'Mở đáp án thực tế'}</button>
            <label className="check-label"><input type="checkbox" checked={differences} onChange={e => {setDifferences(e.target.checked); setOffset(0)}}/>
              Chỉ hiện giao dịch có quyết định khác nhau</label>
          </div>
          <State loading={group.loading && !group.data} error={group.error}>
            {!!group.data?.runs.length && <>
              <div className="compare-summary">{group.data.runs.map(run => {
                const metric = run.metrics_json.classification
                const policy = run.metrics_json.policy
                const cm = metric?.confusion_matrix
                return <article key={run.id}><h3>{run.model.label}</h3><Badge value={run.status}/>
                  <dl className="metric-pairs">
                    <dt>Ngưỡng phân loại</dt><dd>{fmt(run.model.threshold)}</dd>
                    <dt>Thời gian suy luận</dt><dd>{run.metrics_json.inference_ms == null ? '—' : `${fmt(run.metrics_json.inference_ms)} ms`}</dd>
                    <dt>Kịch bản đánh giá</dt><dd>{run.configuration_json.scenario}</dd>
                    <dt>Chính sách</dt><dd>{run.model.calibrated ? 'Chi phí kỳ vọng' : 'Ngưỡng phân loại'}</dd>
                    <dt>Lượt kiểm tra</dt><dd>{fmt(policy?.decision_counts?.REVIEW)}</dd>
                    <dt>Chi phí kỳ vọng</dt><dd>{fmt(policy?.expected_cost)}</dd>
                    {reveal && <>
                      <dt>Có nhãn</dt><dd>{fmt(run.metrics_json.labelled)}</dd>
                      <dt>Precision / Recall</dt><dd>{percent(metric?.precision)} / {percent(metric?.recall)}</dd>
                      <dt>F1</dt><dd>{percent(metric?.f1)}</dd>
                      <dt>PR-AUC (AP)</dt><dd>{percent(metric?.pr_auc_average_precision)}</dd>
                      <dt>Chặn nhầm</dt><dd>{fmt(policy?.false_blocks_labelled)}</dd>
                      <dt>Chi phí mô phỏng theo nhãn</dt><dd>{fmt(policy?.simulated_labelled_cost)}</dd>
                    </>}
                  </dl>
                  {reveal && cm && <table className="confusion"><caption>Ma trận nhầm lẫn</caption><thead><tr><th>Class</th><th>Dự đoán 0</th><th>Dự đoán 1</th></tr></thead>
                    <tbody><tr><th>0</th><td>{fmt(cm.tn)}</td><td>{fmt(cm.fp)}</td></tr>
                      <tr><th>1</th><td>{fmt(cm.fn)}</td><td>{fmt(cm.tp)}</td></tr></tbody></table>}
                </article>
              })}</div>
              {reveal && group.data.runs.every(run => !run.metrics_json.labelled) && !pending &&
                <p className="form-body">Chưa có nhãn đối chiếu trong các giao dịch đã chấm điểm.</p>}
              {reveal && group.data.runs.some(run => !!run.metrics_json.labelled) && <p className="form-body">
                Chi phí mô phỏng dùng Class thực tế và giả định chi phí của kịch bản. Chi phí kỳ vọng dùng xác suất đã hiệu chỉnh.
              </p>}
              {group.data.runs[0].test_type === 'REPLAY' && <p className="form-body">
                {group.data.runs.every(run => run.configuration_json.independent_test_confirmed)
                  ? 'Nguồn dữ liệu Test và trọng số khớp SHA-256 của lần chia theo thời gian đã bàn giao.'
                  : 'Thiếu xác nhận nguồn gốc tập Test cho một hoặc nhiều trọng số trong đợt này.'}
              </p>}
              <State loading={rows.loading && !rows.data} error={rows.error} empty={!rows.data?.length} message="Chưa có giao dịch phù hợp để so sánh.">
                <ResearchResults rows={rows.data ?? []} runs={group.data.runs} reveal={reveal}/>
              </State>
              <Pager offset={offset} count={rows.data?.length ?? 0} setOffset={setOffset}/>
            </>}
          </State>
        </>}
      </State>
    </Section>
    <Section title="Số liệu đã lưu từ nghiên cứu">
      <State loading={research.loading} error={research.error} empty={!research.data?.study.length} message="Chưa tìm thấy báo cáo nghiên cứu.">
        <div className="form-body"><p>Các notebook ghi chỉ số trên tập Test chia theo thời gian. Bảng này trích từ báo cáo đã lưu của nhóm.</p>
          <p>Random Forest tổng hợp dự đoán từ nhiều cây. XGBoost dùng các cây tăng cường để ước lượng xác suất thô. Isolation Forest chấm điểm bất thường dựa trên mức độ dễ cô lập của giao dịch.</p></div>
        <div className="table-wrap"><table><thead><tr><th>Mô hình và báo cáo</th><th>Ngưỡng</th><th>Precision</th><th>Recall</th><th>F1</th><th>PR-AUC (AP)</th><th>ROC-AUC</th></tr></thead>
          <tbody>{research.data?.study.map(({name, source, metrics}) => <tr key={source}><th>{name}<small className="cell-note">{source}</small></th>
            <td>{fmt(metrics.threshold)}</td><td>{percent(metrics.precision)}</td><td>{percent(metrics.recall)}</td><td>{percent(metrics.f1)}</td>
            <td><meter min={0} max={1} value={metrics.pr_auc} aria-label={'PR-AUC ' + name}/><span className="cell-note">{percent(metrics.pr_auc)}</span></td>
            <td>{percent(metrics.roc_auc)}</td></tr>)}</tbody></table></div>
      </State>
    </Section>
  </>
}
