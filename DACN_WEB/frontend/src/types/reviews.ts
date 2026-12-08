import type { Prediction } from './predictions'

export type Review = Prediction & { amount: number; received_at: string; model_name: string; model_version: string; assignee: string | null }
export type History = { id: number; prediction_id: number; transaction_id: number; actor: string; event: string; decision: string | null; note: string | null; from_status: string | null; to_status: string; reviewed_at: string; model_version_id: number; policy_id: number }
