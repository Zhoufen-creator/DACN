import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { count, percent, usd } from '../components/format'
import { DecisionSummary, ResearchResults } from '../components/ResearchResults'
import { Badge, PageHeader, Pager, Section, State } from '../components/ui'
import { useQuery } from '../hooks/useQuery'
import { search } from '../services/api'
import type { DemoGroup, DemoResult, DemoRun, GroupSummary, QuickConfig, ResearchStatus } from '../types/demo'

export function ComparisonPage() {
  const [params, setParams] = useSearchParams()
  const [reveal, setReveal] = useState(false)
  const [offset, setOffset] = useState(0)
  const groups = useQuery<GroupSummary[]>('/demo/groups')
  const research = useQuery<ResearchStatus>('/demo/research')
  const config = useQuery<QuickConfig>('/demo/config')
  const selected = params.get('group') ?? groups.data?.[0]?.group_id
  const base = selected ? '/demo/groups/' + selected : null
  const group = useQuery<DemoGroup>(base && base + search({reveal}))
  const rows = useQuery<DemoResult[]>(base && base + '/results' + search({reveal, offset}))
  const pending = group.data?.runs.some(run => ['PENDING', 'RUNNING'].includes(run.status) && !run.configuration_json.paused)
  useEffect(() => {
    if (!pending) return
    const timer = window.setInterval(() => {group.refresh(); rows.refresh()}, 1800)
    return () => window.clearInterval(timer)
  }, [pending, group.refresh, rows.refresh])
  const study = research.data?.study[0]
  const run = group.data?.runs[0]

  return <>
    <PageHeader title="Kết quả đánh giá" description="Mô hình làm tốt đến đâu: trên toàn bộ tập kiểm tra và trên từng lần chạy thử."/>
    <Section title="Trên toàn tập kiểm tra">
      <State loading={research.loading} error={research.error} empty={!study} message="Chưa tìm thấy báo cáo đánh giá.">
        {study && <>
          <div className="kpi-grid">
            <Kpi title="Độ chính xác xếp hạng (PR-AUC)" value={percent(study.metrics.pr_auc)}
              note={`Đoán ngẫu nhiên chỉ đạt ${percent(study.metrics.baseline_pr_auc)} (tỉ lệ gian lận)`}/>
            <Kpi title="Khả năng phân biệt (ROC-AUC)" value={percent(study.metrics.roc_auc)} note="1 = phân biệt hoàn hảo, 0,5 = ngẫu nhiên"/>
            <Kpi title="Giao dịch trong tập kiểm tra" value={count(research.data?.split_counts[2][0])}
              note={`${count(research.data?.split_counts[2][1])} giao dịch gian lận`}/>
          </div>
          {!!study.policies?.length && <div className="table-wrap"><table><thead><tr><th>Mức chi phí</th><th>Giảm chi phí so với duyệt hết</th>
            <th>Gian lận bắt được</th><th>Kiểm tra nhầm</th><th>Chặn nhầm</th></tr></thead>
            <tbody>{study.policies.map(item => <tr key={item.scenario} className={item.scenario === config.data?.scenario ? 'row-active' : ''}>
              <th>{item.scenario}{item.default && ' (mặc định)'}<small className="cell-note">Kiểm tra {String(item.review_minutes).replace('.', ',')} phút · {usd(item.review_cost)}</small></th>
              <td><strong>{percent(item.cost_reduction)}</strong></td>
              <td>{count(item.caught)} / {count(item.caught + item.missed)}<small className="cell-note">{percent(item.caught / (item.caught + item.missed))}</small></td>
              <td>{count(item.false_review)}<small className="cell-note">{percent(item.false_review / (item.approve + item.review + item.block))} số giao dịch</small></td>
              <td>{count(item.false_block)}</td></tr>)}</tbody></table></div>}
          <p className="form-body cell-note">Chi phí gồm tiền gian lận bị bỏ sót, chi phí nhân viên kiểm tra và chi phí chặn nhầm khách hàng thật.
            Chặn nhầm tính theo số tiền: {percent(study.policies?.[0]?.margin)} × (số tiền + {percent(study.policies?.[0]?.churn)} × {usd(study.policies?.[0]?.s_bar)}).</p>
        </>}
      </State>
    </Section>
    <Section title="Lần chạy thử">
      <State loading={groups.loading && !selected} error={groups.error}>
        {!selected && <div className="form-body"><p>Chưa có lần chạy nào.</p><div><Link className="button" to="/runs">Chạy thử hệ thống</Link></div></div>}
        {selected && <>
          <div className="filter-bar">
            <label>Lần chạy<select value={selected} onChange={e => {
              setParams({group: e.target.value}); setReveal(false); setOffset(0)
            }}>
              {!groups.data?.some(item => item.group_id === selected) && <option value={selected}>{selected.slice(0, 8)}</option>}
              {groups.data?.map(item => <option key={item.group_id} value={item.group_id}>{item.name} · {item.group_id.slice(0, 8)}</option>)}
            </select></label>
            <button className="primary" type="button" aria-pressed={reveal} onClick={() => setReveal(value => !value)}>
              {reveal ? 'Ẩn kết quả thực tế' : 'Đối chiếu với thực tế'}</button>
          </div>
          <State loading={group.loading && !group.data} error={group.error}>
            {run && <>
              <RunSummary run={run} reveal={reveal} pending={!!pending}/>
              <State loading={rows.loading && !rows.data} error={rows.error} empty={!rows.data?.length} message="Chưa có giao dịch.">
                <ResearchResults rows={rows.data ?? []} runs={group.data!.runs} reveal={reveal}/>
              </State>
              <Pager offset={offset} count={rows.data?.length ?? 0} setOffset={setOffset}/>
            </>}
          </State>
        </>}
      </State>
    </Section>
  </>
}

function Kpi({ title, value, note }: {title: string; value: string; note?: string}) {
  return <article className="kpi"><span>{title}</span><strong>{value}</strong>{note && <small>{note}</small>}</article>
}

function RunSummary({ run, reveal, pending }: {run: DemoRun; reveal: boolean; pending: boolean}) {
  const policy = run.metrics_json.policy
  const o = policy?.outcomes
  const frauds = o ? o.APPROVE_FRAUD + o.REVIEW_FRAUD + o.RECOMMEND_BLOCK_FRAUD : 0
  const saving = policy?.approve_all_cost && policy.simulated_labelled_cost != null
    ? 1 - policy.simulated_labelled_cost / policy.approve_all_cost : null
  return <div className="form-body">
    <div className="run-progress-head"><Badge value={run.status}/><span>{run.name} · Mức chi phí {run.configuration_json.scenario}</span></div>
    {policy?.decision_counts && <DecisionSummary counts={policy.decision_counts}/>}
    {reveal && pending && <p className="cell-note">Đang chạy, số liệu đối chiếu có khi lần chạy hoàn tất.</p>}
    {reveal && !pending && !o && <p className="cell-note">Dữ liệu của lần chạy này không có nhãn thực tế để đối chiếu.</p>}
    {reveal && o && <div className="kpi-grid">
      <Kpi title="Gian lận bắt được" value={`${count(frauds - o.APPROVE_FRAUD)} / ${count(frauds)}`}
        note={frauds ? `Kiểm tra ${count(o.REVIEW_FRAUD)} · chặn ${count(o.RECOMMEND_BLOCK_FRAUD)}` : 'Không có giao dịch gian lận'}/>
      <Kpi title="Kiểm tra nhầm" value={count(o.REVIEW_LEGIT)} note="Giao dịch hợp lệ bị đưa đi kiểm tra"/>
      <Kpi title="Chặn nhầm" value={count(o.RECOMMEND_BLOCK_LEGIT)} note="Giao dịch hợp lệ bị chặn"/>
      <Kpi title="Giảm chi phí" value={percent(saving)} note={`Chi phí ${usd(policy?.simulated_labelled_cost)} so với duyệt hết ${usd(policy?.approve_all_cost)}`}/>
    </div>}
  </div>
}
