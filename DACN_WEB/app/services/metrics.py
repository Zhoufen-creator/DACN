from collections import Counter
from itertools import groupby
from math import isfinite

from app.models.predictions import Decision
from app.integrations.decision import false_block_cost
from app.models.policies import PolicyMethod


def average_precision(scores):
    total_positives = sum(label for _, label in scores)
    if not 0 < total_positives < len(scores):
        return None
    seen = positives = 0
    area = 0.0
    for _, group in groupby(sorted(scores, reverse=True), key=lambda item: item[0]):
        labels = [label for _, label in group]
        gain = sum(labels)
        seen += len(labels)
        positives += gain
        area += positives / seen * gain / total_positives
    return area


def aggregate_results(db_rows, threshold, policy):
    """Tổng hợp một đợt chấm điểm. Điểm xếp hạng (PR-AUC) là xác suất gian lận cuối cùng của mô hình.
    outcomes: số giao dịch theo (quyết định, nhãn thực tế) khi có nhãn."""
    counts = Counter()
    outcomes = Counter()
    scores = []
    ranked = []
    brier = []
    total = labelled = false_blocks = 0
    expected = actual = fraud_amount = 0.0
    expected_rows = actual_rows = 0

    for row, tx in db_rows:
        total += 1
        label = tx.ground_truth_class
        action = row.system_decision
        if action is not None:
            counts[action] += 1
        if action and row.expected_costs_json and action in row.expected_costs_json:
            expected += row.expected_costs_json[action]
            expected_rows += 1
        if label is None:
            continue
        labelled += 1
        fraud_amount += label * tx.amount
        if action is not None:
            outcomes[f"{action}_{'FRAUD' if label else 'LEGIT'}"] += 1
        score = row.raw_score if row.raw_score is not None else row.predicted_prob
        if score is not None:
            scores.append((score, label))
        ranking = row.calibrated_prob if row.calibrated_prob is not None else score
        if ranking is not None:
            ranked.append((ranking, label))
        if row.calibrated_prob is not None:
            brier.append((row.calibrated_prob - label) ** 2)
        false_blocks += int(action == Decision.RECOMMEND_BLOCK and label == 0)
        if action and policy.decision_method == PolicyMethod.EXPECTED_COST:
            if action == Decision.APPROVE:
                actual += label * tx.amount
            elif action == Decision.RECOMMEND_BLOCK:
                actual += (1 - label) * false_block_cost(policy, tx.amount)
            else:
                actual += policy.review_cost + (1 - policy.detect_rate) * label * tx.amount
            actual_rows += 1

    tn = fp = fn = tp = 0
    if threshold is not None:
        for score, label in scores:
            positive = score >= threshold
            tn += int(not positive and label == 0)
            fp += int(positive and label == 0)
            fn += int(not positive and label == 1)
            tp += int(positive and label == 1)
    has_threshold = bool(scores) and threshold is not None
    return {
        "labelled": labelled, "classification_rows": len(scores), "brier_rows": len(brier),
        "classification": {
            "precision": (tp / (tp + fp) if tp + fp else 0.0) if has_threshold else None,
            "recall": (tp / (tp + fn) if tp + fn else 0.0) if has_threshold else None,
            "f1": (2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0) if has_threshold else None,
            "pr_auc_average_precision": average_precision(ranked),
            "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp} if has_threshold else None,
            "brier": sum(brier) / len(brier) if brier else None,
        },
        "policy": {
            "decision_counts": {action: counts[action] for action in Decision},
            "false_blocks_labelled": false_blocks if labelled else None,
            "expected_cost": expected if total and expected_rows == total and isfinite(expected) else None,
            "simulated_labelled_cost": actual if actual_rows and isfinite(actual) else None,
            "simulated_cost_rows": actual_rows,
            # chi phí nếu duyệt hết = tổng tiền gian lận; dùng để tính mức giảm chi phí
            "approve_all_cost": fraud_amount if labelled else None,
            "outcomes": {f"{action}_{kind}": outcomes[f"{action}_{kind}"] for action in Decision
                         for kind in ("FRAUD", "LEGIT")} if labelled else None,
            "fraud_rate": (sum(label for _, label in ranked) / len(ranked)) if ranked else None,
        },
    }
