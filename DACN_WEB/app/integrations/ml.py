import hashlib
import logging
import warnings
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from pathlib import Path

from app.core.errors import AppError
from app.models.registry import ModelVersion


logger = logging.getLogger(__name__)
MODELS = {
    "random_forest": ("sklearn.ensemble._forest", "RandomForestClassifier"),
    "xgboost": ("xgboost.sklearn", "XGBClassifier"),
    "isolation_forest": ("sklearn.ensemble._iforest", "IsolationForest"),
    "isolation_forest_selected": ("sklearn.ensemble._iforest", "IsolationForest"),
}
MODEL_LABELS = {"xgboost": "XGBoost", "random_forest": "Random Forest",
                "isolation_forest": "Isolation Forest",
                "isolation_forest_selected": "Isolation Forest (chọn đặc trưng)"}
FEATURES = [*(f"V{i}" for i in range(1, 29)), "Amount"]
ANOMALY_MODELS = {"isolation_forest", "isolation_forest_selected"}
PLATT_REPORT = "results/cost_aware_metrics.json"


@dataclass(frozen=True)
class ModelOutput:
    threshold: float
    raw_score: float | None = None
    predicted_prob: float | None = None
    calibrated_prob: float | None = None


def artifact_paths(name: str) -> tuple[str, str]:
    return f"results/{name}.joblib", f"results/{name}_platt.joblib"


@lru_cache(maxsize=12)
def load_verified(root: Path, relative: str, digest: str):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Artifact nằm ngoài thư mục trọng số đã cấu hình.")
    with path.open("rb") as artifact:
        if hashlib.file_digest(artifact, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 không khớp: {relative}")
        import joblib
        from sklearn.exceptions import InconsistentVersionWarning

        artifact.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", InconsistentVersionWarning)
            return joblib.load(artifact)


@lru_cache(maxsize=8)
def read_platt_report(root: Path, name: str, digest: str):
    import json

    path = (root / PLATT_REPORT).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Báo cáo nằm ngoài DACN_ROOT.")
    contents = path.read_bytes()
    if hashlib.sha256(contents).hexdigest() != digest:
        raise ValueError("SHA-256 của báo cáo Platt không khớp.")
    report = json.loads(contents)
    if (report["split"], report["seed"]) != ("time", 42):
        raise ValueError("Báo cáo Platt cần thuộc lần chia theo thời gian, seed 42.")
    saved = report["platt"][MODEL_LABELS[name]]
    coef, intercept = float(saved["coef"]), float(saved["intercept"])
    if not (isfinite(coef) and isfinite(intercept)):
        raise ValueError("Tham số Platt không hợp lệ.")
    return coef, intercept


def class_path(model):
    return type(model).__module__, type(model).__name__


def read_model(root: Path, name: str, digest: str):
    bundle = load_verified(root, artifact_paths(name)[0], digest)
    model, threshold, names = bundle["model"], float(bundle["threshold"]), bundle["features"]
    if class_path(model) != MODELS[name]:
        raise ValueError("Loại mô hình không khớp notebook.")
    if not isinstance(names, (list, tuple)) or not all(isinstance(n, str) and n for n in names):
        raise ValueError("Danh sách đặc trưng không hợp lệ.")
    if (not names or len(names) != len(set(names)) or not set(names).issubset(FEATURES)
            or (name != "isolation_forest_selected" and list(names) != FEATURES)):
        raise ValueError("Đặc trưng không khớp hợp đồng của notebook.")
    if model.n_features_in_ != len(names) or not isfinite(threshold):
        raise ValueError("Số đặc trưng hoặc ngưỡng mô hình không hợp lệ.")
    if name not in ANOMALY_MODELS and (list(model.classes_) != [0, 1] or not 0 <= threshold <= 1):
        raise ValueError("Mô hình nhị phân phải dùng thứ tự lớp [0, 1] và ngưỡng xác suất.")
    return model, threshold, list(names)


def read_calibrator(root: Path, name: str, digest: str):
    calibrator = load_verified(root, artifact_paths(name)[1], digest)
    if (class_path(calibrator) != ("sklearn.linear_model._logistic", "LogisticRegression")
            or calibrator.n_features_in_ != 1 or list(calibrator.classes_) != [0, 1]):
        raise ValueError("Bộ hiệu chỉnh không theo hợp đồng Platt trên logit.")
    return calibrator


class NotebookAdapter:
    def __init__(self, root: Path, *, research_root: Path | None = None):
        self.root = root
        self.research_root = research_root or root

    def predict(self, version: ModelVersion, amount: float, features: dict[str, float]) -> ModelOutput:
        return self.predict_many(version, [(amount, features)])[0]

    def predict_many(self, version: ModelVersion, transactions) -> list[ModelOutput]:
        names = version.feature_schema_json
        rows = []
        required = set(names)
        allowed = set(FEATURES)
        for amount, features in transactions:
            values = {**features, "Amount": amount}
            missing, extra = sorted(required - values.keys()), sorted(values.keys() - allowed)
            if missing or extra:
                raise AppError(422, "feature_mismatch", f"Thiếu đặc trưng {missing}. Thừa đặc trưng {extra}.")
            rows.append([values[name] for name in names])
        try:
            return self._infer(version, rows)
        except Exception as exc:
            logger.exception("Không thể suy luận với model_version_id=%s", version.id)
            raise AppError(503, "model_unavailable", "Không thể sử dụng artifact của mô hình.") from exc

    def _infer(self, version: ModelVersion, rows: list[list[float]]) -> list[ModelOutput]:
        import numpy as np

        kind = version.metadata_json["kind"]
        model, threshold, names = read_model(self.root, kind, version.metadata_json["sha256"])
        if names != version.feature_schema_json:
            raise ValueError("Schema trong registry khác schema của artifact.")
        inputs = np.asarray(rows, dtype=np.float64)
        if not np.isfinite(inputs).all():
            raise ValueError("Đặc trưng chứa giá trị không hữu hạn.")
        if kind in ANOMALY_MODELS:
            scores = -model.score_samples(inputs)
            if not np.isfinite(scores).all():
                raise ValueError("Điểm bất thường không hữu hạn.")
            return [ModelOutput(threshold=threshold, raw_score=float(score)) for score in scores]

        probabilities = model.predict_proba(inputs)[:, 1]
        if not np.all((0 <= probabilities) & (probabilities <= 1)):
            raise ValueError("Xác suất từ mô hình ngoài miền [0, 1].")
        if not version.calibrator_path:
            return [ModelOutput(threshold=threshold, predicted_prob=float(p)) for p in probabilities]
        clipped = np.clip(probabilities, 1e-6, 1 - 1e-6)
        logits = np.log(clipped / (1 - clipped)).reshape(-1, 1)
        if version.calibrator_path == PLATT_REPORT:
            from scipy.special import expit

            coef, intercept = read_platt_report(self.research_root, kind, version.metadata_json["calibrator_sha256"])
            calibrated = expit(logits[:, 0].astype(np.float64) * coef + intercept)
        else:
            calibrator = read_calibrator(self.root, kind, version.metadata_json["calibrator_sha256"])
            calibrated = calibrator.predict_proba(logits)[:, 1]
        if not np.all((0 <= calibrated) & (calibrated <= 1)):
            raise ValueError("Xác suất hiệu chỉnh ngoài miền [0, 1].")
        return [ModelOutput(threshold=threshold, predicted_prob=float(p), calibrated_prob=float(q))
                for p, q in zip(probabilities, calibrated, strict=True)]
