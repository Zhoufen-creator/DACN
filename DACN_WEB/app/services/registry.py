import json
import logging
from importlib.metadata import PackageNotFoundError, version


from app.core.config import settings
from app.core.errors import AppError
from app.integrations.ml import ANOMALY_MODELS, MODELS, MODEL_LABELS, PLATT_REPORT, artifact_paths, read_calibrator, read_model, read_platt_report
from app.models.registry import ModelVersion
from app.repositories import demo, registry
from app.repositories.records import add, get_record, lock_scope
from app.schemas.registry import Artifact, ModelOut
from app.services.audit import record

logger = logging.getLogger(__name__)


def reject_json_constant(value):
    raise ValueError("Manifest chứa hằng số JSON không hữu hạn.")


def manifest():
    path = settings().ml_manifest_path
    if path is None:
        return {}
    try:
        with path.open("rb") as stream:
            data = stream.read(65537)
        entries = json.loads(data, parse_constant=reject_json_constant) if len(data) <= 65536 else None
        if not isinstance(entries, dict) or entries.keys() - MODELS.keys():
            raise ValueError("Invalid manifest structure.")
        return {name: Artifact.model_validate(item) for name, item in entries.items()}
    except (OSError, ValueError) as exc:
        raise AppError(503, "manifest_unavailable", "Manifest triển khai không đọc được hoặc sai cấu trúc.") from exc


def inspect_version(kind, artifact, digest, calibrator_digest, libraries, calibrator_path=None):
    config = settings()
    for library, expected_version in libraries.items():
        if library not in {"numpy", "scikit-learn", "xgboost", "joblib"} or version(library) != expected_version:
            raise ValueError("Phiên bản thư viện không khớp manifest.")
    expected, calibrator = artifact_paths(kind)
    if kind not in MODELS or expected != artifact:
        raise ValueError("Path không thuộc danh sách artifact hỗ trợ.")
    _, threshold, features = read_model(config.artifact_root, kind, digest)
    if calibrator_digest:
        if kind in ANOMALY_MODELS:
            raise ValueError("Isolation Forest không hỗ trợ bộ Platt xác suất.")
        if calibrator_path == PLATT_REPORT:
            read_platt_report(config.dacn_root, kind, calibrator_digest)
        else:
            read_calibrator(config.artifact_root, kind, calibrator_digest)
    return threshold, features


def assert_model_ready(model):
    metadata = model.metadata_json
    kind = metadata.get("kind")
    try:
        if kind not in MODELS or (
            bool(model.calibrator_path) != bool(metadata.get("calibrator_sha256"))
            or (model.calibrator_path and model.calibrator_path not in (artifact_paths(kind)[1], PLATT_REPORT))
        ):
            raise ValueError("Metadata không hợp lệ.")
        threshold, features = inspect_version(
            kind, model.artifact_path, metadata["sha256"], metadata.get("calibrator_sha256"),
            metadata.get("libraries", {}), model.calibrator_path,
        )
        if features != model.feature_schema_json or threshold != metadata["threshold"]:
            raise ValueError("Hợp đồng registry khác artifact.")
    except Exception as exc:
        logger.warning("Artifact model %s unavailable (%s)", model.id, type(exc).__name__)
        raise AppError(503, "model_unavailable", "Artifact mô hình thiếu hoặc không tương thích.") from exc


def model_state(model):
    try:
        assert_model_ready(model)
        return "AVAILABLE"
    except AppError:
        return "UNAVAILABLE"


def register(db, kind, spec, actor=None, activate=False):
    if kind not in MODELS:
        raise AppError(404, "artifact_not_approved", "Artifact không có trong manifest được xác nhận.")
    path, calibrator = artifact_paths(kind)
    digest = spec.calibrator_sha256 or spec.platt_report_sha256
    if spec.platt_report_sha256:
        calibrator = PLATT_REPORT
    if digest is None:
        calibrator = None
    try:
        threshold, features = inspect_version(kind, path, spec.sha256, digest, spec.libraries, calibrator)
    except Exception as exc:
        logger.warning("Manifest artifact %s could not be verified (%s)", kind, type(exc).__name__)
        raise AppError(503, "model_unavailable", "Artifact thiếu, sai checksum hoặc không tương thích.") from exc
    lock_scope(db, 303)
    row = registry.by_version(db, kind, spec.version)
    if row is not None:
        if (row.metadata_json.get("sha256") != spec.sha256
                or row.metadata_json.get("calibrator_sha256") != digest or row.calibrator_path != calibrator
                or row.metadata_json.get("time_split_dataset_sha256") != spec.time_split_dataset_sha256
                or row.feature_schema_json != features or row.metadata_json.get("threshold") != threshold):
            raise AppError(409, "immutable_model", "Hãy dùng phiên bản mới cho artifact đã thay đổi.")
        if activate:
            mark_active(db, row, actor)
        return row

    metadata = {"kind": kind, "sha256": spec.sha256, "threshold": threshold, "libraries": {}}
    for library in ("numpy", "scikit-learn", "xgboost", "joblib"):
        try:
            metadata["libraries"][library] = version(library)
        except PackageNotFoundError:
            continue
    if digest:
        metadata["calibrator_sha256"] = digest
    if spec.time_split_dataset_sha256:
        metadata["time_split_dataset_sha256"] = spec.time_split_dataset_sha256
    row = ModelVersion(
        name=kind, version=spec.version, artifact_path=path,
        calibrator_path=calibrator,
        feature_schema_json=features, metadata_json=metadata, is_active=False,
        eval_metrics_json=spec.evaluation.model_dump() if spec.evaluation else None,
    )
    add(db, row, flush=True)
    if actor:
        record(db, actor, "MODEL_REGISTER", "model", row.id, version=row.version)
    if activate:
        mark_active(db, row, actor)
    return row


def listing(db, limit, offset):
    return registry.listing(db, limit, offset)


def management_listing(db, limit, offset):
    rows = registry.listing(db, limit, offset)
    return [
        {**ModelOut.model_validate(row).model_dump(), "availability": model_state(row),
         "artifact_path": row.artifact_path, "calibrator_path": row.calibrator_path,
         "sha256": row.metadata_json.get("sha256"), "libraries": row.metadata_json.get("libraries"),
         "calibrator_sha256": row.metadata_json.get("calibrator_sha256")}
        for row in rows
    ]

def approved():
    return [{"name": name, "version": entry.version, "sha256": entry.sha256} for name, entry in manifest().items()]


def register_approved(db, kind, user):
    spec = manifest().get(kind)
    if spec is None:
        raise AppError(404, "artifact_not_approved", "Mô hình chưa được xác nhận trong manifest.")
    row = register(db, kind, spec, actor=user)
    db.commit()
    return row


def activate(db, model_id, user):
    lock_scope(db, 303)
    row = get_record(db, ModelVersion, model_id)
    assert_model_ready(row)
    mark_active(db, row, user)
    db.commit()
    return row


def mark_active(db, row, actor):
    registry.deactivate_older(db, row)
    if not row.is_active:
        row.is_active = True
        if actor is not None:
            record(db, actor, "MODEL_ACTIVATE", "model", row.id, version=row.version)


def bootstrap_models(db):
    try:
        entries = manifest()
    except AppError as exc:
        logger.warning("%s", exc.detail["message"])
        return
    for kind, spec in entries.items():
        try:
            register(db, kind, spec, activate=True)
            db.commit()
        except AppError as exc:
            db.rollback()
            logger.warning("%s: %s", kind, exc.detail["message"])


def primary_model(db):
    config = demo.config(db)
    models = registry.active_models(db)
    selected = next((model for model in models if model.id == config.primary_model_id), None)
    if selected is not None:
        return selected
    priority = {name: index for index, name in enumerate(MODEL_LABELS)}
    ordered = sorted(models, key=lambda row: priority.get(row.name, len(priority)))
    return next((model for model in ordered if model_state(model) == "AVAILABLE"), None)
