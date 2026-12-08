export type Prediction = {
  id: number; transaction_id: number; model_version_id: number; policy_id: number; assigned_to: number | null;
  raw_score: number | null; predicted_prob: number | null; calibrated_prob: number | null;
  expected_costs_json: Record<string, number> | null; review_benefit: number | null; system_decision: string | null;
  review_status: string; predicted_at: string; ground_truth_class?: number; source_row?: number; amount?: number
}
