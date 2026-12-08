import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, ChartNoAxesCombined, ClipboardCheck, Database, ListChecks, ShieldCheck } from 'lucide-react'
import { useQuery } from '../hooks/useQuery'
import { Badge, PageHeader, Section, State } from '../components/ui'
import { date, fmt, label } from '../components/format'

type Dashboard = {
  total: number; evaluated: number; unevaluated: number; prediction_count: number;
  decisions: Record<string, number>; review_states: Record<string, number>;
  timeline: { day: string; count: number }[];
  recent: { id: number; created_at: string; amount: number; system_decision: string | null }[];
  models: { id: number; name: string; version: string; availability: string }[];
  recent_reviews: {id:number; event:string; analyst_decision:string | null; reviewed_at:string; transaction_id:number; username:string}[];
  inference_available: boolean;
}

export function DashboardPage() {
  const [days, setDays] = useState(14)
  const query = useQuery<Dashboard>('/dashboard?days=' + days)
  const d = query.data
  const peak = Math.max(1, ...(d?.timeline.map(item => item.count) ?? []))
  return <>
    <PageHeader title="Tổng quan giám sát" description="Theo dõi giao dịch và tiến độ kiểm tra trong môi trường mô phỏng."
      action={<label className="compact-label">Khoảng thời gian<select aria-label="Khoảng thời gian" value={days} onChange={e => setDays(Number(e.target.value))}><option value={7}>7 ngày</option><option value={14}>14 ngày</option><option value={30}>30 ngày</option></select></label>}/>
    <State loading={query.loading} error={query.error}>{d && <>
      <div className="stats">
        {[
          { name: 'Tổng giao dịch', value: d.total, icon: Database, tone: 'violet', detail: 'Giao dịch duy nhất' },
          { name: 'Đã đánh giá', value: d.evaluated, icon: ClipboardCheck, tone: 'green', detail: fmt(d.prediction_count) + ' lượt dự đoán' },
          { name: 'Chưa đánh giá', value: d.unevaluated, icon: ChartNoAxesCombined, tone: 'blue', detail: 'Chờ kết quả suy luận' },
          { name: 'Chờ tiếp nhận', value: d.review_states.PENDING_REVIEW, icon: ListChecks, tone: 'amber', detail: 'Lượt kiểm tra vận hành' },
        ].map(({name, value, icon: Icon, tone, detail}) =>
          <article className="card metric" key={name}><div><span className={'metric-icon ' + tone}><Icon size={19}/></span><span>{name}</span></div><strong>{fmt(value)}</strong><small>{detail}</small></article>
        )}
      </div>
      <div className="dashboard-grid">
        <Section title="Giao dịch theo ngày" actions={<span className="muted">UTC</span>}>
          <div className="chart" role="img" aria-label={d.timeline.map(day => day.day + ': ' + day.count).join('; ')}>
            <div className="chart-grid"><span>{fmt(peak)}</span><span>{fmt(peak / 2)}</span><span>0</span></div>
            <div className="chart-data">{d.timeline.map((day, idx) => <div className="bar-column" key={day.day} title={day.day + ' · ' + day.count + ' giao dịch'}><div className="bar" style={{ height: (day.count ? day.count / peak * 100 : 1) + '%' }}/><span>{idx % (days === 30 ? 5 : 2) === 0 ? day.day.slice(5).split('-').reverse().join('/') : ''}</span></div>)}</div>
          </div>
        </Section>
        <Section title="Phân bố quyết định">
          <div className="distribution">{Object.entries(d.decisions).map(([decision, count]) => <div key={decision}>
            <div><Badge value={decision}/><strong>{fmt(count)}</strong></div>
            <progress className={decision.toLowerCase()} value={count} max={Math.max(1, d.evaluated)} aria-label={label(decision)}/>
          </div>)}</div>
        </Section>
      </div>
      <div className="dashboard-grid lower">
        <Section title="Giao dịch gần đây" actions={<Link className="text-link" to="/transactions">Xem giao dịch <ArrowUpRight size={15}/></Link>}>
          <State empty={!d.recent.length} message="Chưa có giao dịch vận hành trong khoảng này.">
            <div className="table-wrap"><table><thead><tr><th>Mã giao dịch</th><th>Số tiền</th><th>Tiếp nhận</th><th>Quyết định</th></tr></thead>
            <tbody>{d.recent.map(row => <tr key={row.id}><td><Link to={'/transactions/' + row.id}>#{row.id}</Link></td><td>{fmt(row.amount)}</td><td>{date(row.created_at)}</td><td><Badge value={row.system_decision}/></td></tr>)}</tbody></table></div>
          </State>
        </Section>
        <Section title="Trạng thái vận hành">
          <div className="status-stack"><div className="inference"><ShieldCheck size={19}/><div><strong>Suy luận AI</strong><p>{d.inference_available ? 'Có mô hình khả dụng' : 'Chưa có mô hình khả dụng'}</p></div></div>
            {d.models.map(model => <div key={model.id} className="status-pair"><span>{model.name} · {model.version}</span><Badge value={model.availability}/></div>)}
            {Object.entries(d.review_states).filter(([state]) => state !== 'PENDING_REVIEW').map(([status, count]) => <div className="status-pair" key={status}><span>{label(status)}</span><strong>{fmt(count)}</strong></div>)}
          </div>
        </Section>
      </div>
      <Section title="Hoạt động kiểm tra gần đây" actions={<Link className="text-link" to="/history">Xem lịch sử <ArrowUpRight size={15}/></Link>}>
        <State empty={!d.recent_reviews.length} message="Chưa có hoạt động kiểm tra trong khoảng này.">
          <div className="table-wrap"><table><thead><tr><th>Giao dịch</th><th>Nhân viên</th><th>Thao tác</th><th>Thời điểm</th></tr></thead>
          <tbody>{d.recent_reviews.map(row => <tr key={row.id}><td><Link to={'/transactions/' + row.transaction_id}>#{row.transaction_id}</Link></td><td>{row.username}</td><td>{label(row.analyst_decision ?? row.event)}</td><td>{date(row.reviewed_at)}</td></tr>)}</tbody></table></div>
        </State>
      </Section>
    </>}</State>
  </>
}
