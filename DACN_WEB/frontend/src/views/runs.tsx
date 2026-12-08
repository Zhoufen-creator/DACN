import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Notice, PageHeader, Pager, Section, State } from '../components/ui'
import { fmt, percent } from '../components/format'
import { ResearchResults } from '../components/ResearchResults'
import { useAction } from '../hooks/useAction'
import { useQuery } from '../hooks/useQuery'
import { api, json, search } from '../services/api'
import type { DemoGroup, DemoResult, GroupSummary, QuickConfig, ResearchStatus, Scenario } from '../types/demo'

const SPEEDS = [0.5, 1, 2, 5]
const TABS = { REPLAY: 'Phát lại tập Test', BATCH: 'Batch CSV', WHAT_IF: 'Phân tích giả định' }
const LIVE = ['RUNNING', 'PENDING']

export function RunsPage() {
  const [tab, setTab] = useState<keyof typeof TABS>('REPLAY')
  const [group, setGroup] = useState<string>()
  const [rate, setRate] = useState(5)
  const groups = useQuery<GroupSummary[]>('/demo/groups?limit=10')
  const config = useQuery<QuickConfig>('/demo/config')
  const research = useQuery<ResearchStatus>('/demo/research')
  const [csvSummary, setCsvSummary] = useState('')
  const action = useAction(groups.refresh)
  const available = config.data?.models ?? []

  function replay(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = new FormData(event.currentTarget).get('limit')
    void action.run(async () => {
      const result = await json<DemoGroup>('/demo/groups', {test_type: 'REPLAY', rate, limit: value ? Number(value) : null})
      setGroup(result.group_id)
    }, 'Đã bắt đầu phát lại.')
  }

  function batch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const file = data.get('csv')
    const selected = data.getAll('model').map(Number)
    const required = available.filter(model => selected.includes(model.id)).sort((a, b) => b.feature_count - a.feature_count)[0]
    setCsvSummary('')
    void action.run(async () => {
      if (!(file instanceof File) || !file.size) throw new Error('Chọn tệp CSV có dữ liệu.')
      if (!required) throw new Error('Chọn ít nhất một mô hình.')
      const imported = await api<{dataset_key: string; valid: number; rejected: number; duplicates: number;
        errors: {row: number; message: string}[]}>('/transactions/csv' + search({name: file.name, model_version_id: required.id}), {
        method: 'POST', headers: {'Content-Type': 'text/csv'}, body: file,
      })
      const rejected = imported.errors.slice(0, 3).map(item => `Dòng ${item.row}: ${item.message}`).join(' ')
      setCsvSummary(`${fmt(imported.valid)} dòng hợp lệ, ${fmt(imported.rejected)} dòng bị bỏ qua. ${rejected}`)
      if (!imported.valid) throw new Error('CSV không có dòng hợp lệ để chấm điểm.')
      const result = await json<DemoGroup>('/demo/groups', {test_type: 'BATCH', dataset_key: imported.dataset_key, model_ids: selected})
      setGroup(result.group_id)
    }, 'Đã đưa dữ liệu vào hàng đợi chấm điểm.')
  }

  return <>
    <PageHeader title="Kiểm thử hệ thống" description="Phát lại giao dịch lịch sử, chấm điểm CSV hoặc thử thay đổi số tiền và chính sách chi phí."/>
    <div className="demo-tabs" aria-label="Phương thức kiểm thử">{Object.entries(TABS).map(([id, title]) =>
      <button key={id} aria-pressed={tab === id} className={tab === id ? 'primary' : ''}
        onClick={() => setTab(id as keyof typeof TABS)}>{title}</button>)}</div>
    {config.error && <State error={config.error}/>}
    {config.data && !available.length && <p className="notice error" role="status">
      Chưa có trọng số mô hình đã xác minh. Có thể xem các số liệu đã lưu trong <Link to="/models">So sánh mô hình</Link>.
    </p>}
    {tab === 'REPLAY' && <Section title="Phát lại giao dịch lịch sử">
      <State error={research.error}/>
      <div className="form-body">
        <p>Tập Test gồm {fmt(research.data?.split_counts[2][0])} giao dịch cuối sau khi bỏ trùng và chia theo thời gian 60% / 20% / 20%.
          Replay mô phỏng luồng tiếp nhận cho Analyst theo thứ tự thời gian.</p>
        {research.data && !research.data.dataset_present && <Notice error="Thiếu dataset/creditcard.csv gốc của nhóm nghiên cứu."/>}
        <form className="actions" onSubmit={replay}>
          <label>Tốc độ<select value={rate} onChange={e => setRate(+e.target.value)}>{SPEEDS.map(speed =>
            <option key={speed} value={speed}>{speed} giao dịch/giây</option>)}</select></label>
          <label>Số giao dịch phát lại<input type="number" name="limit" min={1} max={research.data?.split_counts[2][0]} defaultValue={200} placeholder="Toàn bộ tập Test"/></label>
          <button className="primary" disabled={action.busy || !available.length || !research.data?.dataset_present}>Bắt đầu phát lại</button>
        </form>
      </div>
    </Section>}
    {tab === 'BATCH' && <Section title="Chấm điểm tệp CSV">
      <form className="form-body" onSubmit={batch}>
        <p>Dùng CSV UTF-8 có Amount và các đặc trưng theo mô hình. Time, TransactionId và Class là tùy chọn. Class dùng để đánh giá sau khi chấm điểm.</p>
        <label>Tệp CSV<input type="file" name="csv" accept=".csv,text/csv" required/></label>
        {!!available.length && <fieldset className="model-choices"><legend>Mô hình chấm điểm</legend>
          {available.map(model => <label key={model.id} className="check-label"><input type="checkbox" name="model" value={model.id} defaultChecked/>{model.label}</label>)}
        </fieldset>}
        <p>Kịch bản {config.data?.scenario ?? '—'} · Giới hạn lượt kiểm tra cho mỗi mô hình hỗ trợ chi phí {config.data?.review_limit ?? 'Không giới hạn'}</p>
        <div><button className="primary" disabled={action.busy || !available.length}>Tải tệp và chấm điểm</button></div>
        {csvSummary && <p role="status">{csvSummary}</p>}
      </form>
    </Section>}
    {tab === 'WHAT_IF' && <WhatIf enabled={!!available.length} datasetPresent={!!research.data?.dataset_present} scenario={config.data?.scenario ?? 'B'}/>}
    <Notice {...action}/>
    {tab !== 'WHAT_IF' && <>
      {!!groups.data?.length && <div className="actions group-picker"><label>Đợt kiểm thử gần đây<select value={group ?? ''} onChange={e => setGroup(e.target.value || undefined)}>
        <option value="">Chọn đợt kiểm thử</option>{groups.data.map(item => <option key={item.group_id} value={item.group_id}>
          {item.name} · {item.group_id.slice(0, 8)}</option>)}</select></label></div>}
      {group && <LiveGroup key={group} id={group}/>}
    </>}
  </>
}

function LiveGroup({ id }: {id: string}) {
  const path = '/demo/groups/' + id
  const group = useQuery<DemoGroup>(path)
  const [offset, setOffset] = useState(0)
  const rows = useQuery<DemoResult[]>(path + '/results' + search({offset, newest: true}))
  const active = group.data?.runs.some(run => LIVE.includes(run.status) && !run.configuration_json.paused)
  const refresh = () => { group.refresh(); rows.refresh() }
  const action = useAction(refresh)
  useEffect(() => {
    if (!active) return
    const timer = window.setInterval(() => {group.refresh(); rows.refresh()}, 1200)
    return () => window.clearInterval(timer)
  }, [active, group.refresh, rows.refresh])
  const live = group.data?.runs.find(run => LIVE.includes(run.status))
  const first = live ?? group.data?.runs[0]
  const paused = live?.configuration_json.paused
  const replay = first?.test_type === 'REPLAY'
  const control = (name: string, value?: number) => void action.run(() => json(path + '/control', {action: name, rate: value}), '')

  return <Section title="Tiến độ và kết quả" actions={<Link className="button" to={'/models?group=' + id}>So sánh mô hình</Link>}>
    <State loading={group.loading && !first} error={group.error}>
      {first && live && <div className="actions group-controls">
        {replay && <><button onClick={() => control(paused ? 'resume' : 'pause')} disabled={action.busy}>{paused ? 'Tiếp tục' : 'Tạm dừng'}</button>
          <select aria-label="Tốc độ đang phát" disabled={action.busy} value={first.configuration_json.rate} onChange={e => control('speed', +e.target.value)}>
            {SPEEDS.map(speed => <option key={speed} value={speed}>{speed} giao dịch/giây</option>)}</select></>}
        <button onClick={() => control('stop')} disabled={action.busy}>Dừng</button>
      </div>}
      <Notice {...action}/>
      <div className="model-progress">{group.data?.runs.map(run => {
        const processed = run.configuration_json.limit - run.metrics_json.remaining
        const seconds = run.started_at ? Math.max(0, (new Date(run.completed_at ?? Date.now()).getTime() - Date.parse(run.started_at)) / 1000) : 0
        return <div key={run.id}><strong>{run.model.label}</strong><Badge value={run.configuration_json.paused && LIVE.includes(run.status) ? 'PAUSED' : run.status}/>
          <progress max={run.configuration_json.limit} value={processed} aria-label={'Tiến độ ' + run.model.label}/>
          <p>{fmt(processed)} / {fmt(run.configuration_json.limit)} giao dịch · {fmt(seconds)} giây
            {run.metrics_json.failed > 0 && ` · ${run.metrics_json.failed} lỗi`}</p>
          {run.metrics_json.policy?.decision_counts && <p>{fmt(run.metrics_json.policy.decision_counts.REVIEW)} lượt kiểm tra · chi phí kỳ vọng {fmt(run.metrics_json.policy.expected_cost)}</p>}
          {run.metrics_json.failure && <Notice error={run.metrics_json.failure.message}/>}
        </div>
      })}</div>
      <State loading={rows.loading && !rows.data} error={rows.error} empty={!rows.data?.length} message="Chưa có giao dịch được chấm điểm trong đợt này.">
        {group.data && <ResearchResults rows={rows.data ?? []} runs={group.data.runs}/>}
      </State>
      <Pager offset={offset} setOffset={setOffset} count={rows.data?.length ?? 0}/>
    </State>
  </Section>
}

interface ChangeValue {
  threshold: number; raw_score: number | null; predicted_prob: number | null; calibrated_prob: number | null
  decision: string; costs: Record<string, number> | null; review_benefit: number | null
}
interface WhatIfResult {
  original_amount: number; changed_amount: number; original_scenario: Scenario; changed_scenario: Scenario
  models: {model: {id: number; label: string}; before: ChangeValue; after: ChangeValue}[]
}

function WhatIf({ enabled, datasetPresent, scenario }: {enabled: boolean; datasetPresent: boolean; scenario: Scenario}) {
  const [offset, setOffset] = useState(0)
  const txs = useQuery<{total: number; rows: {test_row: number; amount: number; time: number}[]}>(datasetPresent ? '/demo/test-transactions' + search({offset}) : null)
  const [result, setResult] = useState<WhatIfResult>()
  const action = useAction()
  function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const amount = data.get('amount')
    void action.run(async () => setResult(await json('/demo/what-if', {
      test_row: Number(data.get('test_row')), amount: amount === '' ? null : Number(amount), scenario: data.get('scenario'),
    })), '')
  }
  return <Section title="Thí nghiệm giả định trên một giao dịch">
    {!datasetPresent && <Notice error="Cần dataset/creditcard.csv gốc để chọn giao dịch."/>}
    <State loading={txs.loading} error={txs.error}>
      <form className="form-body" onSubmit={compare}>
        <p>Kết quả ban đầu dùng cấu hình hiện tại. Mỗi giao dịch được xét riêng, ngoài giới hạn lượt kiểm tra theo lô.</p>
        <div className="actions"><label>Giao dịch trong tập Test<select name="test_row" required disabled={!txs.data?.rows.length}>
          {txs.data?.rows.map(tx => <option key={tx.test_row} value={tx.test_row}>Test #{tx.test_row} · số tiền {fmt(tx.amount)} · Time {fmt(tx.time)} s</option>)}
        </select></label><label>Amount giả định<input name="amount" type="number" min={0} step="any" placeholder="Giữ số tiền gốc"/></label>
          <label>Kịch bản<select key={scenario} name="scenario" defaultValue={scenario}>{['A', 'B', 'C'].map(item => <option key={item}>{item}</option>)}</select></label>
          <button className="primary" disabled={!enabled || !txs.data?.rows.length || action.busy}>So sánh trước và sau</button></div>
      </form>
      <Pager offset={offset} count={txs.data?.rows.length ?? 0} setOffset={setOffset}/>
    </State>
    <Notice {...action}/>
    {result && <div className="table-wrap"><table><thead><tr><th>Mô hình</th>
      <th>Ban đầu · {fmt(result.original_amount)} · Kịch bản {result.original_scenario}</th>
      <th>Giả định · {fmt(result.changed_amount)} · Kịch bản {result.changed_scenario}</th><th>Giải thích</th></tr></thead>
      <tbody>{result.models.map(({model, before, after}) => <tr key={model.id}><th>{model.label}</th>
        {[before, after].map((value, i) => <td key={i}><Badge value={value.decision}/>
          <small className="cell-note">{value.raw_score == null ? `Xác suất ${percent(value.calibrated_prob ?? value.predicted_prob)}` : `Điểm bất thường ${fmt(value.raw_score)}`}</small>
          {value.costs && <small className="cell-note">Duyệt {fmt(value.costs.APPROVE)} · Kiểm tra {fmt(value.costs.REVIEW)} · Chặn {fmt(value.costs.RECOMMEND_BLOCK)}</small>}
        </td>)}
        <td>{before.calibrated_prob !== after.calibrated_prob || before.predicted_prob !== after.predicted_prob || before.raw_score !== after.raw_score
          ? 'Điểm suy luận thay đổi khi chấm lại với Amount giả định. ' : 'Điểm suy luận giữ nguyên. '}
          {after.costs ? 'Quyết định dựa trên xác suất đã hiệu chỉnh, Amount và chi phí của từng hành động.' : 'Quyết định dựa trên ngưỡng của mô hình.'}</td>
      </tr>)}</tbody></table></div>}
  </Section>
}
