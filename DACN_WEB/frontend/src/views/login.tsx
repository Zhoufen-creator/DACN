import { useState, type FormEvent } from 'react'
import { Activity, ArrowRight, KeyRound, ShieldCheck } from 'lucide-react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { Notice } from '../components/ui'

export function Login() {
  const { user, login } = useAuth()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  if (user) return <Navigate to="/" replace/>
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true); setError('')
    try { await login(String(data.get('username')), String(data.get('password'))) }
    catch (e) { setError(e instanceof Error ? e.message : 'Không thể đăng nhập.') }
    finally { setBusy(false) }
  }
  return <main className="login-page">
    <div className="login-panel">
      <div className="brand login-brand"><span className="brand-icon"><ShieldCheck size={22}/></span><strong>Chống gian lận thẻ</strong></div>
      <div className="login-art"><Activity size={156} strokeWidth={0.85}/></div>
      <div><h2>Giám sát rủi ro<br/>giao dịch thẻ</h2><p>Tra cứu giao dịch, theo dõi kết quả đánh giá và xử lý các lượt cần kiểm tra.</p></div>
    </div>
    <div className="login-form"><div className="login-box"><span className="login-key"><KeyRound size={22}/></span><h1>Đăng nhập</h1>
      <p>Dùng tài khoản được cấp để truy cập hệ thống.</p>
      <form onSubmit={submit}>
        <label>Tên đăng nhập<input name="username" autoComplete="username" required autoFocus/></label>
        <label>Mật khẩu<input name="password" type="password" autoComplete="current-password" required/></label>
        <Notice error={error}/>
        <button className="primary" disabled={busy} type="submit">{busy ? 'Đang đăng nhập…' : 'Đăng nhập'}<ArrowRight size={17}/></button>
      </form>
    </div></div>
  </main>
}
