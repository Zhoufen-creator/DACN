import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../hooks/useAuth'
import { json, search } from '../services/api'
import { useQuery } from '../hooks/useQuery'
import { useAction } from '../hooks/useAction'
import { Badge, Notice, PageHeader, Pager, Section, State } from '../components/ui'
import { date, fmt, label, percent } from '../components/format'
import type { AnalystResult } from '../types/demo'

export function ReviewsPage() {
  const { user } = useAuth()
  const [status, setStatus] = useState('PENDING_REVIEW')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<AnalystResult>()
  const queue = useQuery<AnalystResult[]>('/reviews' + search({status, limit: 25, offset}))
  const feed = useQuery<AnalystResult[]>('/reviews/feed?limit=10')
  const action = useAction(queue.refresh)
  useEffect(() => {
    const timer = window.setInterval(() => {queue.refresh(); feed.refresh()}, 1800)
    return () => window.clearInterval(timer)
  }, [queue.refresh, feed.refresh])

  function finish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected) return
    const body = Object.fromEntries(new FormData(event.currentTarget))
    void action.run(async () => {
      await json(`/reviews/${selected.id}/decision`, body)
      setSelected(undefined)
    }, 'Đã lưu vào lịch sử xử lý.')
  }

  return <>
    <PageHeader title="Hàng đợi kiểm tra" description="Các giao dịch cần kiểm tra được ưu tiên theo lợi ích kỳ vọng của việc kiểm tra."/>
    <Section title="Giao dịch cần xử lý" actions={<select aria-label="Trạng thái hàng đợi" value={status} onChange={e => {
      setStatus(e.target.value); setOffset(0); setSelected(undefined)
    }}>{['PENDING_REVIEW', 'IN_PROGRESS'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select>}>
      <Notice {...action}/>
      <State loading={queue.loading && !queue.data} error={queue.error} empty={!queue.data?.length} message="Không có giao dịch cần xử lý ở trạng thái này.">
        <div className="table-wrap"><table><thead><tr><th>Giao dịch</th><th>Số tiền</th><th>Xác suất gian lận</th><th>Đề xuất</th>
          <th>Chi phí ước tính</th><th>Lợi ích kiểm tra</th><th>Thao tác</th></tr></thead><tbody>{queue.data?.map(row => <tr key={row.id}>
          <ResultCells row={row}/><td><button type="button" onClick={() => setSelected(row)}>
            {row.review_status === 'IN_PROGRESS' && row.assigned_to === user?.id ? 'Xử lý' : 'Chi tiết'}</button></td></tr>)}</tbody></table></div>
      </State>
      <Pager offset={offset} count={queue.data?.length ?? 0} setOffset={setOffset}/>
    </Section>
    {selected && <Section title={'Giao dịch #' + selected.transaction_id} actions={<button onClick={() => setSelected(undefined)}>Đóng</button>}>
      <div className="form-body"><p>Số tiền {fmt(selected.amount)} · Xác suất gian lận {percent(selected.fraud_probability)} · Lợi ích kiểm tra {fmt(selected.review_benefit)}</p>
        {selected.review_status === 'PENDING_REVIEW' && <div><button className="primary" type="button" disabled={action.busy} onClick={() => {
          void action.run(async () => {
            const updated = await json<Partial<AnalystResult>>(`/reviews/${selected.id}/claim`, {})
            setSelected({...selected, ...updated})
          }, 'Đã tiếp nhận giao dịch.')
        }}>Tiếp nhận</button></div>}
        {selected.review_status === 'IN_PROGRESS' && selected.assigned_to === user?.id && <form className="form-body nested-form" onSubmit={finish}>
          <label>Quyết định<select name="decision" required>{['CONFIRM_FRAUD', 'APPROVE_LEGIT'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
          <label>Ghi chú<textarea name="note" required maxLength={2000}/></label>
          <div><button className="primary" disabled={action.busy}>Lưu quyết định</button></div>
        </form>}
      </div>
    </Section>}
    <Section title="Giao dịch vừa tiếp nhận từ Replay">
      <State loading={feed.loading && !feed.data} error={feed.error} empty={!feed.data?.length} message="Chưa có giao dịch phát lại để hiển thị.">
        <div className="table-wrap"><table><thead><tr><th>Giao dịch</th><th>Số tiền</th><th>Xác suất gian lận</th><th>Đề xuất</th>
          <th>Chi phí ước tính</th><th>Lợi ích kiểm tra</th><th>Tiếp nhận lúc</th></tr></thead>
          <tbody>{feed.data?.map(row => <tr key={row.id}><ResultCells row={row}/><td>{date(row.received_at)}</td></tr>)}</tbody></table></div>
      </State>
    </Section>
  </>
}

function ResultCells({ row }: {row: AnalystResult}) {
  return <><th>#{row.transaction_id}</th><td>{fmt(row.amount)}</td><td>{percent(row.fraud_probability)}</td>
    <td><Badge value={row.system_decision}/></td><td>{fmt(row.expected_cost)}</td><td>{fmt(row.review_benefit)}</td></>
}
