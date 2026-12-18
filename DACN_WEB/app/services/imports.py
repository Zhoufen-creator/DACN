import csv
import hashlib
from io import TextIOWrapper
from math import isfinite

from app.core.config import settings
from app.core.errors import AppError
from app.integrations.ml import AMOUNT_FIELD, ID_FIELD, LABEL_FIELD, TIME_FIELD, categorical_columns
from app.models.registry import ModelVersion
from app.repositories.records import get_record
from app.repositories.transactions import insert_rows


MAX_BYTES = 256 * 1024 * 1024
MAX_COLUMNS = 600
REQUIRED_COLUMNS = (TIME_FIELD, AMOUNT_FIELD)
IGNORED_FEATURES = {TIME_FIELD, AMOUNT_FIELD, LABEL_FIELD, ID_FIELD}
BATCH = 1000


def import_csv(db, stream, name, digest, model_version_id=None, evaluation_only=True, validate=False):
    """CSV theo cột gốc của IEEE-CIS. Bắt buộc TransactionDT, TransactionAmt; isFraud (0/1) và TransactionID tùy chọn.
    Ô trống được bỏ qua (mô hình coi là thiếu). Cột chữ (email, thiết bị, ...) giữ nguyên dạng chữ."""
    model = get_record(db, ModelVersion, model_version_id) if model_version_id is not None else None
    key = hashlib.sha256((name + ":" + digest).encode("utf-8")).hexdigest()
    total = rejected = inserted = duplicates = 0
    errors = []
    rows = []

    def flush():
        if not rows:
            return 0
        count = insert_rows(db, rows)
        rows.clear()
        return count

    try:
        reader = csv.reader(TextIOWrapper(stream, encoding="utf-8-sig", newline=""), strict=True)
        header = next(reader, [])
        if (any(column not in header for column in REQUIRED_COLUMNS) or len(header) != len(set(header))
                or len(header) > MAX_COLUMNS or any(not h or len(h) > 100 or "\x00" in h for h in header)):
            raise AppError(422, "csv_header", "CSV cần cột TransactionDT, TransactionAmt và tên cột hợp lệ, duy nhất.")
        features = [h for h in header if h not in IGNORED_FEATURES]
        categorical = set()
        if model is not None:
            unknown = set(features) - set(model.feature_schema_json)
            if unknown:
                raise AppError(422, "csv_schema", f"Có cột mô hình không dùng: {', '.join(sorted(unknown)[:5])}.")
            try:
                categorical = categorical_columns(settings().artifact_root, model)
            except Exception as exc:
                raise AppError(503, "model_unavailable", "Không đọc được gói mô hình đã chọn.") from exc

        for number, row in enumerate(reader, 2):
            total += 1
            try:
                if len(row) != len(header):
                    raise ValueError("Sai số lượng cột.")
                cells = dict(zip(header, row))
                label = cells.get(LABEL_FIELD, "").strip()
                if label not in {"", "0", "1"}:
                    raise ValueError("Nhãn isFraud phải là 0, 1 hoặc để trống.")
                amount, time = float(cells[AMOUNT_FIELD]), float(cells[TIME_FIELD])
                if not (isfinite(amount) and isfinite(time)) or amount < 0 or time < 0:
                    raise ValueError("Số tiền và thời gian phải là số không âm.")
                values = {}
                for field in features:
                    text = cells[field].strip()
                    if not text:
                        continue
                    if field in categorical:
                        values[field] = text[:200]
                        continue
                    try:
                        number_value = float(text)
                    except ValueError:
                        values[field] = text[:200]
                        continue
                    if isfinite(number_value):
                        values[field] = number_value
                reference = cells.get(ID_FIELD, "").strip()
                item = {
                    "source_type": "CSV", "source_reference": f"TransactionID {reference}" if reference else f"{name}:{number}",
                    "amount": amount, "features_json": values, "source_transaction_time": time,
                    "ground_truth_class": int(label) if label else None,
                }
            except ValueError as exc:
                rejected += 1
                if len(errors) < 100:
                    errors.append({"row": number, "message": str(exc) if str(exc).endswith(".") else
                                   "Kiểm tra số tiền, thời gian và các ô số."})
                continue

            if not validate:
                rows.append({**item, "dataset_key": key, "dataset_name": name,
                             "evaluation_only": evaluation_only, "source_row": number})
                if len(rows) == BATCH:
                    inserted += flush()
        if not total:
            raise AppError(422, "csv_empty", "CSV chưa có dòng giao dịch.")
        if not validate:
            inserted += flush()
            duplicates = total - rejected - inserted
            db.commit()
    except (UnicodeError, csv.Error) as exc:
        raise AppError(422, "csv_format", "Tệp phải là CSV UTF-8 hợp lệ.") from exc
    return {"dataset_key": key, "total": total, "valid": total - rejected, "inserted": inserted,
            "duplicates": duplicates, "rejected": rejected, "errors": errors, "validation_only": validate}
