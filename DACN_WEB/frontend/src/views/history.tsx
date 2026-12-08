import { useState } from 'react'
import { date, label } from '../components/format'
import { PageHeader, Pager, Section, State } from '../components/ui'
import { useQuery } from '../hooks/useQuery'
import { search } from '../services/api'

interface ReviewHistory {
  id: number; transaction_id: number; decision: string; note: string; actor: string; reviewed_at: string
}

export function HistoryPage() {
  const [offset, setOffset] = useState(0)
  const [transactionId, setTransactionId] = useState('')
  const query = useQuery<ReviewHistory[]>('/reviews/history' + search({limit: 25, offset, transaction_id: transactionId, completed_only: true}))
  return <>
    <PageHeader title="Lịch sử xử lý" description="Quyết định của nhân viên được lưu như kết quả xử lý mô phỏng."/>
    <Section title="Giao dịch đã xử lý">
      <form className="filter-bar" onSubmit={e => {
        e.preventDefault(); setOffset(0); setTransactionId(String(new FormData(e.currentTarget).get('id') ?? ''))
      }}><label>Mã giao dịch<input type="number" min={1} max={2147483647} name="id"/></label><button>Lọc lịch sử</button></form>
      <State loading={query.loading} error={query.error} empty={!query.data?.length} message="Chưa có giao dịch đã xử lý.">
        <div className="table-wrap"><table><thead><tr><th>Giao dịch</th><th>Quyết định</th><th>Nhân viên</th><th>Ghi chú</th><th>Thời điểm</th></tr></thead>
          <tbody>{query.data?.map(row => <tr key={row.id}><th>#{row.transaction_id}</th><td>{label(row.decision)}</td>
            <td>{row.actor}</td><td>{row.note}</td><td>{date(row.reviewed_at)}</td></tr>)}</tbody></table></div>
      </State>
      <Pager offset={offset} count={query.data?.length ?? 0} setOffset={setOffset}/>
    </Section>
  </>
}
