import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import * as auth from '../services/auth'
import type { User } from '../types/users'

type Auth = { user: User | null; ready: boolean; login: (username: string, password: string) => Promise<void>; logout: () => void; error: string; restore: () => Promise<void> }
const Context = createContext<Auth | null>(null)
export function useAuth() { return useContext(Context)! }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(!auth.token())
  const [error, setError] = useState('')
  const logout = useCallback(() => {
    auth.clearSession(); setUser(null); setError(''); setReady(true)
  }, [])
  const restore = useCallback(async () => {
    const access = auth.token()
    if (!access) return
    setError(''); setReady(false)
    try {
      const profile = await auth.restoreSession()
      if (auth.token() === access) setUser(profile)
    } catch (failure) {
      if (auth.token() === access) {
        setError(failure instanceof Error ? failure.message : 'Không thể kiểm tra phiên đăng nhập.')
      }
    } finally {
      setReady(true)
    }
  }, [])
  useEffect(() => {
    window.addEventListener('dacn.logout', logout)
    void restore()
    return () => window.removeEventListener('dacn.logout', logout)
  }, [logout, restore])
  async function login(username: string, password: string) {
    await auth.login(username, password)
    try { setUser(await auth.restoreSession()) } catch (error) { logout(); throw error }
  }
  return <Context.Provider value={{user, ready, login, logout, error, restore}}>{children}</Context.Provider>
}
