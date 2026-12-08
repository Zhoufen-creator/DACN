import { useCallback, useEffect, useState } from 'react'
import { api } from '../services/api'

export function useQuery<T>(path: string | null) {
  const [result, setResult] = useState<{data?: T; error?: string; loading: boolean}>({ loading: !!path })
  const [revision, setRevision] = useState(0)
  const refresh = useCallback(() => setRevision(n => n + 1), [])
  useEffect(() => {
    if (!path) { setResult({ loading: false }); return }
    const controller = new AbortController()
    setResult(old => ({ data: old.data, loading: true }))
    api<T>(path, { signal: controller.signal }).then(
      data => { if (!controller.signal.aborted) setResult({ data, loading: false }) },
      error => { if (!controller.signal.aborted) setResult({ error: error.message || 'Không kết nối được máy chủ.', loading: false }) },
    )
    return () => controller.abort()
  }, [path, revision])
  return { ...result, refresh }
}
