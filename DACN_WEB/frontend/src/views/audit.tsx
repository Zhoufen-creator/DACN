import { useState } from 'react'

import { date } from '../components/format'
import { PageHeader, Pager, Section, State, Values } from '../components/ui'
import { useQuery } from '../hooks/useQuery'
import { search } from '../services/api'

const actions: Record<string,string> = { USER_CREATE: 'Tạo tài khoản', USER_EDIT: 'Cập nhật tài khoản', USER_PASSWORD_RESET: 'Đặt lại mật khẩu',
  MODEL_REGISTER: 'Đăng ký mô hình', MODEL_ACTIVATE: 'Kích hoạt mô hình', POLICY_CREATE: 'Tạo phiên bản chính sách',
  POLICY_ACTIVATE: 'Kích hoạt chính sách', RUN_CREATE: 'Tạo đợt kiểm thử', RUN_CANCEL: 'Dừng đợt kiểm thử' }
type Audit = {id:number; actor:string; action:string; entity:string; entity_id:number; detail:Record<string, unknown>; created_at:string}
export function AuditPage() {
  const [offset, setOffset] = useState(0)
  const [action, setAction] = useState('')
  const query = useQuery<Audit[]>('/manage/audit' + search({limit:25, offset, action}))
  return <><PageHeader title="Nhật ký quản trị"/>
    <Section title="Lịch sử thay đổi" actions={<select aria-label="Loại thao tác" value={action} onChange={e => {setAction(e.target.value); setOffset(0)}}>
      <option value="">Tất cả thao tác</option>{Object.entries(actions).map(([id,name]) => <option key={id} value={id}>{name}</option>)}
    </select>}>
      <State loading={query.loading} error={query.error} empty={!query.data?.length}>
        <div className="table-wrap"><table><thead><tr><th>Thời điểm</th><th>Người thực hiện</th><th>Thao tác</th><th>Đối tượng</th><th>Chi tiết</th></tr></thead>
        <tbody>{query.data?.map(row => <tr key={row.id}><td>{date(row.created_at)}</td><td>{row.actor}</td><td>{actions[row.action] ?? row.action}</td><td>{row.entity} #{row.entity_id}</td>
          <td><details><summary>Xem chi tiết</summary><Values values={row.detail}/></details></td></tr>)}</tbody></table></div>
      </State><Pager offset={offset} count={query.data?.length ?? 0} setOffset={setOffset}/>
    </Section></>
}
