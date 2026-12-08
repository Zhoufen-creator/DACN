export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message) }
}

export function token() { return sessionStorage.getItem('dacn.token') }

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const access = token()
  if (access) headers.set('Authorization', 'Bearer ' + access)
  const takesLonger = path.startsWith('/transactions/csv?') || (path === '/demo/groups' && options.method === 'POST')
  const timeout = AbortSignal.timeout(takesLonger ? 120_000 : 30_000)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let response: Response
  try {
    response = await fetch('/api' + path, { ...options, headers, signal })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, timeout.aborted ? 'Máy chủ phản hồi quá chậm. Vui lòng thử lại.' : 'Không kết nối được máy chủ. Vui lòng thử lại.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    if (response.status === 401 && path !== '/auth/login') window.dispatchEvent(new Event('dacn.logout'))
    throw new ApiError(response.status, typeof body?.error?.message === 'string' ? body.error.message : 'Yêu cầu không thành công.', body?.error?.code)
  }
  if (response.status === 204) return undefined as T
  try {
    return (response.headers.get('content-type')?.includes('text/csv') ? await response.blob() : await response.json()) as T
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, timeout.aborted ? 'Máy chủ phản hồi quá chậm. Vui lòng thử lại.' : 'Không đọc được phản hồi của máy chủ.')
  }
}

export function json<T>(path: string, body: unknown, method = 'POST') {
  return api<T>(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
}

export function search(data: Record<string, unknown>) {
  const q = new URLSearchParams()
  for (const [key, value] of Object.entries(data))
    if (value !== '' && value !== undefined && value !== null) q.set(key, String(value))
  return '?' + q.toString()
}
