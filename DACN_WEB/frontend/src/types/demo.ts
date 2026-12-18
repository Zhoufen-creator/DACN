export type Scenario = 'Thấp' | 'Vừa' | 'Cao'
export const SCENARIO_LIST: Scenario[] = ['Thấp', 'Vừa', 'Cao']

export interface ResearchModel {
  id: number
  name: string
  label: string
  version: string
  calibrated: boolean
  feature_count: number
  threshold: number | null
}

export interface QuickConfig {
  primary_model_id: number | null
  preferred_model_id: number | null
  scenario: Scenario
  review_limit: number | null
  models: ResearchModel[]
}

export interface StudyPolicy {
  scenario: Scenario
  review_cost: number
  review_minutes: number
  margin: number
  churn: number
  s_bar: number
  default: boolean
  cost_reduction: number
  approve: number
  review: number
  block: number
  caught: number
  missed: number
  false_review: number
  false_block: number
}

export interface ResearchStatus {
  dataset_present: boolean
  history_present: boolean
  dataset_file: string
  history_file: string
  split_counts: [number, number][]
  artifacts: {name: string; path: string; present: boolean}[]
  study: {name: string; source: string; metrics: Record<string, number>; policies?: StudyPolicy[]}[]
}

export interface GroupSummary {
  group_id: string
  name: string
  test_type: 'REPLAY' | 'BATCH'
}

export type Outcomes = Record<'APPROVE_FRAUD' | 'APPROVE_LEGIT' | 'REVIEW_FRAUD' | 'REVIEW_LEGIT' |
  'RECOMMEND_BLOCK_FRAUD' | 'RECOMMEND_BLOCK_LEGIT', number>

export interface RunMetrics {
  success: number
  failed: number
  remaining: number
  inference_ms?: number
  failure?: {message: string}
  labelled?: number
  classification?: {
    precision: number | null; recall: number | null; f1: number | null; pr_auc_average_precision: number | null
    confusion_matrix: {tp: number; fp: number; fn: number; tn: number} | null
  }
  policy?: {
    decision_counts?: Record<string, number>; expected_cost?: number | null
    false_blocks_labelled?: number | null; simulated_labelled_cost?: number | null; simulated_cost_rows?: number
    approve_all_cost?: number | null; outcomes?: Outcomes | null; fraud_rate?: number | null
  }
}

export interface DemoRun {
  id: number
  name: string
  test_type: 'REPLAY' | 'BATCH'
  model: ResearchModel
  configuration_json: {limit: number; rate: number; paused?: boolean; scenario: Scenario;
    review_limit: number | null; independent_test_confirmed: boolean}
  metrics_json: RunMetrics
  status: string
  started_at: string | null
  completed_at: string | null
}

export interface DemoGroup {group_id: string; runs: DemoRun[]}

export interface DemoResult {
  id: number
  source_reference: string | null
  amount: number
  time: number | null
  ground_truth_class?: number | null
  predictions: {test_run_id: number; raw_score: number | null; predicted_prob: number | null;
    calibrated_prob: number | null; system_decision: string | null; expected_costs_json: Record<string, number> | null}[]
}

export interface AnalystResult {
  id: number
  transaction_id: number
  amount: number
  fraud_probability: number | null
  expected_cost: number | null
  review_benefit: number | null
  system_decision: string
  review_status: string
  assigned_to: number | null
  received_at: string
}
