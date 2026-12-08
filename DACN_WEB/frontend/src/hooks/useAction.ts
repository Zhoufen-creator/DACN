import { useState } from 'react'

export function useAction(refresh?: () => void) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  async function run(work: () => Promise<unknown>, success = 'Đã lưu thay đổi.') {
    setBusy(true); setError(''); setMessage('')
    try { await work(); setMessage(success); refresh?.(); return true }
    catch (e) { setError(e instanceof Error ? e.message : 'Không thực hiện được yêu cầu.'); return false }
    finally { setBusy(false) }
  }
  return { busy, message, error, run }
}
