"""Tập Test của nghiên cứu (20% giao dịch cuối theo thời gian) và lịch sử giao dịch trước đó.

Hai tệp do DACN/src/IEEE/demo/export_test_csv.py tạo trong DACN/dataset/IEEE/demo/:
- ieee_test.csv: tập Test, cột gốc của Kaggle IEEE-CIS (có nhãn isFraud).
- lich_su_truoc_test.csv: giao dịch train + validation (5 cột, không nhãn), để tính lịch sử thẻ cho giao dịch Test.
"""
import hashlib
from functools import lru_cache

from app.core.config import settings
from app.core.errors import AppError
from app.integrations.ml import AMOUNT_FIELD, HISTORY_COLUMNS, ID_FIELD, LABEL_FIELD, TIME_FIELD


DATASET_NAME = "Tập Test · 20% giao dịch cuối"
TEST_FILE = "dataset/IEEE/demo/ieee_test.csv"
HISTORY_FILE = "dataset/IEEE/demo/lich_su_truoc_test.csv"
# (số dòng, số gian lận) của train, validation, test theo báo cáo results/IEEE/prepare/prepare_info.json
SPLIT_COUNTS = ((354324, 11988), (118108, 4611), (118108, 4064))


def dataset_path():
    cfg = settings()
    return cfg.dacn_dataset_path if cfg.dacn_dataset_path is not None else cfg.dacn_root / TEST_FILE


def history_path():
    return settings().dacn_root / HISTORY_FILE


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
                       f"Cần tệp {TEST_FILE} trong thư mục DACN để phát lại tập Test.") from exc


@lru_cache(maxsize=2)
def read_test(path, size, modified_ns, expected_digest):
    import numpy as np
    import pandas as pd

    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if expected_digest is not None and expected_digest != digest:
            raise AppError(409, "research_dataset_checksum", "SHA-256 của tập Test không khớp.")
        stream.seek(0)
        frame = pd.read_csv(stream, low_memory=False)
    # dữ liệu gốc vốn ở float32 (mô hình cũng đọc ở float32): giữ float32 để giảm nửa bộ nhớ (~118 nghìn x 430 cột)
    floats = frame.select_dtypes("float64").columns
    frame[floats] = frame[floats].astype(np.float32)
    required = [ID_FIELD, LABEL_FIELD, TIME_FIELD, AMOUNT_FIELD]
    if any(column not in frame.columns for column in required):
        raise ValueError("Thiếu cột bắt buộc.")
    if (not frame[LABEL_FIELD].isin([0, 1]).all() or not np.isfinite(frame[[TIME_FIELD, AMOUNT_FIELD]].to_numpy(np.float64)).all()
            or (frame[[TIME_FIELD, AMOUNT_FIELD]] < 0).any().any() or not frame[TIME_FIELD].is_monotonic_increasing):
        raise ValueError("Tập Test có giá trị không hợp lệ.")
    if (len(frame), int(frame[LABEL_FIELD].sum())) != SPLIT_COUNTS[2]:
        raise AppError(409, "research_split_mismatch", "Số dòng hoặc số gian lận của tập Test lệch báo cáo nghiên cứu.")
    key = hashlib.sha256(f"DACN:IEEE:test:{digest}".encode()).hexdigest()
    return key, digest, expected_digest is not None, frame.reset_index(drop=True)


def history_before_test():
    path = history_path()
    try:
        stat = path.stat()
        return read_history(path, stat.st_size, stat.st_mtime_ns)
    except (OSError, ValueError, ImportError) as exc:
        raise AppError(503, "history_unavailable", f"Cần tệp {HISTORY_FILE} trong thư mục DACN.") from exc


@lru_cache(maxsize=1)
def read_history(path, size, modified_ns):
    import numpy as np
    import pandas as pd

    frame = pd.read_csv(path, usecols=HISTORY_COLUMNS)
    # cùng độ chính xác với lúc huấn luyện (dữ liệu gốc được đọc ở float32)
    for column in HISTORY_COLUMNS[1:]:
        frame[column] = frame[column].astype(np.float32).astype(np.float64)
    frame[TIME_FIELD] = frame[TIME_FIELD].astype(np.int64)
    if len(frame) != SPLIT_COUNTS[0][0] + SPLIT_COUNTS[1][0]:
        raise ValueError("Số dòng lịch sử lệch báo cáo nghiên cứu.")
    return frame


def row_record(row) -> dict:
    """Một dòng của tập Test -> giao dịch theo cột gốc (bỏ ô trống, mã giao dịch và nhãn)."""
    import pandas as pd

    return {key: (value.item() if hasattr(value, "item") else value) for key, value in row.items()
            if key not in (ID_FIELD, LABEL_FIELD) and not pd.isna(value)}
