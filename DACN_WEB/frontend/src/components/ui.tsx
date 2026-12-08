import type { ReactNode } from 'react'
import { AlertCircle, ChevronLeft, ChevronRight, Inbox, LoaderCircle } from 'lucide-react'
import { label } from './format'

const tones: Record<string, string> = {
  APPROVE: 'green', RESOLVED: 'green', ACTIVE: 'green', AVAILABLE: 'green', COMPLETED: 'green',
  REVIEW: 'amber', IN_PROGRESS: 'amber', PENDING_REVIEW: 'amber', RUNNING: 'amber',
  RECOMMEND_BLOCK: 'red', ESCALATED: 'red', FAILED: 'red',
}
export function Badge({ value }: { value?: string | null }) {
  return <span className={'badge ' + (value ? tones[value] ?? 'neutral' : 'neutral')}><span className="dot" />{value ? label(value) : 'Chưa đánh giá'}</span>
}

export function State({ loading, error, empty, children, message = 'Chưa có dữ liệu.' }: {
  loading?: boolean; error?: string; empty?: boolean; children?: ReactNode; message?: string;
}) {
  if (error) return <div className="state state-error" role="alert"><AlertCircle size={20}/>{error}</div>
  if (loading) return <div className="state" role="status"><LoaderCircle className="spin" size={20}/>Đang tải dữ liệu…</div>
  if (empty) return <div className="state"><Inbox size={22}/>{message}</div>
  return <>{children}</>
}

export function Section({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  return <section className="card"><div className="card-title"><h2>{title}</h2>{actions}</div>{children}</section>
}
export function PageHeader({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="page-heading"><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{action}</div>
}

export function Pager({ offset, count, setOffset, size = 25 }: { offset: number; count: number; setOffset: (value: number) => void; size?: number }) {
  return <div className="pager"><span>{count ? offset + 1 : 0}–{offset + count}</span>
    <button type="button" className="icon-button" title="Trang trước" aria-label="Trang trước" disabled={!offset} onClick={() => setOffset(Math.max(0, offset - size))}><ChevronLeft size={17}/></button>
    <button type="button" className="icon-button" title="Trang sau" aria-label="Trang sau" disabled={count < size} onClick={() => setOffset(offset + size)}><ChevronRight size={17}/></button>
  </div>
}
export function Notice({ error, message }: { error?: string; message?: string }) {
  return error ? <p className="notice error" role="alert">{error}</p> : message ? <p className="notice success" role="status">{message}</p> : null
}
export function Values({ values }: { values: Record<string, unknown> }) {
  return <dl className="values">{Object.entries(values).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd></div>)}</dl>
}
