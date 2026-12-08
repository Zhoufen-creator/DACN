import hashlib
from functools import lru_cache

from app.core.config import settings
from app.core.errors import AppError
from app.integrations.ml import FEATURES


DATASET_NAME = "Credit Card Fraud · Test theo thời gian"
SPLIT_COUNTS = ((170235, 342), (56745, 57), (56746, 74))


def dataset_path():
    cfg = settings()
    if cfg.dacn_dataset_path is not None:
        return cfg.dacn_dataset_path
    research_csv = cfg.dacn_root / "dataset" / "creditcard.csv"
    sibling_csv = cfg.dacn_root.parent / "dataset" / "creditcard.csv"
    return sibling_csv if not research_csv.is_file() and sibling_csv.is_file() else research_csv


def info():
    path = dataset_path()
    try:
        stat = path.stat()
        if not path.is_file():
            raise OSError
        return read_test(path, stat.st_size, stat.st_mtime_ns, settings().dacn_dataset_sha256)
    except AppError:
        raise
    except (OSError, ValueError, ImportError) as exc:
        raise AppError(503, "research_dataset_unavailable",
                       "Cần dataset/creditcard.csv gốc và các thư viện suy luận để phát lại tập Test.") from exc


@lru_cache(maxsize=2)
def read_test(path, size, modified_ns, expected_digest):
    import numpy as np
    import pandas as pd

    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if expected_digest is not None and expected_digest != digest:
            raise AppError(409, "research_dataset_checksum", "SHA-256 của dữ liệu nghiên cứu không khớp.")
        stream.seek(0)
        frame = pd.read_csv(stream)
    if list(frame.columns) != ["Time", *FEATURES, "Class"]:
        raise ValueError("Schema không khớp notebook.")
    if (not np.isfinite(frame.to_numpy(dtype=np.float64)).all() or not frame["Class"].isin([0, 1]).all()
            or (frame[["Time", "Amount"]] < 0).any().any()):
        raise ValueError("Dataset có giá trị không hợp lệ.")

    # module/ml_utils.py: load_data(drop_duplicates=True), sau đó split_time mặc định.
    ordered = frame.drop_duplicates().reset_index(drop=True).sort_values("Time").reset_index(drop=True)
    train_end, validation_end = int(len(ordered) * 0.6), int(len(ordered) * (0.6 + 0.2))
    train, validation, test = ordered.iloc[:train_end], ordered.iloc[train_end:validation_end], ordered.iloc[validation_end:]
    if tuple((len(part), int(part["Class"].sum())) for part in (train, validation, test)) != SPLIT_COUNTS:
        raise AppError(409, "research_split_mismatch", "Số dòng hoặc số nhãn gian lận lệch báo cáo split_time.")
    key = hashlib.sha256(f"DACN:split_time:deduplicated:{digest}".encode()).hexdigest()
    return key, digest, expected_digest is not None, test.copy()
