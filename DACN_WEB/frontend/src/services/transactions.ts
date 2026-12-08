import { api, search } from './api'
import type { ImportResult } from '../types/transactions'

export function importCsv(file: File, options: Record<string, unknown>) {
  return api<ImportResult>('/transactions/csv' + search(options), {
    method: 'POST', body: file, headers: { 'Content-Type': 'text/csv' },
  })
}
