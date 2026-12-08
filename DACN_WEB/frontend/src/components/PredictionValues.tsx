import type { Prediction } from '../types/predictions'
import { fmt, percent } from './format'
import { Badge, Values } from './ui'

export function PredictionValues({ prediction }: { prediction: Prediction }) {
  return <>
    <div className="inline-badges"><Badge value={prediction.system_decision}/><Badge value={prediction.review_status}/></div>
    <Values values={{
      'Phiên bản mô hình': '#' + prediction.model_version_id, 'Chính sách': '#' + prediction.policy_id,
      'Điểm bất thường': fmt(prediction.raw_score), 'Xác suất dự đoán': percent(prediction.predicted_prob),
      'Xác suất đã hiệu chỉnh': percent(prediction.calibrated_prob), 'Lợi ích kiểm tra': fmt(prediction.review_benefit),
      'Chi phí duyệt': fmt(prediction.expected_costs_json?.APPROVE), 'Chi phí kiểm tra': fmt(prediction.expected_costs_json?.REVIEW),
      'Chi phí chặn': fmt(prediction.expected_costs_json?.RECOMMEND_BLOCK),
    }}/>
  </>
}
