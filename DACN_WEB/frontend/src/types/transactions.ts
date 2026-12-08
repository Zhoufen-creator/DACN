export type Transaction = {
  id: number; amount: number; source_type: string; source_reference: string | null; dataset_name?: string;
  source_transaction_time: number | null; created_at: string; features_json: Record<string, number>;
  latest_decision: string | null; latest_review_status: string | null
}
export type Dataset = { dataset_key: string; dataset_name: string; row_count: number; evaluation_only: boolean }

export type ImportResult = { dataset_key: string; total: number; inserted: number; valid: number; rejected: number; duplicates: number; errors: { row: number; message: string }[] }
