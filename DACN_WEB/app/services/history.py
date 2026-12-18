"""Lịch sử giao dịch để tính đặc trưng lịch sử thẻ (số lần, khoảng cách, số tiền trung bình trước đó).

Lịch sử = các giao dịch trước giai đoạn Test (tệp của nghiên cứu) + các giao dịch cùng nguồn dữ liệu đứng trước
lô đang chấm (thứ tự id = thứ tự thời gian trong tệp). Chỉ dùng TransactionDT, TransactionAmt, card1, addr1, D1;
không dùng nhãn.
"""
from functools import lru_cache

from sqlalchemy import select

from app.integrations import research_data
from app.integrations.ml import HISTORY_COLUMNS
from app.models.transactions import Transaction
from app.repositories.transactions import dataset_bounds


def _keys_frame(rows):
    import numpy as np
    import pandas as pd

    frame = pd.DataFrame(rows, columns=["id", *HISTORY_COLUMNS])
    for column in HISTORY_COLUMNS[1:]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype(np.float32).astype(np.float64)
    frame[HISTORY_COLUMNS[0]] = frame[HISTORY_COLUMNS[0]].astype(np.float64)
    return frame


@lru_cache(maxsize=4)
def _dataset_keys(db_url, key, count, last_id):
    from sqlalchemy.orm import Session

    from app.core.database import engine

    fields = Transaction.features_json
    with Session(engine()) as db:
        rows = db.execute(select(
            Transaction.id, Transaction.source_transaction_time, Transaction.amount,
            fields["card1"].as_string(), fields["addr1"].as_string(), fields["D1"].as_string(),
        ).where(Transaction.dataset_key == key).order_by(Transaction.id)).all()
    return _keys_frame(rows)


def history_for(db, dataset_key, before_id, card1_values=None):
    """Lịch sử cho các giao dịch có id >= before_id. card1_values: chỉ giữ thẻ cần dùng (nhanh hơn)."""
    import pandas as pd

    base = research_data.history_before_test()
    parts = [base]
    if dataset_key:
        count, last_id = dataset_bounds(db, dataset_key)
        if count:
            keys = _dataset_keys(str(db.get_bind().url), dataset_key, count, last_id)
            parts.append(keys.loc[keys["id"] < before_id, HISTORY_COLUMNS])
    if card1_values is not None:
        wanted = set(card1_values)
        parts = [part[part["card1"].isin(wanted)] for part in parts]
    return pd.concat(parts, ignore_index=True)
