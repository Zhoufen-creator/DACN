from dataclasses import dataclass

from app.core.errors import AppError
from app.integrations.ml import ModelOutput
from app.models.predictions import Decision
from app.models.policies import PolicyConfig, PolicyMethod


# Chi phí 3 mức theo số liệu thực tế, giống gói mô hình (module/IEEE/ieee_pipeline.py, cost_scenarios).
# Kiểm tra = lương 36,92 USD/giờ x số phút. Chặn nhầm = biên lợi nhuận x (số tiền + tỷ lệ khách bỏ đi x chi tiêu 30 ngày sau).
WAGE_PER_HOUR = 36.92
REVIEW_MINUTES = {"Thấp": 5.6, "Vừa": 10.0, "Cao": 15.0}
GROSS_MARGIN = 0.33
CHURN_Q = 0.27
S_BAR = 299.01   # chi tiêu hợp lệ trung bình 30 ngày sau của cùng thẻ, ước lượng trên train (results/IEEE/eval)
SCENARIOS = {name: {"review": round(minutes / 60 * WAGE_PER_HOUR, 2), "margin": GROSS_MARGIN, "churn": CHURN_Q,
                    "s_bar": S_BAR, "minutes": minutes} for name, minutes in REVIEW_MINUTES.items()}
DEFAULT_SCENARIO = "Vừa"
ANALYST_RECALL = 1.0


def false_block_cost(policy: PolicyConfig, amount: float) -> float:
    """Chi phí chặn nhầm một giao dịch: theo số tiền nếu chính sách có công thức, ngược lại là số cố định."""
    if policy.block_margin is not None:
        return policy.block_margin * (amount + policy.block_churn * policy.block_s_bar)
    return policy.false_block_cost


@dataclass(frozen=True)
class DecisionResult:
    action: Decision
    costs: dict[str, float] | None = None
    review_benefit: float | None = None


def decide(output: ModelOutput, amount: float, policy: PolicyConfig, *, batch: bool = False) -> DecisionResult:
    if policy.decision_method == PolicyMethod.ARTIFACT_THRESHOLD:
        score = output.raw_score if output.raw_score is not None else output.predicted_prob
        action = Decision.RECOMMEND_BLOCK if score >= output.threshold else Decision.APPROVE
        return DecisionResult(action)

    p = output.calibrated_prob
    if p is None:
        raise AppError(409, "calibrator_required", "Chính sách chi phí yêu cầu xác suất đã hiệu chỉnh.")
    if policy.max_review_limit is not None and not batch:
        raise AppError(409, "batch_policy_required", "Giới hạn lượt kiểm tra áp dụng cho xử lý theo lô.")

    # module/ULB/fraud_scorer.py, decide_3tier.
    approve = p * amount
    block = (1 - p) * false_block_cost(policy, amount)
    review = policy.review_cost + (1 - policy.detect_rate) * p * amount
    benefit = min(approve, block) - review
    costs = {Decision.APPROVE: approve, Decision.RECOMMEND_BLOCK: block, Decision.REVIEW: review}
    if benefit > 0:
        action = Decision.REVIEW
    else:
        action = Decision.APPROVE if approve <= block else Decision.RECOMMEND_BLOCK
    if any(value == float("inf") for value in costs.values()):
        raise AppError(422, "cost_out_of_range", "Chi phí kỳ vọng vượt phạm vi biểu diễn.")
    return DecisionResult(action, costs, benefit)
