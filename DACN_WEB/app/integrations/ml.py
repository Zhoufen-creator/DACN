"""Nối Web với gói mô hình của DACN (pipeline IEEE-CIS).

Web không tự cài lại cách tính đặc trưng: mọi bước (đặc trưng, lịch sử thẻ, xác suất) đều gọi IEEEFraudScorer
trong DACN/module/IEEE/ieee_pipeline.py, nên kết quả trên Web khớp với notebook.
"""
import hashlib
import importlib
import logging
import sys
import warnings
from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from pathlib import Path

from app.core.errors import AppError
from app.models.registry import ModelVersion


logger = logging.getLogger(__name__)
# Tên nội bộ -> đường dẫn gói trong thư mục trọng số. Gói đã chứa sẵn bộ hiệu chỉnh xác suất.
MODELS = {"ieee": "models/IEEE/ieee_package.joblib"}
MODEL_LABELS = {"ieee": "Mô hình phát hiện gian lận"}
PACKAGE_VERSION = "ieee-1"
TIME_FIELD, AMOUNT_FIELD, LABEL_FIELD, ID_FIELD = "TransactionDT", "TransactionAmt", "isFraud", "TransactionID"
HISTORY_COLUMNS = [TIME_FIELD, AMOUNT_FIELD, "card1", "addr1", "D1"]


@dataclass(frozen=True)
class ModelOutput:
    threshold: float | None
    raw_score: float | None = None
    predicted_prob: float | None = None
    calibrated_prob: float | None = None


def artifact_paths(name: str) -> tuple[str, str]:
    """(gói mô hình, bộ hiệu chỉnh). Hai đường dẫn trùng nhau vì gói đã gồm bộ hiệu chỉnh."""
    return MODELS[name], MODELS[name]


@lru_cache(maxsize=2)
def pipeline(code_root: Path):
    """Nạp module pipeline từ thư mục DACN (chỉ đọc)."""
    root = str(code_root.resolve())
    if not (code_root / "module" / "IEEE" / "ieee_pipeline.py").is_file():
        raise FileNotFoundError("Không tìm thấy module/IEEE/ieee_pipeline.py trong DACN_ROOT.")
    if root not in sys.path:
        sys.path.insert(0, root)
    return importlib.import_module("module.IEEE.ieee_pipeline")


@lru_cache(maxsize=4)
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


def read_model(root: Path, name: str, digest: str):
    """Kiểm tra gói và trả về (gói, ngưỡng, danh sách cột dữ liệu gốc mà gói nhận)."""
    if name not in MODELS:
        raise ValueError("Mô hình không thuộc danh sách hỗ trợ.")
    pkg = load_verified(root, MODELS[name], digest)
    if not isinstance(pkg, dict) or pkg.get("version") != PACKAGE_VERSION:
        raise ValueError("Gói mô hình không đúng phiên bản IEEE.")
    names = pkg.get("raw_columns")
    if (not isinstance(names, list) or not names or len(names) != len(set(names))
            or not all(isinstance(n, str) and n for n in names) or AMOUNT_FIELD not in names):
        raise ValueError("Danh sách cột của gói không hợp lệ.")
    if list(pkg["xgb"].classes_) != [0, 1]:
        raise ValueError("Mô hình phải dùng thứ tự lớp [0, 1].")
    threshold = float(pkg["f1_threshold"])
    if not isfinite(threshold):
        raise ValueError("Ngưỡng không hợp lệ.")
    return pkg, threshold, [TIME_FIELD, *names]


def categorical_columns(root: Path, version: ModelVersion) -> set[str]:
    """Cột phân loại (giữ dạng chữ khi nhập dữ liệu), lấy từ bảng mã trong gói."""
    pkg, _, _ = read_model(root, version.metadata_json["kind"], version.metadata_json["sha256"])
    return set(pkg["cat_maps"])


@lru_cache(maxsize=4)
def scorer(root: Path, code_root: Path, digest: str):
    pkg, _, _ = read_model(root, "ieee", digest)
    module = pipeline(code_root)
    obj = module.IEEEFraudScorer.__new__(module.IEEEFraudScorer)   # dùng gói đã kiểm tra SHA-256, không đọc lại tệp
    obj.pkg = pkg
    return obj


def to_record(amount: float, time: float | None, features: dict) -> dict:
    if time is None:
        raise AppError(422, "time_required", "Giao dịch cần TransactionDT để tính lịch sử thẻ.")
    return {**features, TIME_FIELD: time, AMOUNT_FIELD: amount}


class NotebookAdapter:
    def __init__(self, root: Path, *, research_root: Path | None = None):
        self.root = root
        self.code_root = research_root or root

    def predict(self, version: ModelVersion, record: dict, history=None) -> ModelOutput:
        return self.predict_many(version, [record], history)[0]

    def predict_many(self, version: ModelVersion, records: list[dict], history=None) -> list[ModelOutput]:
        """records: các giao dịch theo cột gốc (cần TransactionDT, TransactionAmt). history: giao dịch trước đó."""
        allowed = set(version.feature_schema_json)
        for record in records:
            extra = sorted(record.keys() - allowed)
            if extra or TIME_FIELD not in record or AMOUNT_FIELD not in record:
                raise AppError(422, "feature_mismatch", f"Thiếu TransactionDT/TransactionAmt hoặc có cột lạ {extra[:5]}.")
        try:
            return self._infer(version, records, history)
        except AppError:
            raise
        except Exception as exc:
            logger.exception("Không thể suy luận với model_version_id=%s", version.id)
            raise AppError(503, "model_unavailable", "Không thể sử dụng gói mô hình.") from exc

    def _infer(self, version: ModelVersion, records: list[dict], history) -> list[ModelOutput]:
        import numpy as np
        import pandas as pd

        model = scorer(self.root, self.code_root, version.metadata_json["sha256"])
        categorical = model.pkg["cat_maps"]
        for record in records:
            for key, value in record.items():
                if isinstance(value, str) and key not in categorical:
                    try:
                        record[key] = float(value)
                    except ValueError:
                        raise AppError(422, "feature_type", f"Cột {key} phải là số.") from None
        frame = pd.DataFrame.from_records(records)
        out = model.score(frame, history=history)
        p = out["p_fraud"].to_numpy(np.float64)
        raw = out["score_raw"].to_numpy(np.float64)
        if not np.all(np.isfinite(p) & (p >= 0) & (p <= 1) & np.isfinite(raw)):
            raise ValueError("Xác suất ngoài miền [0, 1].")
        # predicted_prob: xác suất thô (ngưỡng F1 của gói áp lên giá trị này); calibrated_prob: xác suất cuối để ra quyết định
        threshold = float(model.pkg["f1_threshold"])
        return [ModelOutput(threshold=threshold, predicted_prob=float(r), calibrated_prob=float(v)) for r, v in zip(raw, p)]
