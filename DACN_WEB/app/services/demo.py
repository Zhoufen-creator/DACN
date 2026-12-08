from datetime import datetime, timezone
from math import isfinite
from time import perf_counter
from uuid import uuid4

from app.core.config import settings
from app.core.errors import AppError
from app.integrations import research_data
from app.integrations.decision import ANALYST_RECALL, SCENARIOS, decide
from app.integrations.ml import FEATURES, MODEL_LABELS, NotebookAdapter, artifact_paths
from app.models.registry import ModelVersion
from app.models.runs import TestStatus
from app.repositories import demo, registry, transactions
from app.repositories.records import get_record, lock_scope
from app.schemas.predictions import PredictionOut
from app.schemas.runs import RunInput, RunOut
from app.services import registry as model_service, runs
from app.services.audit import record


def active_models(db):
    return [model for model in registry.active_models(db) if model_service.model_state(model) == "AVAILABLE"]


def model_dict(model):
    return {"id": model.id, "name": model.name, "label": MODEL_LABELS.get(model.name, model.name),
            "version": model.version, "calibrated": model.calibrator_path is not None,
            "feature_count": len(model.feature_schema_json), "threshold": model.metadata_json.get("threshold")}


def settings_view(db):
    config = demo.config(db)
    models = active_models(db)
    primary = model_service.primary_model(db)
    return {"primary_model_id": primary.id if primary else None, "preferred_model_id": config.primary_model_id,
            "scenario": config.scenario,
            "review_limit": config.review_limit, "models": [model_dict(model) for model in models]}


def update_settings(db, user, data):
    if data.primary_model_id is not None:
        model = get_record(db, ModelVersion, data.primary_model_id)
        if not model.is_active:
            raise AppError(409, "inactive_version", "Mô hình chưa kích hoạt.")
        model_service.assert_model_ready(model)
    config = demo.config(db, lock=True)
    for key, value in data.model_dump().items():
        setattr(config, key, value)
    record(db, user, "DEMO_CONFIG", "demo_config", config.id, **data.model_dump())
    db.commit()
    return settings_view(db)


def scenario_policy(db, scenario):
    policy = demo.policy(db, f"Kịch bản {scenario}")
    if policy is None or (policy.review_cost, policy.false_block_cost, policy.detect_rate) != (*SCENARIOS[scenario], ANALYST_RECALL):
        raise AppError(503, "policy_unavailable", "Chưa có cấu hình chi phí nghiên cứu.")
    return policy


def select_policy(db, model, cost_policy):
    if model.calibrator_path:
        return cost_policy
    policy = demo.policy(db, "Ngưỡng từ artifact")
    if policy is None:
        raise AppError(503, "policy_unavailable", "Chưa có cấu hình ngưỡng mô hình.")
    return policy


def research_status():
    import json

    config = settings()
    study = []
    for name, label in MODEL_LABELS.items():
        source = f"results/{name}_metrics.json"
        try:
            report = json.loads((config.dacn_root / source).read_text(encoding="utf-8"))
            metrics = report["time_split" if name == "isolation_forest_selected" else "metrics"]
            study.append({"name": label, "source": source, "metrics": {
                key: value for key, value in metrics.items() if isinstance(value, (int, float)) and isfinite(value)
            }})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return {"dataset_present": research_data.dataset_path().is_file(), "split_counts": research_data.SPLIT_COUNTS,
            "artifacts": [{"name": label, "path": artifact_paths(name)[0],
                           "present": (config.artifact_root / artifact_paths(name)[0]).is_file()}
                          for name, label in MODEL_LABELS.items()], "study": study}


def insert_test(db, key, test):
    lock_scope(db, 305)
    if transactions.dataset_bounds(db, key)[0] == len(test):
        return
    for start in range(0, len(test), 500):
        rows = []
        for number, (time, *values) in enumerate(test.iloc[start:start + 500].itertuples(index=False, name=None), start + 1):
            *features, amount, label = values
            rows.append({"dataset_key": key, "dataset_name": research_data.DATASET_NAME, "source_row": number,
                         "source_type": "RESEARCH_TEST", "source_reference": f"Test #{number}",
                         "amount": float(amount), "source_transaction_time": float(time),
                         "features_json": dict(zip(FEATURES[:-1], map(float, features), strict=True)),
                         "ground_truth_class": int(label), "evaluation_only": True})
        transactions.insert_rows(db, rows)


def start(db, user, data):
    model_choices = active_models(db)
    primary = model_service.primary_model(db)
    if data.model_ids:
        model_choices = [model for model in model_choices if model.id in data.model_ids]
        if len(model_choices) != len(set(data.model_ids)):
            raise AppError(409, "models_unavailable", "Một hoặc nhiều mô hình đã chọn chưa sẵn sàng.")
    if not model_choices:
        raise AppError(503, "version_unavailable", "Chưa có trọng số mô hình đã xác minh để chạy kiểm thử.")
    config = demo.config(db)
    scenario = config.scenario
    cost_policy = scenario_policy(db, scenario)
    group_id = str(uuid4())
    replay = data.test_type == "REPLAY"
    digest = None
    digest_confirmed = False
    if replay:
        key, digest, digest_confirmed, test = research_data.info()
        insert_test(db, key, test)
        label = "Phát lại tập Test"
    else:
        key = data.dataset_key
        if not key:
            raise AppError(422, "dataset_required", "Hãy tải CSV trước khi chạy theo lô.")
        label = "Chấm điểm CSV"
    for model in sorted(model_choices, key=lambda model: model != primary):
        policy = select_policy(db, model, cost_policy)
        runs.start(db, user, RunInput(
            name=label, test_type=data.test_type, dataset_key=key, model_version_id=model.id, policy_id=policy.id,
            limit=data.limit or 1_000_000, rate=data.rate,
            review_limit=config.review_limit if not replay and model.calibrator_path else None,
        ), group_config={"group_id": group_id, "analyst_replay": replay,
                         "scenario": scenario, "scenario_policy_id": cost_policy.id,
                         "independent_test_confirmed": bool(digest_confirmed and digest ==
                                                            model.metadata_json.get("time_split_dataset_sha256"))})
    db.commit()
    return group(db, group_id)


def get_group(db, group_id, *, lock=False):
    rows = demo.group_runs(db, str(group_id), lock=lock)
    if not rows:
        raise AppError(404, "group_not_found", "Không tìm thấy đợt kiểm thử.")
    return rows


def group(db, group_id, reveal=False):
    result = []
    for row in get_group(db, group_id):
        data = RunOut.model_validate(row).model_dump()
        metrics = data["metrics_json"] or {}
        if not reveal:
            metrics = {key: metrics[key] for key in ("success", "failed", "remaining", "failure", "inference_ms") if key in metrics} | {
                "policy": {key: value for key, value in metrics.get("policy", {}).items()
                           if key in {"decision_counts", "expected_cost"}}}
        result.append({**data, "metrics_json": metrics, "model": model_dict(db.get(ModelVersion, row.model_version_id))})
    return {"group_id": str(group_id), "runs": result}


def control(db, group_id, data, user):
    rows = get_group(db, group_id, lock=True)
    if data.action != "stop" and rows[0].test_type != "REPLAY":
        raise AppError(409, "replay_required", "Thao tác này chỉ dùng khi phát lại.")
    if data.action == "speed" and data.rate is None:
        raise AppError(422, "rate_required", "Chọn tốc độ phát lại.")
    now = datetime.now(timezone.utc)
    for row in rows:
        if row.status not in runs.LIVE:
            continue
        config = dict(row.configuration_json)
        if data.action == "pause":
            config["paused"] = True
            row.next_step_at = None
        elif data.action == "resume":
            config["paused"] = False
            row.next_step_at = now
        elif data.action == "speed":
            config["rate"] = data.rate
        else:
            row.status = TestStatus.CANCELLED
            row.completed_at = now
            row.next_step_at = None
        row.configuration_json = config
        record(db, user, "RUN_" + data.action.upper(), "test_run", row.id)
    db.commit()
    return group(db, group_id)


def results(db, group_id, limit, offset, reveal, differences, newest):
    group_rows = get_group(db, group_id)
    grouped = {}
    for prediction, tx in demo.results(db, [row.id for row in group_rows], limit, offset, differences, newest):
        row = grouped.setdefault(tx.id, {"id": tx.id, "source_reference": tx.source_reference, "amount": tx.amount,
                                        "time": tx.source_transaction_time, "predictions": []})
        if reveal:
            row["ground_truth_class"] = tx.ground_truth_class
        row["predictions"].append(PredictionOut.model_validate(prediction).model_dump())
    return list(grouped.values())


def test_rows(offset, limit):
    _, _, _, test = research_data.info()
    return {"total": len(test), "rows": [{"test_row": offset + index, "amount": amount, "time": time}
            for index, (time, amount) in enumerate(test.iloc[offset:offset + limit][["Time", "Amount"]]
                                                   .itertuples(index=False, name=None), 1)]}


def what_if(db, data):
    models = active_models(db)
    if not models:
        raise AppError(503, "version_unavailable", "Chưa có mô hình để phân tích giả định.")
    _, _, _, test = research_data.info()
    if data.test_row > len(test):
        raise AppError(404, "test_row_not_found", "Không tìm thấy giao dịch trong tập Test.")
    tx = test.iloc[data.test_row - 1]
    original_amount = float(tx["Amount"])
    changed_amount = original_amount if data.amount is None else data.amount
    features = {name: float(tx[name]) for name in FEATURES[:-1]}
    original_scenario = demo.config(db).scenario
    original_policy, changed_policy = scenario_policy(db, original_scenario), scenario_policy(db, data.scenario)
    config = settings()
    adapter = NotebookAdapter(config.artifact_root, research_root=config.dacn_root)
    result = []
    for model in models:
        began = perf_counter()
        inputs = [(original_amount, features)]
        if changed_amount != original_amount:
            inputs.append((changed_amount, features))
        outputs = adapter.predict_many(model, inputs)
        inference_ms = (perf_counter() - began) * 1000
        values = []
        for output, amount, policy in ((outputs[0], original_amount, original_policy), (outputs[-1], changed_amount, changed_policy)):
            decision = decide(output, amount, select_policy(db, model, policy), batch=True)
            values.append({**vars(output), "decision": decision.action, "costs": decision.costs,
                           "review_benefit": decision.review_benefit})
        result.append({"model": model_dict(model), "inference_ms": inference_ms, "before": values[0], "after": values[1]})
    return {"hypothetical": True, "test_row": data.test_row, "original_amount": original_amount,
            "changed_amount": changed_amount, "original_scenario": original_scenario, "changed_scenario": data.scenario,
            "models": result}
