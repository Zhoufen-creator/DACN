import { useState, type FormEvent } from 'react'
import { Badge, Notice, PageHeader, Section, State } from '../components/ui'
import { useAction } from '../hooks/useAction'
import { useQuery } from '../hooks/useQuery'
import { json } from '../services/api'
import type { QuickConfig, ResearchStatus, Scenario } from '../types/demo'

const SCENARIOS: Record<Scenario, string> = {
  'Thấp': 'nhân viên kiểm tra 5,6 phút, $3,45 mỗi giao dịch',
  'Vừa': 'nhân viên kiểm tra 10 phút, $6,15 mỗi giao dịch (mặc định)',
  'Cao': 'nhân viên kiểm tra 15 phút, $9,23 mỗi giao dịch',
}

export function QuickConfigPage() {
  const config = useQuery<QuickConfig>('/demo/config')
  const research = useQuery<ResearchStatus>('/demo/research')
  const action = useAction(config.refresh)
  const [draft, setDraft] = useState<Pick<QuickConfig, 'scenario' | 'review_limit'>>()
  const current = config.data
  const values = draft ?? (current && {scenario: current.scenario, review_limit: current.review_limit})
  const save = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!values || !current) return
    void action.run(async () => {
      await json('/demo/config', {primary_model_id: current.preferred_model_id, ...values}, 'PUT'); setDraft(undefined)
    }, 'Đã áp dụng cho các lần chạy mới.')
  }
  return <>
    <PageHeader title="Cấu hình" description="Chọn mức chi phí mà hệ thống dùng để quyết định Duyệt, Cần kiểm tra hay Chặn."/>
    <Section title="Chi phí quyết định">
      <State loading={config.loading && !current} error={config.error}>
        {current && values && <form className="form-body" onSubmit={save}>
          <div className="actions">
            <label>Mức chi phí<select value={values.scenario} onChange={e => setDraft({...values, scenario: e.target.value as Scenario})}>
              {Object.entries(SCENARIOS).map(([id, title]) => <option key={id} value={id}>{id} · {title}</option>)}
            </select></label>
            <label>Tối đa giao dịch cần kiểm tra mỗi tệp<input type="number" min={0} max={1_000_000} placeholder="Không giới hạn"
              value={values.review_limit ?? ''} onChange={e => setDraft({...values, review_limit: e.target.value === '' ? null : +e.target.value})}/></label>
          </div>
          <p className="cell-note">Với mỗi giao dịch, hệ thống ước lượng chi phí của ba hành động (duyệt: có thể mất tiền nếu là gian lận;
            kiểm tra: tốn công nhân viên; chặn: làm phiền khách thật nếu chặn nhầm) và chọn hành động rẻ nhất.
            Khi tải tệp, nếu số giao dịch cần kiểm tra vượt giới hạn, hệ thống giữ những giao dịch đáng kiểm tra nhất.</p>
          <p className="cell-note">Chi phí lấy theo số liệu thực tế: lương nhân viên điều tra 36,92 USD/giờ (Cục Thống kê Lao động Mỹ);
            chặn nhầm một khách thật mất 33% lợi nhuận gộp của giao dịch đó, cộng phần lợi nhuận của khoảng 299 USD khách thường chi
            trong 30 ngày sau, vì 27% khách bị chặn nhầm sẽ không quay lại. Giao dịch càng lớn, chặn nhầm càng đắt.</p>
          <Notice {...action}/>
          <div><button className="primary" disabled={!draft || action.busy}>Áp dụng</button></div>
        </form>}
      </State>
    </Section>
    <Section title="Tệp dữ liệu và mô hình">
      <State loading={research.loading} error={research.error}>
        <div className="table-wrap"><table><thead><tr><th>Thành phần</th><th>Tệp</th><th>Trạng thái</th></tr></thead>
          <tbody>{research.data && <>
            <tr><th>Tập kiểm tra (20% giao dịch cuối)</th><td><code>{research.data.dataset_file}</code></td>
              <td><Badge value={research.data.dataset_present ? 'FOUND' : 'MISSING'}/></td></tr>
            <tr><th>Giao dịch trước giai đoạn kiểm tra</th><td><code>{research.data.history_file}</code></td>
              <td><Badge value={research.data.history_present ? 'FOUND' : 'MISSING'}/></td></tr>
            {research.data.artifacts.map(item => <tr key={item.path}><th>{item.name}</th><td><code>{item.path}</code></td>
              <td><Badge value={item.present ? 'FOUND' : 'MISSING'}/></td></tr>)}</>}</tbody>
        </table></div>
      </State>
    </Section>
  </>
}
