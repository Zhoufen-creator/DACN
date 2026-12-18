"""Xuất tập Test (20% cuối theo thời gian) ra CSV riêng để chạy thử trên Web.

Tạo trong dataset/IEEE/demo/ (thư mục dataset/ không đưa lên git):
- ieee_test.csv: toàn bộ tập Test, cột gốc của Kaggle (TransactionID, isFraud, TransactionDT, TransactionAmt, ...).
- ieee_test_mau_2000.csv: 2.000 giao dịch đầu của tập Test, để thử tải tệp lên.
- lich_su_truoc_test.csv: các giao dịch train + validation, chỉ 5 cột cần cho đặc trưng lịch sử thẻ
  (TransactionDT, TransactionAmt, card1, addr1, D1). Không có nhãn.
Tách giống hệt pipeline: load_raw (sắp theo thời gian) rồi split_time_idx 60/20/20.
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from module.IEEE.ieee_pipeline import AMOUNT_COL, HISTORY_KEYS, TARGET, TIME_COL, load_raw, split_time_idx  # noqa: E402

OUT = ROOT / "dataset" / "IEEE" / "demo"
OUT.mkdir(parents=True, exist_ok=True)
t0 = time.perf_counter()
raw = load_raw(ROOT / "dataset" / "IEEE")
tr, va, te = split_time_idx(len(raw))
test = raw.iloc[te]
print(f"Đọc xong {len(raw):,} dòng trong {time.perf_counter() - t0:.0f}s. Test: {len(test):,} dòng, "
      f"{int(test[TARGET].sum()):,} gian lận, TransactionDT {int(test[TIME_COL].min())} → {int(test[TIME_COL].max())}")
test.to_csv(OUT / "ieee_test.csv", index=False)
test.iloc[:2000].to_csv(OUT / "ieee_test_mau_2000.csv", index=False)
hist = raw.iloc[np.concatenate([tr, va])][[TIME_COL, AMOUNT_COL, *HISTORY_KEYS]]
hist.to_csv(OUT / "lich_su_truoc_test.csv", index=False)
for f in sorted(OUT.glob("*.csv")):
    print(f"{f.name}: {f.stat().st_size / 1e6:.1f} MB")
print(f"Xong sau {time.perf_counter() - t0:.0f}s")
