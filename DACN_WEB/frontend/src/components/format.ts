const labels: Record<string, string> = {
  APPROVE: 'Đề xuất duyệt', REVIEW: 'Cần kiểm tra', RECOMMEND_BLOCK: 'Đề xuất chặn',
  NOT_REQUIRED: 'Không cần kiểm tra', PENDING_REVIEW: 'Chờ tiếp nhận', IN_PROGRESS: 'Đang xử lý',
  RESOLVED: 'Đã xử lý', ESCALATED: 'Chuyển cấp', CONFIRM_FRAUD: 'Xác nhận nghi ngờ gian lận',
  APPROVE_LEGIT: 'Duyệt hợp lệ', ESCALATE: 'Chuyển cấp', CLAIM: 'Tiếp nhận',
  PENDING: 'Đang chờ', RUNNING: 'Đang chạy', COMPLETED: 'Hoàn tất', CANCELLED: 'Đã dừng',
  FAILED: 'Thất bại', AVAILABLE: 'Khả dụng', UNAVAILABLE: 'Chưa khả dụng',
  PAUSED: 'Đã tạm dừng', FOUND: 'Đã tìm thấy', MISSING: 'Thiếu tệp',
  ACTIVE: 'Đang hoạt động', INACTIVE: 'Đã khóa', EXPECTED_COST: 'Chi phí kỳ vọng', ARTIFACT_THRESHOLD: 'Ngưỡng mô hình',
}
export const label = (v: string) => labels[v] ?? v
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 4 })
export const fmt = (v?: number | null) => v == null ? '—' : number.format(v)
export const percent = (v?: number | null) => v == null ? '—' : number.format(v * 100) + '%'
export const date = (v?: string | null) => v ? new Date(v).toLocaleString('vi-VN') : '—'
