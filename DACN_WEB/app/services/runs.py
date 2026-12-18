import asyncio
import csv
import logging
from datetime import datetime, timedelta, timezone
from io import StringIO
from time import perf_counter

from sqlalchemy.orm import Session

from app.core.database import engine
from app.core.config import settings
from app.core.errors import AppError
from app.integrations.ml import NotebookAdapter, to_record
from app.models.predictions import Decision, ReviewStatus
from app.models.registry import ModelVersion
from app.models.policies import PolicyConfig, PolicyMethod
from app.models.runs import TestRun, TestStatus, TestType
from app.repositories import runs, transactions as transaction_repository
from app.repositories.records import add, find, get_record, list_records
from app.schemas.predictions import PredictionOut
from app.schemas.runs import RunOut
from app.services.audit import record
from app.services.history import history_for
from app.services.metrics import aggregate_results
from app.services.predictions import evaluate_transaction, make_prediction
from app.services.registry import assert_model_ready

logger = logging.getLogger(__name__)
LIVE = (TestStatus.PENDING, TestStatus.RUNNING)
CHUNK = 256


def start(db, user, data, *, group_config=None):
    model = get_record(db, ModelVersion, data.model_version_id)
    policy = get_record(db, PolicyConfig, data.policy_id)
    if not model.is_active or (not policy.is_active and group_config is None):
        raise AppError(409, "inactive_version", "Chọn mô hình và chính sách đã kích hoạt.")
    assert_model_ready(model)
    cost_based = policy.decision_method == PolicyMethod.EXPECTED_COST
    if cost_based and not model.calibrator_path:
        raise AppError(409, "calibrator_required", "Chính sách chi phí cần bộ hiệu chỉnh tương thích.")
    capacity = data.review_limit if data.review_limit is not None else policy.max_review_limit
    if capacity is not None and (not cost_based or data.test_type != TestType.BATCH):
        raise AppError(409, "batch_policy_required", "Giới hạn Top K chỉ áp dụng cho Batch Test dùng chính sách chi phí.")
    count, last = transaction_repository.dataset_bounds(db, data.dataset_key)
    if not count:
        raise AppError(404, "dataset_not_found", "Nguồn dữ liệu chưa được nhập.")
    dbrow = TestRun(
        name=data.name, test_type=data.test_type, dataset_reference=data.dataset_key,
        model_version_id=model.id, policy_id=policy.id, created_by=user.id, status=TestStatus.PENDING,
        configuration_json={"limit": min(count, data.limit), "upper_id": last, "cursor": 0,
                            "rate": data.rate, "review_limit": capacity, "independent_test_confirmed": False,
                            **(group_config or {})},
        metrics_json={"success": 0, "failed": 0, "remaining": min(count, data.limit), "errors": []},
        next_step_at=datetime.now(timezone.utc),
    )
    add(db, dbrow, flush=True)
    record(db, user, "RUN_CREATE", "test_run", dbrow.id, test_type=data.test_type)
    if group_config is None:
        db.commit()
    return dbrow


def cancel(db, user, run_id):
    row = runs.lock_run(db, run_id)
    if row is None:
        raise AppError(404, "not_found", "Không tìm thấy đợt kiểm thử.")
    if row.status not in LIVE:
        raise AppError(409, "run_finished", "Đợt kiểm thử đã kết thúc.")
    row.status = TestStatus.CANCELLED
    row.completed_at = datetime.now(timezone.utc)
    row.next_step_at = None
    record(db, user, "RUN_CANCEL", "test_run", row.id)
    db.commit()
    return row


def allocate_batch(db, run_id, capacity):
    import numpy as np

    rows = runs.ranked_predictions(db, run_id)
    benefits = np.asarray([row.review_benefit for row in rows])
    want = benefits > 0
    if want.sum() > capacity:
        keep = np.zeros_like(want)
        keep[np.argsort(-benefits)[:capacity]] = True
        want &= keep
    for review, row in zip(want, rows, strict=True):
        costs = row.expected_costs_json
        if review:
            row.system_decision = Decision.REVIEW
            row.review_status = ReviewStatus.PENDING_REVIEW
        else:
            row.system_decision = (
                Decision.APPROVE if costs[Decision.APPROVE] <= costs[Decision.RECOMMEND_BLOCK]
                else Decision.RECOMMEND_BLOCK
            )
    db.flush()


def next_step(db, now):
    row = runs.next_due(db, LIVE, now)
    if row is None:
        return False
    model = find(db, ModelVersion, row.model_version_id)
    policy = find(db, PolicyConfig, row.policy_id)
    config = dict(row.configuration_json)
    original_cursor = config["cursor"]
    run_id = row.id
    metrics = dict(row.metrics_json)
    metrics["errors"] = list(metrics["errors"])
    row.started_at = row.started_at or now
    row.status = TestStatus.RUNNING
    replay = row.test_type == TestType.REPLAY
    capacity = config["review_limit"]
    step_size = min(1 if replay else CHUNK, metrics["remaining"])
    transactions = transaction_repository.dataset_chunk(
        db, row.dataset_reference, config["cursor"], config["upper_id"], step_size
    )
    try:
        if metrics["remaining"] and not transactions:
            raise AppError(409, "dataset_changed", "Nguồn dữ liệu thay đổi trong lúc kiểm thử.")
        assert_model_ready(model)
        outputs = None
        if config.get("group_id") and transactions:
            runtime = settings()
            adapter = NotebookAdapter(runtime.artifact_root, research_root=runtime.dacn_root)
            start_time = perf_counter()
            try:
                records = [to_record(tx.amount, tx.source_transaction_time, tx.features_json) for tx in transactions]
                history = history_for(db, row.dataset_reference, transactions[0].id,
                                      [tx.features_json.get("card1") for tx in transactions])
                outputs = adapter.predict_many(model, records, history)
            except AppError as exc:
                if exc.status_code != 422:
                    raise
            metrics["inference_ms"] = metrics.get("inference_ms", 0) + (perf_counter() - start_time) * 1000
        for index, tx in enumerate(transactions):
            try:
                prediction = (make_prediction(tx, model, policy, outputs[index], row.id, capacity is not None)
                              if outputs is not None else evaluate_transaction(db, tx, model, policy, row.id, capacity is not None))
            except AppError as exc:
                if exc.status_code != 422:
                    raise
                metrics["failed"] += 1
                if len(metrics["errors"]) < 25:
                    metrics["errors"].append({"transaction_id": tx.id, "code": exc.detail["code"]})
            else:
                add(db, prediction)
                metrics["success"] += 1
            config["cursor"] = tx.id
            metrics["remaining"] -= 1

        if not metrics["remaining"]:
            db.flush()
            if capacity is not None:
                allocate_batch(db, row.id, capacity)
            cost_policy = find(db, PolicyConfig, config["scenario_policy_id"]) if config.get("scenario_policy_id") else policy
            metrics.update(aggregate_results(runs.result_rows(db, row.id, streaming=True),
                                             model.metadata_json.get("threshold"), cost_policy))
            row.status = TestStatus.COMPLETED
            row.completed_at = datetime.now(timezone.utc)
            row.next_step_at = None
        else:
            row.next_step_at = datetime.now(timezone.utc) + timedelta(seconds=(1 / config["rate"] if replay else 0))
    except AppError as exc:
        row.status = TestStatus.FAILED
        row.completed_at = datetime.now(timezone.utc)
        row.next_step_at = None
        metrics["failure"] = exc.detail
    except Exception:
        logger.exception("Không hoàn tất được bước xử lý của đợt %s.", run_id)
        db.rollback()
        current = runs.lock_run(db, run_id)
        if current and current.status in LIVE and current.configuration_json["cursor"] == original_cursor:
            current.status = TestStatus.FAILED
            current.completed_at = datetime.now(timezone.utc)
            current.next_step_at = None
            current.metrics_json = {**current.metrics_json, "failure": {
                "code": "worker_error", "message": "Tác vụ gặp lỗi. Tiến độ đã lưu được giữ lại.",
            }}
        db.commit()
        return True
    row.configuration_json = config
    row.metrics_json = metrics
    db.commit()
    return True


def work():
    with Session(engine()) as db:
        try:
            next_step(db, datetime.now(timezone.utc))
            scheduled = runs.next_scheduled_at(db, LIVE)
            if scheduled is not None:
                return max(0.02, min(0.4, (scheduled - datetime.now(timezone.utc)).total_seconds()))
        except Exception:
            logger.exception("Worker kiểm thử thất bại. Giao dịch chưa hoàn thành được rollback.")
        return 0.4


async def worker(stop):
    while not stop.is_set():
        delay = await asyncio.to_thread(work)
        try:
            await asyncio.wait_for(stop.wait(), timeout=delay)
        except TimeoutError:
            continue


def detail(db, run_id):
    return get_record(db, TestRun, run_id)


def listing(db, limit, offset):
    return list_records(db, TestRun, limit, offset)


def compare(db, ids):
    rows = [get_record(db, TestRun, run_id) for run_id in dict.fromkeys(ids)]
    if len(rows) < 2 or any(row.status != TestStatus.COMPLETED for row in rows):
        raise AppError(409, "comparison_incomplete", "Cần ít nhất hai đợt đã hoàn tất.")
    keys = [runs.transaction_ids(db, row.id) for row in rows]
    comparable = (
        bool(keys[0]) and all(key == keys[0] for key in keys)
        and len({(row.test_type, row.dataset_reference, row.configuration_json["review_limit"],
                  row.configuration_json["limit"]) for row in rows}) == 1
    )
    return {"comparable": comparable, "compared_rows": len(keys[0]) if comparable else None,
            "runs": [RunOut.model_validate(row).model_dump() for row in rows]}

def results(db, run_id, limit, offset):
    get_record(db, TestRun, run_id)
    return [
        {**PredictionOut.model_validate(row).model_dump(), "ground_truth_class": tx.ground_truth_class,
         "source_row": tx.source_row, "source_transaction_time": tx.source_transaction_time, "amount": tx.amount}
        for row, tx in runs.result_rows(db, run_id, limit=limit, offset=offset)
    ]

def prepare_export(db, run_id):
    run = RunOut.model_validate(get_record(db, TestRun, run_id))
    if run.status in LIVE:
        raise AppError(409, "run_active", "Chờ đợt kiểm thử kết thúc trước khi xuất CSV.")

    def stream():
        buffer = StringIO()
        writer = csv.writer(buffer)

        def write(values):
            buffer.seek(0)
            buffer.truncate(0)
            writer.writerow(values)
            return buffer.getvalue()

        yield write(["run_id", "status", "test_type", "model_version_id", "policy_id", "dataset",
                     "row_limit", "review_limit", "independent_test_confirmed", "transaction_id",
                     "source_row", "source_transaction_time", "predicted_at", "ground_truth_class",
                     "raw_score", "predicted_prob", "calibrated_prob", "decision",
                     "expected_approve", "expected_review", "expected_block", "review_benefit"])
        with Session(engine()) as stream_db:
            for prediction, tx in runs.result_rows(stream_db, run_id, streaming=True):
                costs = prediction.expected_costs_json or {}
                yield write([
                    run.id, run.status, run.test_type, run.model_version_id, run.policy_id,
                    run.dataset_reference, run.configuration_json.get("limit"),
                    run.configuration_json.get("review_limit"), run.configuration_json.get("independent_test_confirmed"),
                    tx.id, tx.source_row, tx.source_transaction_time, prediction.predicted_at.isoformat(),
                    tx.ground_truth_class, prediction.raw_score, prediction.predicted_prob,
                    prediction.calibrated_prob, prediction.system_decision,
                    costs.get("APPROVE"), costs.get("REVIEW"), costs.get("RECOMMEND_BLOCK"), prediction.review_benefit,
                ])

    return stream()
