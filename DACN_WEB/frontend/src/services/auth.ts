import { api, json, token } from './api'
import type { User } from '../types/users'

export function restoreSession() {
  return api<User>('/auth/me')
}

export async function login(username: string, password: string) {
  const response = await json<{access_token:string}>('/auth/login', { username, password })
  sessionStorage.setItem('dacn.token', response.access_token)
}

export function clearSession() {
  sessionStorage.removeItem('dacn.token')
}

export { token }
