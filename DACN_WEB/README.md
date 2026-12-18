# DACN_WEB

Web trình diễn hệ thống phát hiện gian lận thẻ của DACN. Mỗi giao dịch được mô hình chấm xác suất gian lận, rồi hệ thống chọn **Duyệt**, **Cần kiểm tra** hoặc **Chặn** theo chi phí kỳ vọng. Giao dịch cần kiểm tra được chuyển cho nhân viên xử lý.

## Công nghệ sử dụng

| Công nghệ | Dùng để làm gì |
| --- | --- |
| React, React Router, TypeScript | Xây dựng giao diện, điều hướng theo vai trò và kiểm tra kiểu dữ liệu giữa giao diện với API. |
| Vite, Tailwind CSS, Lucide | Build giao diện và dùng chung kiểu hiển thị, biểu tượng. |
| FastAPI, Pydantic, Uvicorn | Chạy API Python, kiểm tra dữ liệu đầu vào và tạo tài liệu API tự động. |
| PostgreSQL, psycopg, SQLAlchemy, Alembic | Lưu giao dịch và lịch sử xử lý. Kết nối, truy vấn và nâng cấp cấu trúc cơ sở dữ liệu. |
| PyJWT, Argon2id, RBAC | Xác thực bằng token, băm mật khẩu và giới hạn thao tác theo vai trò. |
| pandas, NumPy, SciPy, Joblib, scikit-learn, XGBoost | Chạy gói mô hình đã huấn luyện của DACN (`models/IEEE/ieee_package.joblib`). Web gọi thẳng `module/IEEE/ieee_pipeline.py` của DACN nên cách tính đặc trưng giống hệt notebook. |
| Chi phí kỳ vọng (mức Thấp / Vừa / Cao, mặc định Vừa) | Chọn hành động có chi phí thấp nhất cho từng giao dịch, dùng xác suất đã hiệu chỉnh và số tiền. Kiểm tra = 36,92 USD/giờ × 5,6 / 10 / 15 phút; chặn nhầm = 33% × (số tiền + 27% × 299 USD). |
| Docker Compose | Build giao diện và chạy API, migration, PostgreSQL cùng nhau. |

## Dữ liệu và mô hình cần có trong DACN

Đặt bản sao DACN bên cạnh DACN_WEB (hoặc trỏ `DACN_ROOT` / `DACN_HOST_PATH` tới nó). Web chỉ đọc các tệp sau:

| Tệp trong DACN | Tạo bởi |
| --- | --- |
| `module/IEEE/ieee_pipeline.py`, `module/ULB/fraud_scorer.py` | Mã nguồn của DACN. |
| `models/IEEE/ieee_package.joblib` | `src/IEEE/eval/eval.ipynb`. |
| `results/IEEE/eval/eval_metrics.json` | `src/IEEE/eval/eval.ipynb` (số liệu trên toàn tập Test để trình bày). |
| `dataset/IEEE/demo/ieee_test.csv` | `src/IEEE/demo/export_test_csv.py`: 20% giao dịch cuối theo thời gian (118.108 dòng, có nhãn `isFraud`). |
| `dataset/IEEE/demo/lich_su_truoc_test.csv` | Cùng script: giao dịch train + validation (5 cột) để tính lịch sử thẻ cho giao dịch Test. |
| `dataset/IEEE/demo/ieee_test_mau_2000.csv` | Cùng script: 2.000 giao dịch Test đầu tiên, dùng để thử chức năng tải CSV. |

## Cài đặt và chạy

Sao chép cấu hình mẫu.

```powershell
cd DACN_WEB
Copy-Item .env.example .env
```

Trong `.env`, đặt `POSTGRES_PASSWORD` (ít nhất 16 ký tự) và `JWT_SECRET` (ít nhất 32 ký tự). Để chạy demo cục bộ, điền `APP_ENV=demo`, `DEMO_ADMIN_PASSWORD=Admin@123` và `DEMO_ANALYST_PASSWORD=Analyst@123`. Đăng nhập bằng `admin` hoặc `analyst` với mật khẩu tương ứng. Khi chạy production, để trống hai mật khẩu demo và đặt `BOOTSTRAP_ADMIN_USERNAME`, `BOOTSTRAP_ADMIN_PASSWORD` (ít nhất 12 ký tự).

Tạo `ml-manifest.json` trong DACN_WEB với SHA-256 (viết thường) của gói mô hình và của tập Test:

```json
{
  "ieee": {
    "version": "ieee-1",
    "sha256": "SHA256_CUA_MODELS_IEEE_IEEE_PACKAGE_JOBLIB",
    "time_split_dataset_sha256": "SHA256_CUA_DATASET_IEEE_DEMO_IEEE_TEST_CSV"
  }
}
```

PowerShell: `(Get-FileHash ..\DACN\models\IEEE\ieee_package.joblib -Algorithm SHA256).Hash.ToLower()`. Đặt thêm `DACN_DATASET_SHA256` bằng SHA-256 của `ieee_test.csv`. Mỗi lần train lại gói mô hình, cập nhật `sha256` và đổi `version`.

**Docker Compose v2.** Đặt `DACN_HOST_PATH` trỏ đến DACN (ví dụ `D:/DACN`), `INSTALL_ML=1`, rồi chạy:

```powershell
docker compose -f compose.yaml -f compose.models.yaml up -d --build
```

Compose tự chạy migration trước khi mở Web và gắn DACN ở chế độ chỉ đọc.

**Chạy trực tiếp.** Cài Python 3.11, Node.js 22+ và PostgreSQL 16. Tạo user và database riêng trong PostgreSQL, điền `POSTGRES_*` trong `.env`, đặt `DACN_ROOT` trỏ đến DACN và `ML_MANIFEST_PATH=./ml-manifest.json`.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools
.\.venv\Scripts\python.exe -m pip install ".[ml]"
.\.venv\Scripts\python.exe -m alembic upgrade head
cd frontend
npm ci
npm run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

## Trình diễn

Mở [DACN_WEB](http://127.0.0.1:8000/). Backend tự kiểm tra SHA-256 và kích hoạt mô hình trong manifest khi khởi động.

1. Đăng nhập `admin`, mở **Chạy thử** → **Phát lại giao dịch**: chọn số giao dịch và tốc độ, bấm **Bắt đầu**. Giao dịch Test được đưa vào lần lượt theo thời gian.
2. Song song, đăng nhập `analyst` ở cửa sổ khác (cửa sổ ẩn danh): **Hàng đợi kiểm tra** nhận các giao dịch hệ thống đề xuất kiểm tra.
3. **Chạy thử** → **Tải tệp CSV**: chọn `dataset/IEEE/demo/ieee_test_mau_2000.csv` để chấm cả tệp.
4. **Chạy thử** → **Thử một giao dịch**: đổi số tiền hoặc mức chi phí và xem quyết định thay đổi.
5. **Kết quả đánh giá**: số liệu trên toàn tập Test; chọn một lần chạy rồi bấm **Đối chiếu với thực tế** để xem gian lận bắt được, kiểm tra nhầm, chặn nhầm và mức giảm chi phí.

Lịch sử thẻ của mỗi giao dịch được tính từ `lich_su_truoc_test.csv` cộng các giao dịch đứng trước nó trong cùng nguồn dữ liệu (thứ tự nhập), không dùng nhãn.
