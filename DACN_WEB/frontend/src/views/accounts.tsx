import { useState, type FormEvent } from 'react'
import { Plus } from 'lucide-react'
import { json, search } from '../services/api'
import { useQuery } from '../hooks/useQuery'
import type { User } from '../types/users'
import { Badge, Notice, PageHeader, Pager, Section, State } from '../components/ui'
import { useAction } from '../hooks/useAction'

export function AccountsPage() {
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [offset, setOffset] = useState(0)
  const [panel, setPanel] = useState<'new' | User | null>(null)
  const query = useQuery<User[]>('/users' + search({ ...filters, limit: 25, offset }))
  const action = useAction(query.refresh)
  function write(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = Object.fromEntries(new FormData(form))
    const target = panel
    if (target && target !== 'new' && target.role !== data.role && !confirm('Đổi vai trò sẽ yêu cầu tài khoản đăng nhập lại. Tiếp tục?')) return
    void action.run(async () => {
      if (target === 'new') await json('/users', data)
      else if (target) await json('/users/' + target.id, data, 'PATCH')
      setPanel(null)
    })
  }
  function toggle(user: User) {
    if (confirm(user.is_active ? 'Khóa tài khoản ' + user.username + '?' : 'Mở khóa ' + user.username + '?'))
      void action.run(() => json('/users/' + user.id, {is_active: !user.is_active}, 'PATCH'))
  }
  function password(event: FormEvent<HTMLFormElement>, user: User) {
    event.preventDefault()
    const form = event.currentTarget
    const data = Object.fromEntries(new FormData(form))
    if (confirm('Đặt lại mật khẩu và thu hồi phiên đăng nhập của ' + user.username + '?'))
      void action.run(async () => { await json('/users/' + user.id + '/password', data); form.reset() }, 'Đã đặt lại mật khẩu.')
  }
  return <>
    <PageHeader title="Quản lý tài khoản" description="Cấp quyền và quản lý trạng thái tài khoản nội bộ."
      action={<button className="primary" onClick={() => setPanel('new')}><Plus size={17}/> Thêm tài khoản</button>}/>
    <Notice {...action}/>
    {panel && <Section title={panel === 'new' ? 'Tạo tài khoản' : 'Chỉnh sửa ' + panel.username} actions={<button onClick={() => setPanel(null)}>Đóng</button>}>
      <form key={panel === 'new' ? 'new' : panel.id} onSubmit={write} className="form-body">
        <div className="form-grid">
          {panel === 'new' && <label>Tên đăng nhập<input name="username" required minLength={3} maxLength={64} pattern="[a-zA-Z0-9_.\-]+"/></label>}
          <label>Họ tên<input name="full_name" defaultValue={panel === 'new' ? '' : panel.full_name} required maxLength={160}/></label>
          <label>Vai trò<select name="role" defaultValue={panel === 'new' ? 'ANALYST' : panel.role}><option>ANALYST</option><option>ADMIN</option></select></label>
          {panel === 'new' && <label>Mật khẩu<input type="password" name="password" minLength={12} maxLength={256} autoComplete="new-password" required/></label>}
        </div><button className="primary" disabled={action.busy}>Lưu tài khoản</button>
      </form>
      {panel !== 'new' && <form key={'password-' + panel.id} className="filter-bar" onSubmit={e => password(e, panel)}>
        <label>Mật khẩu mới<input name="password" type="password" autoComplete="new-password" minLength={12} maxLength={256} required/></label><button disabled={action.busy}>Đặt lại mật khẩu</button>
      </form>}
    </Section>}
    <Section title="Danh sách tài khoản">
      <form className="filter-bar" onSubmit={e => {e.preventDefault(); setFilters(Object.fromEntries(new FormData(e.currentTarget)) as Record<string,string>); setOffset(0)}}>
        <label>Tìm tài khoản<input name="q" placeholder="Tên đăng nhập hoặc họ tên"/></label>
        <label>Vai trò<select name="role"><option value="">Tất cả</option><option>ADMIN</option><option>ANALYST</option></select></label>
        <label>Trạng thái<select name="active"><option value="">Tất cả</option><option value="true">Đang hoạt động</option><option value="false">Đã khóa</option></select></label>
        <button>Lọc tài khoản</button>
      </form>
      <State loading={query.loading} error={query.error} empty={!query.data?.length}>
        <div className="table-wrap"><table><thead><tr><th>Tài khoản</th><th>Họ tên</th><th>Vai trò</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
        <tbody>{query.data?.map(user => <tr key={user.id}><td><strong>{user.username}</strong></td><td>{user.full_name}</td><td>{user.role}</td>
        <td><Badge value={user.is_active ? 'ACTIVE' : 'INACTIVE'}/></td><td><div className="actions">
          <button onClick={() => setPanel(user)}>Chỉnh sửa</button><button disabled={action.busy} onClick={() => toggle(user)}>{user.is_active ? 'Khóa' : 'Mở khóa'}</button>
        </div></td></tr>)}</tbody></table></div>
      </State><Pager offset={offset} count={query.data?.length ?? 0} setOffset={setOffset}/>
    </Section>
  </>
}
