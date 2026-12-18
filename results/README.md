# Kết quả

Mỗi notebook ghi kết quả vào thư mục mang tên của nó: `src/<bộ dữ liệu>/<nhóm>/<tên>.ipynb` → `results/<bộ dữ liệu>/<tên>/`.

## IEEE-CIS (pipeline chính)

Thứ tự chạy: prepare → xgboost → ae_train → lr_train → eval. Các notebook còn lại là phân tích phụ.

| Thư mục | Notebook | Nội dung |
|---|---|---|
| `IEEE/prepare/` | `src/IEEE/prepare/prepare.ipynb` | Chia dữ liệu theo thời gian 60/20/20, số dòng và số gian lận từng phần. |
| `IEEE/xgboost/` | `src/IEEE/train/xgboost.ipynb` | XGBoost (có và không có đặc trưng lịch sử thẻ), hiệu chuẩn Platt. |
| `IEEE/ae_train/` | `src/IEEE/train/ae_train.ipynb` | Autoencoder train trên giao dịch hợp lệ. |
| `IEEE/lr_train/` | `src/IEEE/train/lr_train.ipynb` | Hồi quy logistic gộp XGBoost + Autoencoder (Hybrid v2). |
| `IEEE/eval/` | `src/IEEE/eval/eval.ipynb` | **Kết quả chính trên tập Test**: PR-AUC, chính sách 3 mức theo chi phí Thấp / Vừa / Cao, so sánh có khoảng tin cậy, kiểm tra theo cụm. |
| `IEEE/review_cost/` | `src/IEEE/eval/review_cost.ipynb` | Phân tích chi phí 3 mức theo số liệu thực tế trên tập validation. |
| `IEEE/feature_test/` | `src/IEEE/train/feature_test.ipynb` | Thử thêm đặc trưng trên validation. |
| `IEEE/ae_complement/` | `src/IEEE/eval/ae_complement.ipynb` | Autoencoder có bổ sung thông tin cho XGBoost không. |

## ULB (giai đoạn đầu)

| Thư mục | Notebook |
|---|---|
| `ULB/tuning_hyperparameters/` | `src/ULB/train/tuning_hyperparameters.ipynb` |
| `ULB/xgboost/` | `src/ULB/train/xgboost.ipynb` |
| `ULB/random_forest/` | `src/ULB/train/random_forest.ipynb` |
| `ULB/isolation_forest/` | `src/ULB/train/isolation_forest.ipynb` |
| `ULB/ae_train/` | `src/ULB/train/ae_train.ipynb` |
| `ULB/lr_train/` | `src/ULB/train/lr_train.ipynb` |
| `ULB/ae_variants/` | `src/ULB/eval/ae_variants.ipynb` |
| `ULB/cost_aware_decision/` | `src/ULB/eval/cost_aware_decision.ipynb` |
| `ULB/cost_sensitivity/` | `src/ULB/eval/cost_sensitivity.ipynb` |
