import { useEffect, useState } from 'react'
import { NavLink, Navigate, Outlet, useLocation } from 'react-router-dom'
import { Activity, BarChart3, BookOpenCheck, ChevronLeft, ChevronRight, FlaskConical, ListChecks, LogOut, ShieldCheck, SlidersHorizontal, type LucideIcon } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { useQuery } from '../hooks/useQuery'
import { State } from '../components/ui'

const operations: [string, string, LucideIcon][] = [
  ['/reviews', 'Hàng đợi kiểm tra', ListChecks], ['/history', 'Lịch sử xử lý', BookOpenCheck],
]
const admin: [string, string, LucideIcon][] = [
  ['/runs', 'Chạy thử', FlaskConical], ['/models', 'Kết quả đánh giá', BarChart3],
  ['/policies', 'Cấu hình', SlidersHorizontal],
]

export function AdminOnly() {
  const { user } = useAuth()
  return user?.role === 'ADMIN' ? <Outlet/> : <Navigate to="/" replace/>
}

export function Layout() {
  const { user, ready, logout, error, restore } = useAuth()
  const [collapsed, setCollapsed] = useState(false)
  const health = useQuery<{status: string}>(user ? '/health' : null)
  const { pathname } = useLocation()
  useEffect(() => {
    if (!user) return
    const timer = window.setInterval(health.refresh, 15_000)
    window.addEventListener('focus', health.refresh)
    return () => {
      window.clearInterval(timer)
      window.removeEventListener('focus', health.refresh)
    }
  }, [user, health.refresh])
  if (!ready) return <State loading/>
  if (!user && error) return <main className="content">
    <State error={error}/>
    <div className="actions"><button onClick={restore}>Thử lại</button><button onClick={logout}>Về trang đăng nhập</button></div>
  </main>
  if (!user) return <Navigate to="/login" replace/>
  const entries = user.role === 'ADMIN' ? admin : operations
  const current = entries.find(([path]) => pathname === path)
  const nav = (entries: [string, string, LucideIcon][]) => entries.map(([href, text, Icon]) =>
    <NavLink key={href} end={href === '/'} to={href} title={text} aria-label={text}><Icon size={19}/><span>{text}</span></NavLink>)
  return <div className={'shell ' + (collapsed ? 'collapsed' : '')}>
    <aside className="sidebar"><div className="brand"><span className="brand-icon"><ShieldCheck size={22}/></span><strong>Chống gian lận thẻ</strong></div>
      <nav aria-label="Điều hướng">{nav(entries)}</nav>
      <button className="collapse-toggle" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? 'Mở rộng thanh điều hướng' : 'Thu gọn thanh điều hướng'} title={collapsed ? 'Mở rộng' : 'Thu gọn'}>
        {collapsed ? <ChevronRight size={18}/> : <><ChevronLeft size={18}/><span>Thu gọn</span></>}</button>
    </aside>
    <div className="shell-main"><header className="topbar"><span className="breadcrumb">{current?.[1] ?? 'Chống gian lận thẻ'}</span>
      <div className="top-actions"><span className={'system-status ' + (health.data?.status === 'ok' ? 'live' : '')}><Activity size={16}/>{health.loading ? 'Đang kết nối' : health.error ? 'Mất kết nối' : 'Hệ thống hoạt động'}</span>
      <div className="profile"><span className="avatar">{user.full_name.trim().slice(0, 1).toUpperCase()}</span><span className="profile-name"><strong>{user.full_name}</strong><small>{user.role === 'ADMIN' ? 'Quản trị' : 'Nhân viên kiểm tra'}</small></span></div>
      <button className="icon-button" onClick={logout} aria-label="Đăng xuất" title="Đăng xuất"><LogOut size={18}/></button></div>
    </header><main className="content"><Outlet/></main></div>
  </div>
}
