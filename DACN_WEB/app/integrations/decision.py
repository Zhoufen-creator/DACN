from dataclasses import dataclass

from app.core.errors import AppError
from app.integrations.ml import ModelOutput
from app.models.predictions import Decision
from app.models.policies import PolicyConfig, PolicyMethod


SCENARIOS = {"A": (5, 30), "B": (10, 50), "C": (25, 50)}
ANALYST_RECALL = 1.0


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

    # src/cost_aware_decision.ipynb, decide(..., capacity=None).
    approve = p * amount
    block = (1 - p) * policy.false_block_cost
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
