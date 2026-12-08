import { useState, type FormEvent } from 'react'
import { Upload } from 'lucide-react'

import { useAction } from '../hooks/useAction'
import { useQuery } from '../hooks/useQuery'
import { importCsv } from '../services/transactions'
import type { Model } from '../types/registry'
import type { ImportResult } from '../types/transactions'
import { Notice, Values } from './ui'

export function CsvForm({ refresh }: { refresh: () => void }) {
  const models = useQuery<Model[]>('/models')
  const [result, setResult] = useState<ImportResult>()
  const action = useAction(refresh)
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const file = values.get('file')
    if (!(file instanceof File)) return
    const validate = (event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'validate'
    setResult(undefined)
    void action.run(async () => setResult(await importCsv(file, {
      name: values.get('name'), model_version_id: values.get('model'),
      evaluation_only: values.get('evaluation') === 'on', validate_only: validate,
    })), validate ? 'Đã kiểm tra CSV.' : 'Đã xử lý yêu cầu nhập.')
  }
  return <form onSubmit={submit} className="form-body">
    <p className="muted">CSV UTF-8, tối đa 16 MiB. Cột bắt buộc: Amount. Các cột tùy chọn: Time, Class, TransactionId.</p>
    <div className="form-grid"><label>Tên nguồn<input name="name" required maxLength={120}/></label>
      <label>Tệp CSV<input name="file" type="file" accept=".csv,text/csv" required/></label>
      <label>Kiểm tra theo mô hình<select name="model"><option value="">Không chọn mô hình</option>{models.data?.map(row => <option key={row.id} value={row.id}>{row.name} · {row.version}</option>)}</select></label>
      <label className="check"><input name="evaluation" type="checkbox" defaultChecked/> Chỉ dùng cho kiểm thử</label></div>
    <div className="actions"><button disabled={action.busy} type="submit" value="validate">Kiểm tra tệp</button><button className="primary" disabled={action.busy} type="submit"><Upload size={16}/> Nhập CSV</button></div>
    <Notice {...action}/>
    {result && <><Values values={{ 'Tổng số dòng': result.total, 'Hợp lệ': result.valid, 'Đã lưu': result.inserted, 'Trùng nguồn': result.duplicates, 'Bị từ chối': result.rejected }}/>{result.errors.length > 0 && <ul className="error-list">{result.errors.map(e => <li key={e.row}>Dòng {e.row}: {e.message}</li>)}</ul>}</>}
  </form>
}
