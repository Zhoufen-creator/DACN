import { useState, type FormEvent } from 'react'
import { Plus } from 'lucide-react'
import { json, search } from '../services/api'
import { useQuery } from '../hooks/useQuery'
import type { Model } from '../types/registry'
import type { Policy } from '../types/policies'
import { Notice, PageHeader, Pager, Section, State, Values } from '../components/ui'
import { fmt, label, percent, usd } from '../components/format'

const blockCost = (p: Policy) => p.block_margin == null ? fmt(p.false_block_cost)
  : `${percent(p.block_margin)} × (số tiền + ${percent(p.block_churn)} × ${usd(p.block_s_bar)})`
import { useAction } from '../hooks/useAction'

export function PoliciesPage() {
  const [offset, setOffset] = useState(0)
  const [editing, setEditing] = useState<Policy | 'new' | null>(null)
  const [detail, setDetail] = useState<number | null>(null)
  const [activation, setActivation] = useState<Policy | null>(null)
  const query = useQuery<Policy[]>('/policies' + search({ limit: 25, offset }))
  const info = useQuery<Policy>(detail === null ? null : '/manage/policies/' + detail)
  const models = useQuery<Model[]>(activation ? '/manage/models' : null)
  const action = useAction(query.refresh)
  const source = editing && editing !== 'new' ? editing : null
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    void action.run(async () => {
      await json('/manage/policies', { name: data.get('name'), review_cost: Number(data.get('review_cost')),
        false_block_cost: Number(data.get('false_block_cost')), detect_rate: Number(data.get('detect_rate')),
        max_review_limit: data.get('max_review_limit') === '' ? null : Number(data.get('max_review_limit')) })
      setEditing(null)
    }, 'Đã lưu phiên bản mới.')
  }
  return <><PageHeader title="Chính sách quyết định" description="Chi phí và tỷ lệ phát hiện là giả định mô phỏng."
    action={<button className="primary" onClick={() => setEditing('new')}><Plus size={17}/> Tạo chính sách</button>}/>
    <Notice {...action}/>
    {editing && <Section title={editing === 'new' ? 'Chính sách chi phí mới' : 'Tạo phiên bản từ ' + editing.name} actions={<button onClick={() => setEditing(null)}>Đóng</button>}>
      <form key={source?.id ?? 'new'} onSubmit={save} className="form-body"><div className="form-grid">
        <label>Tên chính sách<input name="name" required maxLength={100} defaultValue={source?.name ?? ''}/></label>
        <label>Chi phí kiểm tra<input name="review_cost" required type="number" min={0} step="any" defaultValue={source?.review_cost ?? ''}/></label>
        <label>Chi phí chặn nhầm<input name="false_block_cost" required type="number" min={0} step="any" defaultValue={source?.false_block_cost ?? ''}/></label>
        <label>Tỷ lệ phát hiện (0–1)<input name="detect_rate" required type="number" min={0} max={1} step="any" defaultValue={source?.detect_rate ?? ''}/></label>
        <label>Giới hạn lượt kiểm tra theo lô<input name="max_review_limit" type="number" min={0} max={10000} defaultValue={source?.max_review_limit ?? ''}/></label>
      </div><button className="primary" disabled={action.busy}>Lưu phiên bản</button></form>
    </Section>}
    {activation && <Section title={'Kích hoạt ' + activation.name + ' · v' + activation.version} actions={<button onClick={() => setActivation(null)}>Đóng</button>}>
      <State loading={models.loading} error={models.error}>
        {(() => {
          const choices = models.data?.filter(m => m.is_active && m.availability === 'AVAILABLE' && (activation.decision_method !== 'EXPECTED_COST' || m.calibrator_path)) ?? []
          return choices.length ? <form className="filter-bar" onSubmit={e => {
            e.preventDefault(); const id = Number(new FormData(e.currentTarget).get('model'))
            if (confirm('Kích hoạt chính sách này cho dự đoán mới?')) void action.run(async () => {
              await json('/manage/policies/' + activation.id + '/activate', { model_version_id: id }); setActivation(null)
            })
          }}><label>Mô hình tương thích<select name="model" required>{choices.map(m => <option key={m.id} value={m.id}>{m.name} · {m.version}</option>)}</select></label><button className="primary" disabled={action.busy}>Xác nhận kích hoạt</button></form>
          : <State empty message="Chưa có mô hình đang kích hoạt và tương thích với chính sách."/>
        })()}
      </State>
    </Section>}
    <Section title="Lịch sử phiên bản">
      <State loading={query.loading} error={query.error} empty={!query.data?.length}>
        <div className="table-wrap"><table><thead><tr><th>Chính sách</th><th>Phiên bản</th><th>Phương pháp</th><th>Chi phí kiểm tra / chặn nhầm</th><th>Tỷ lệ phát hiện</th><th>Giới hạn lô</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
        <tbody>{query.data?.map(row => <tr key={row.id}><td><strong>{row.name}</strong></td><td>v{row.version}</td><td>{label(row.decision_method)}</td>
          <td>{fmt(row.review_cost)} / {blockCost(row)}</td><td>{percent(row.detect_rate)}</td><td>{fmt(row.max_review_limit)}</td>
          <td>{row.is_active ? 'Đang áp dụng' : 'Chưa kích hoạt'}</td><td><div className="actions">
            <button onClick={() => setDetail(row.id)}>Chi tiết</button>{row.decision_method === 'EXPECTED_COST' && <button onClick={() => setEditing(row)}>Tạo phiên bản</button>}
            {!row.is_active && <button onClick={() => setActivation(row)}>Kích hoạt</button>}
          </div></td></tr>)}</tbody></table></div>
      </State><Pager offset={offset} count={query.data?.length ?? 0} setOffset={setOffset}/>
    </Section>
    {detail !== null && <Section title={'Chính sách #' + detail} actions={<button onClick={() => setDetail(null)}>Đóng</button>}>
      <State loading={info.loading} error={info.error}>{info.data && <Values values={{
        'Tên': info.data.name, 'Phiên bản': info.data.version, 'Phương pháp': label(info.data.decision_method),
        'Chi phí kiểm tra': fmt(info.data.review_cost), 'Chi phí chặn nhầm': blockCost(info.data),
        'Tỷ lệ phát hiện': percent(info.data.detect_rate), 'Giới hạn kiểm tra theo lô': fmt(info.data.max_review_limit),
      }}/>}</State></Section>}
  </>
}
