import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './hooks/useAuth'
import { Login } from './views/login'
import { AdminOnly, Layout } from './layouts/Layout'
import { ComparisonPage } from './views/comparison'
import { QuickConfigPage } from './views/quick-config'
import { HistoryPage } from './views/history'
import { ReviewsPage } from './views/reviews'
import { RunsPage } from './views/runs'
import { useAuth } from './hooks/useAuth'
import './styles.css'

function Home() {
  const { user } = useAuth()
  return <Navigate to={user?.role === 'ADMIN' ? '/runs' : '/reviews'} replace/>
}

createRoot(document.getElementById('root')!).render(
  <BrowserRouter><AuthProvider><Routes>
    <Route path="/login" element={<Login/>}/>
    <Route element={<Layout/>}>
      <Route index element={<Home/>}/>
      <Route path="reviews" element={<AnalystScreen><ReviewsPage/></AnalystScreen>}/>
      <Route path="history" element={<AnalystScreen><HistoryPage/></AnalystScreen>}/>
      <Route element={<AdminOnly/>}>
        <Route path="models" element={<ComparisonPage/>}/>
        <Route path="policies" element={<QuickConfigPage/>}/>
        <Route path="runs" element={<RunsPage/>}/>
      </Route>
      <Route path="*" element={<Navigate to="/" replace/>}/>
    </Route>
  </Routes></AuthProvider></BrowserRouter>
)

function AnalystScreen({ children }: {children: React.ReactNode}) {
  const { user } = useAuth()
  return user?.role === 'ANALYST' ? children : <Home/>
}
