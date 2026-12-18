import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Notice, PageHeader, Pager, Section, State } from '../components/ui'
import { count, percent, txTime, usd } from '../components/format'
import { DecisionSummary, ResearchResults } from '../components/ResearchResults'
import { useAction } from '../hooks/useAction'
import { useQuery } from '../hooks/useQuery'
import { api, json, search } from '../services/api'
import { SCENARIO_LIST, type DemoGroup, type DemoResult, type GroupSummary, type QuickConfig, type ResearchStatus, type Scenario } from '../types/demo'

const SPEEDS = [1, 2, 5, 10]
const SIZES = [100, 200, 500, 1000]
const TABS = { REPLAY: 'Phát lại giao dịch', BATCH: 'Tải tệp CSV', WHAT_IF: 'Thử một giao dịch' }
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
  const model = available.find(item => item.id === config.data?.primary_model_id) ?? available[0]
  const testSize = research.data?.split_counts[2][0]
  const ready = !!research.data?.dataset_present && !!research.data?.history_present

  function replay(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = new FormData(event.currentTarget).get('limit')
    void action.run(async () => {
      const result = await json<DemoGroup>('/demo/groups', {test_type: 'REPLAY', rate, limit: Number(value)})
      setGroup(result.group_id)
    }, 'Đã bắt đầu phát lại. Giao dịch cần kiểm tra sẽ xuất hiện ở tài khoản nhân viên.')
  }

  function batch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const file = new FormData(event.currentTarget).get('csv')
    setCsvSummary('')
    void action.run(async () => {
      if (!(file instanceof File) || !file.size) throw new Error('Chọn tệp CSV có dữ liệu.')
      if (!model) throw new Error('Chưa có mô hình sẵn sàng.')
      const imported = await api<{dataset_key: string; valid: number; rejected: number; duplicates: number;
        errors: {row: number; message: string}[]}>('/transactions/csv' + search({name: file.name, model_version_id: model.id}), {
        method: 'POST', headers: {'Content-Type': 'text/csv'}, body: file,
      })
      const rejected = imported.errors.slice(0, 3).map(item => `Dòng ${item.row}: ${item.message}`).join(' ')
      setCsvSummary(`Đọc được ${count(imported.valid)} giao dịch hợp lệ${imported.rejected ? `, bỏ qua ${count(imported.rejected)} dòng lỗi. ${rejected}` : '.'}`)
      if (!imported.valid) throw new Error('Tệp không có giao dịch hợp lệ để chấm điểm.')
      const result = await json<DemoGroup>('/demo/groups', {test_type: 'BATCH', dataset_key: imported.dataset_key, model_ids: [model.id]})
      setGroup(result.group_id)
    }, 'Đang chấm điểm tệp.')
  }

  return <>
    <PageHeader title="Chạy thử hệ thống" description="Đưa giao dịch qua mô hình và xem hệ thống quyết định Duyệt, Cần kiểm tra hay Chặn."/>
    <div className="demo-tabs" aria-label="Cách chạy thử">{Object.entries(TABS).map(([id, title]) =>
      <button key={id} aria-pressed={tab === id} className={tab === id ? 'primary' : ''}
        onClick={() => setTab(id as keyof typeof TABS)}>{title}</button>)}</div>
    {config.error && <State error={config.error}/>}
    {config.data && !available.length && <p className="notice error" role="status">
      Chưa có mô hình sẵn sàng. Kiểm tra tệp mô hình trong mục <Link to="/policies">Cấu hình</Link>.
    </p>}
    {tab === 'REPLAY' && <Section title="Phát lại giao dịch theo thời gian">
      <State error={research.error}/>
      <div className="form-body">
        <p>Tập kiểm tra gồm {count(testSize)} giao dịch cuối cùng (20% dữ liệu, mô hình chưa từng thấy khi học).
          Giao dịch được đưa vào lần lượt như đang diễn ra thật; giao dịch cần kiểm tra sẽ chuyển sang hàng đợi của nhân viên.</p>
        {research.data && !ready && <Notice error={`Thiếu tệp ${research.data.dataset_file} hoặc ${research.data.history_file} trong thư mục DACN.`}/>}
        <form className="actions" onSubmit={replay}>
          <label>Số giao dịch<select name="limit" defaultValue={200}>{SIZES.map(size =>
            <option key={size} value={size}>{count(size)} giao dịch</option>)}</select></label>
          <label>Tốc độ<select value={rate} onChange={e => setRate(+e.target.value)}>{SPEEDS.map(speed =>
            <option key={speed} value={speed}>{speed} giao dịch/giây</option>)}</select></label>
          <button className="primary" disabled={action.busy || !model || !ready}>Bắt đầu</button>
        </form>
      </div>
    </Section>}
    {tab === 'BATCH' && <Section title="Chấm điểm một tệp giao dịch">
      <form className="form-body" onSubmit={batch}>
        <p>Tệp CSV có cùng cột với dữ liệu gốc (ví dụ <code>ieee_test_mau_2000.csv</code>). Bắt buộc có TransactionDT và TransactionAmt;
          nếu có cột isFraud, hệ thống dùng nó để đối chiếu kết quả sau khi chấm.</p>
        <label>Tệp CSV<input type="file" name="csv" accept=".csv,text/csv" required/></label>
        <p className="cell-note">Mức chi phí {config.data?.scenario ?? '—'} · tối đa {config.data?.review_limit == null ? 'không giới hạn' : count(config.data.review_limit)} giao dịch cần kiểm tra mỗi tệp.</p>
        <div><button className="primary" disabled={action.busy || !model || !research.data?.history_present}>Tải lên và chấm điểm</button></div>
        {csvSummary && <p role="status">{csvSummary}</p>}
      </form>
    </Section>}
    {tab === 'WHAT_IF' && <WhatIf enabled={!!model} datasetPresent={ready} scenario={config.data?.scenario ?? 'Vừa'}/>}
    <Notice {...action}/>
    {tab !== 'WHAT_IF' && <>
      {!!groups.data?.length && <div className="actions group-picker"><label>Lần chạy gần đây<select value={group ?? ''} onChange={e => setGroup(e.target.value || undefined)}>
        <option value="">Chọn lần chạy</option>{groups.data.map(item => <option key={item.group_id} value={item.group_id}>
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

  return <Section title="Tiến độ và kết quả" actions={first?.status === 'COMPLETED' ?
    <Link className="button" to={'/models?group=' + id}>Xem đánh giá</Link> : undefined}>
    <State loading={group.loading && !first} error={group.error}>
      {first && live && <div className="actions group-controls">
        {replay && <><button onClick={() => control(paused ? 'resume' : 'pause')} disabled={action.busy}>{paused ? 'Tiếp tục' : 'Tạm dừng'}</button>
          <select aria-label="Tốc độ đang phát" disabled={action.busy} value={first.configuration_json.rate} onChange={e => control('speed', +e.target.value)}>
            {SPEEDS.map(speed => <option key={speed} value={speed}>{speed} giao dịch/giây</option>)}</select></>}
        <button onClick={() => control('stop')} disabled={action.busy}>Dừng</button>
      </div>}
      <Notice {...action}/>
      {group.data?.runs.map(run => {
        const processed = run.configuration_json.limit - run.metrics_json.remaining
        const seconds = run.started_at ? Math.max(0, (new Date(run.completed_at ?? Date.now()).getTime() - Date.parse(run.started_at)) / 1000) : 0
        return <div key={run.id} className="run-progress">
          <div className="run-progress-head"><Badge value={run.configuration_json.paused && LIVE.includes(run.status) ? 'PAUSED' : run.status}/>
            <span>{count(processed)} / {count(run.configuration_json.limit)} giao dịch · {count(seconds)} giây
              {run.metrics_json.failed > 0 && ` · ${run.metrics_json.failed} lỗi`}</span></div>
          <progress max={run.configuration_json.limit} value={processed} aria-label="Tiến độ"/>
          {run.metrics_json.policy?.decision_counts && <DecisionSummary counts={run.metrics_json.policy.decision_counts}/>}
          {run.metrics_json.failure && <Notice error={run.metrics_json.failure.message}/>}
        </div>
      })}
      <State loading={rows.loading && !rows.data} error={rows.error} empty={!rows.data?.length} message="Chưa có giao dịch được chấm điểm.">
        {group.data && <ResearchResults rows={rows.data ?? []} runs={group.data.runs}/>}
      </State>
      <Pager offset={offset} setOffset={setOffset} count={rows.data?.length ?? 0}/>
    </State>
  </Section>
}

interface ChangeValue {
  calibrated_prob: number | null; decision: string; costs: Record<string, number> | null
}
interface WhatIfResult {
  original_amount: number; changed_amount: number; original_scenario: Scenario; changed_scenario: Scenario
  models: {model: {id: number; label: string}; before: ChangeValue; after: ChangeValue}[]
}
interface TestRow {test_row: number; transaction_id: number; amount: number; time: number}

function WhatIf({ enabled, datasetPresent, scenario }: {enabled: boolean; datasetPresent: boolean; scenario: Scenario}) {
  const [offset, setOffset] = useState(0)
  const txs = useQuery<{total: number; rows: TestRow[]}>(datasetPresent ? '/demo/test-transactions' + search({offset}) : null)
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
  const value = result?.models[0]
  return <Section title="Thử thay đổi một giao dịch">
    {!datasetPresent && <Notice error="Cần tệp tập kiểm tra trong thư mục DACN để chọn giao dịch."/>}
    <State loading={txs.loading} error={txs.error}>
      <form className="form-body" onSubmit={compare}>
        <p>Chọn một giao dịch thật trong tập kiểm tra, đổi số tiền hoặc mức chi phí, rồi xem quyết định thay đổi ra sao.</p>
        <div className="actions"><label>Giao dịch<select name="test_row" required disabled={!txs.data?.rows.length}>
          {txs.data?.rows.map(tx => <option key={tx.test_row} value={tx.test_row}>#{tx.transaction_id} · {usd(tx.amount)} · {txTime(tx.time)}</option>)}
        </select></label><label>Số tiền giả định (USD)<input name="amount" type="number" min={0} step="any" placeholder="Giữ số tiền gốc"/></label>
          <label>Mức chi phí<select key={scenario} name="scenario" defaultValue={scenario}>{SCENARIO_LIST.map(item => <option key={item}>{item}</option>)}</select></label>
          <button className="primary" disabled={!enabled || !txs.data?.rows.length || action.busy}>So sánh</button></div>
      </form>
      <Pager offset={offset} count={txs.data?.rows.length ?? 0} setOffset={setOffset}/>
    </State>
    <Notice {...action}/>
    {result && value && <div className="whatif-grid">
      {([['Ban đầu', result.original_amount, result.original_scenario, value.before],
        ['Giả định', result.changed_amount, result.changed_scenario, value.after]] as const).map(([title, amount, sc, item]) =>
        <article key={title} className="whatif-card"><h3>{title}</h3>
          <p className="cell-note">{usd(amount)} · Mức chi phí {sc}</p>
          <div className="whatif-decision"><Badge value={item.decision}/><span>Xác suất gian lận <strong>{percent(item.calibrated_prob)}</strong></span></div>
          {item.costs && <dl className="metric-pairs"><dt>Chi phí nếu duyệt</dt><dd>{usd(item.costs.APPROVE)}</dd>
            <dt>Chi phí nếu kiểm tra</dt><dd>{usd(item.costs.REVIEW)}</dd><dt>Chi phí nếu chặn</dt><dd>{usd(item.costs.RECOMMEND_BLOCK)}</dd></dl>}
        </article>)}
      <p className="form-body cell-note">Hệ thống chọn hành động có chi phí kỳ vọng thấp nhất. Số tiền lớn hơn làm cả chi phí bỏ sót lẫn chi phí chặn nhầm tăng,
        nên cùng một mức nghi ngờ có thể chuyển từ Duyệt sang Cần kiểm tra, còn chi phí kiểm tra thì không đổi.</p>
    </div>}
  </Section>
}
