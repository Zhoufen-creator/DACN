import csv
import hashlib
from io import TextIOWrapper

from app.core.errors import AppError
from app.integrations.ml import FEATURES, MODELS
from app.models.registry import ModelVersion
from app.repositories.records import get_record
from app.repositories.transactions import insert_rows
from app.schemas.transactions import TransactionIn


MAX_BYTES = 16 * 1024 * 1024
REQUIRED_COLUMN = "Amount"
IGNORED_FEATURES = {"Amount", "Time", "Class", "ground_truth_class", "TransactionId"}


def import_csv(db, stream, name, digest, model_version_id=None, evaluation_only=True, validate=False):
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
        if (REQUIRED_COLUMN not in header or len(header) != len(set(header)) or len(header) > 260
                or any(not h or len(h) > 100 or "\x00" in h for h in header)
                or {"Class", "ground_truth_class"}.issubset(header)):
            raise AppError(422, "csv_header", "CSV cần cột Amount và tên cột hợp lệ, duy nhất.")
        features = sorted(set(header) - IGNORED_FEATURES)
        if model is not None:
            provided, required = set(features) | {"Amount"}, set(model.feature_schema_json)
            valid = required <= provided <= set(FEATURES) if model.name in MODELS else provided == required
            if not valid:
                raise AppError(422, "csv_schema", "Các cột đặc trưng chưa khớp phiên bản mô hình đã chọn.")

        for number, row in enumerate(reader, 2):
            total += 1
            try:
                if len(row) != len(header):
                    raise ValueError("Sai số lượng cột.")
                cells = dict(zip(header, row))
                label = cells.get("Class", cells.get("ground_truth_class", "")).strip()
                if label not in {"", "0", "1"}:
                    raise ValueError("Nhãn phải là 0, 1 hoặc để trống.")
                reference = cells.get("TransactionId") or f"{name}:{number}"
                item = TransactionIn(
                    source_type="CSV", source_reference=reference, amount=float(cells["Amount"]),
                    features_json={field: float(cells[field]) for field in features},
                    source_transaction_time=float(cells["Time"]) if cells.get("Time", "").strip() else None,
                    ground_truth_class=int(label) if label else None,
                )
            except ValueError as exc:
                rejected += 1
                if len(errors) < 100:
                    message = "Kiểm tra kiểu, số hữu hạn, số tiền, thời gian và ô trống."
                    if type(exc) is ValueError and str(exc) in ("Sai số lượng cột.", "Nhãn phải là 0, 1 hoặc để trống."):
                        message = str(exc)
                    errors.append({"row": number, "message": message})
                continue

            if not validate:
                rows.append({**item.model_dump(), "dataset_key": key, "dataset_name": name,
                             "evaluation_only": evaluation_only, "source_row": number})
                if len(rows) == 100:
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
