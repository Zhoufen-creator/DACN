import { useState, type FormEvent } from 'react'
import { Badge, Notice, PageHeader, Section, State } from '../components/ui'
import { useAction } from '../hooks/useAction'
import { useQuery } from '../hooks/useQuery'
import { json } from '../services/api'
import type { QuickConfig, ResearchStatus, Scenario } from '../types/demo'

const SCENARIOS = { A: 'Kiểm tra 5 · Chặn nhầm 30', B: 'Kiểm tra 10 · Chặn nhầm 50', C: 'Kiểm tra 25 · Chặn nhầm 50' }

export function QuickConfigPage() {
  const config = useQuery<QuickConfig>('/demo/config')
  const research = useQuery<ResearchStatus>('/demo/research')
  const action = useAction(config.refresh)
  const [draft, setDraft] = useState<Pick<QuickConfig, 'primary_model_id' | 'scenario' | 'review_limit'>>()
  const current = config.data
  const values = draft ?? (current && {primary_model_id: current.preferred_model_id, scenario: current.scenario, review_limit: current.review_limit})
  const save = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!values) return
    const {primary_model_id, scenario, review_limit} = values
    void action.run(async () => {
      await json('/demo/config', {primary_model_id, scenario, review_limit}, 'PUT'); setDraft(undefined)
    }, 'Đã áp dụng cấu hình cho các đợt kiểm thử mới.')
  }
  return <>
    <PageHeader title="Cấu hình nhanh" description="Chọn mô hình phục vụ Analyst và kịch bản áp dụng cho lần kiểm thử tiếp theo."/>
    <Section title="Thiết lập đang áp dụng">
      <State loading={config.loading && !current} error={config.error}>
        {current && values && <form className="form-body" onSubmit={save}>
          <div className="actions">
            <label>Mô hình chính<select value={values.primary_model_id ?? ''}
              onChange={e => setDraft({...values, primary_model_id: e.target.value === '' ? null : +e.target.value})}>
              <option value="">Tự động ưu tiên XGBoost</option>
              {values.primary_model_id !== null && !current.models.some(model => model.id === values.primary_model_id) &&
                <option value={values.primary_model_id}>Mô hình đã chọn đang thiếu tệp</option>}
              {current.models.map(model => <option key={model.id} value={model.id}>{model.label}</option>)}
            </select></label>
            <label>Kịch bản chi phí<select value={values.scenario} onChange={e => setDraft({...values, scenario: e.target.value as Scenario})}>
              {Object.entries(SCENARIOS).map(([id, title]) => <option key={id} value={id}>{id} · {title}</option>)}
            </select></label>
            <label>Giới hạn lượt kiểm tra mỗi lô<input type="number" min={0} max={1_000_000} placeholder="Không giới hạn"
              value={values.review_limit ?? ''} onChange={e => setDraft({...values, review_limit: e.target.value === '' ? null : +e.target.value})}/></label>
          </div>
          <p>Giả định người kiểm tra nhận ra toàn bộ giao dịch gian lận khi Review. Chi phí cùng đơn vị với Amount.</p>
          <p>Đang áp dụng {current.models.find(row => row.id === current.primary_model_id)?.label ?? 'chưa có mô hình chính'} · Kịch bản {current.scenario} · {current.review_limit ?? 'Không giới hạn'} lượt mỗi lô.</p>
          <Notice {...action}/>
          <div><button className="primary" disabled={(values.primary_model_id !== null && !current.models.some(model => model.id === values.primary_model_id)) || !draft || action.busy}>Áp dụng</button></div>
        </form>}
      </State>
    </Section>
    <Section title="Tệp mô hình và dữ liệu nghiên cứu">
      <State loading={research.loading} error={research.error}>
        <div className="table-wrap"><table><thead><tr><th>Thành phần</th><th>Đường dẫn</th><th>Trạng thái tệp</th></tr></thead>
          <tbody>{research.data && <><tr><th>Dữ liệu nghiên cứu</th><td>dataset/creditcard.csv</td>
            <td><Badge value={research.data.dataset_present ? 'FOUND' : 'MISSING'}/></td></tr>
            {research.data.artifacts.map(item => <tr key={item.path}><th>{item.name}</th><td>{item.path}</td>
              <td><Badge value={item.present ? 'FOUND' : 'MISSING'}/></td></tr>)}</>}</tbody>
        </table></div>
      </State>
    </Section>
  </>
}
