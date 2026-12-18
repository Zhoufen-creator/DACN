const labels: Record<string, string> = {
  APPROVE: 'Duyệt', REVIEW: 'Cần kiểm tra', RECOMMEND_BLOCK: 'Chặn',
  NOT_REQUIRED: 'Không cần kiểm tra', PENDING_REVIEW: 'Chờ tiếp nhận', IN_PROGRESS: 'Đang xử lý',
  RESOLVED: 'Đã xử lý', ESCALATED: 'Chuyển cấp', CONFIRM_FRAUD: 'Xác nhận gian lận',
  APPROVE_LEGIT: 'Duyệt hợp lệ', ESCALATE: 'Chuyển cấp', CLAIM: 'Tiếp nhận',
  PENDING: 'Đang chờ', RUNNING: 'Đang chạy', COMPLETED: 'Hoàn tất', CANCELLED: 'Đã dừng',
  FAILED: 'Thất bại', AVAILABLE: 'Sẵn sàng', UNAVAILABLE: 'Chưa sẵn sàng',
  PAUSED: 'Đã tạm dừng', FOUND: 'Đã có', MISSING: 'Thiếu tệp',
  ACTIVE: 'Đang hoạt động', INACTIVE: 'Đã khóa', EXPECTED_COST: 'Chi phí kỳ vọng', ARTIFACT_THRESHOLD: 'Ngưỡng mô hình',
}
export const label = (v: string) => labels[v] ?? v
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 4 })
const whole = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 })
const money = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2, minimumFractionDigits: 0 })
const pct = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 })
export const fmt = (v?: number | null) => v == null ? '—' : number.format(v)
export const count = (v?: number | null) => v == null ? '—' : whole.format(v)
export const usd = (v?: number | null) => v == null ? '—' : (v < 0 ? '−$' : '$') + money.format(Math.abs(v))
export const percent = (v?: number | null) => v == null ? '—' : pct.format(v * 100) + '%'
export const date = (v?: string | null) => v ? new Date(v).toLocaleString('vi-VN') : '—'
/** TransactionDT là số giây tính từ một mốc ẩn của bộ dữ liệu: hiển thị thành ngày thứ mấy và giờ trong ngày. */
export const txTime = (seconds?: number | null) => {
  if (seconds == null) return '—'
  const day = Math.floor(seconds / 86400), rest = seconds % 86400
  const hh = String(Math.floor(rest / 3600)).padStart(2, '0'), mm = String(Math.floor(rest % 3600 / 60)).padStart(2, '0')
  return `Ngày ${day} · ${hh}:${mm}`
}
