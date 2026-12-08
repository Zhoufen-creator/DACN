# DACN_WEB

## Công nghệ sử dụng

| Công nghệ | Dùng để làm gì |
| --- | --- |
| React, React Router, TypeScript | Xây dựng giao diện, điều hướng theo vai trò và kiểm tra kiểu dữ liệu giữa giao diện với API. |
| Vite, Tailwind CSS, Lucide | Build giao diện và dùng chung kiểu hiển thị, biểu tượng. |
| FastAPI, Pydantic, Uvicorn | Chạy API Python, kiểm tra dữ liệu đầu vào và tạo tài liệu API tự động. |
| PostgreSQL, psycopg, SQLAlchemy, Alembic | Lưu giao dịch và lịch sử xử lý. Kết nối, truy vấn và nâng cấp cấu trúc cơ sở dữ liệu. |
| PyJWT, Argon2id, RBAC | Xác thực bằng token, băm mật khẩu và giới hạn thao tác theo vai trò. |
| pandas, NumPy, Joblib, scikit-learn, XGBoost | Tái hiện `split_time` và chạy các trọng số đã huấn luyện. Random Forest và XGBoost xuất xác suất thô. Isolation Forest xuất điểm bất thường. |
| Ngưỡng F1, Platt, chi phí kỳ vọng | Dùng ngưỡng validation từ artifact để phân loại. Với mô hình có Platt, chính sách A/B/C dùng xác suất đã hiệu chỉnh để tính chi phí và xếp hạng lượt Review. |
| Docker Compose | Build giao diện và chạy API, migration, PostgreSQL cùng nhau. |

## Cài đặt và chạy

Clone repository Web rồi sao chép cấu hình mẫu.

```powershell
git clone URL_REPOSITORY_WEB DACN_WEB
cd DACN_WEB
Copy-Item .env.example .env
```

Trong `.env`, đặt hai giá trị riêng cho `POSTGRES_PASSWORD` (ít nhất 16 ký tự) và `JWT_SECRET` (ít nhất 32 ký tự). Để chạy demo cục bộ, điền `APP_ENV=demo`, `COMPOSE_PROJECT_NAME=dacn-web-demo`, `DEMO_ADMIN_PASSWORD=Admin@123` và `DEMO_ANALYST_PASSWORD=Analyst@123`. Đăng nhập bằng `admin` hoặc `analyst` với mật khẩu tương ứng. Khi chạy production, để trống hai mật khẩu demo và đặt `BOOTSTRAP_ADMIN_USERNAME`, `BOOTSTRAP_ADMIN_PASSWORD` (ít nhất 12 ký tự).

**Docker Compose v2.** Chạy `docker compose up -d --build`. Compose tự chạy migration trước khi mở Web.

**Chạy trực tiếp.** Cài Python 3.11, Node.js 22+ và PostgreSQL 16. Tạo user và database riêng trong PostgreSQL, rồi điền `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_DB` và mật khẩu tương ứng trong `.env`.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m alembic upgrade head
cd frontend
npm ci
npm run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

**Bàn giao dữ liệu và trọng số nghiên cứu.** Đặt bản sao DACN bên cạnh DACN_WEB hoặc cấu hình đường dẫn đến bản bàn giao. Khi chạy trực tiếp với cấu hình mặc định, Web tìm `../DACN/dataset/creditcard.csv` trước, rồi tìm `../dataset/creditcard.csv` cạnh hai dự án. Có thể chỉ định tệp cần đọc bằng `DACN_DATASET_PATH`.

Adapter hiện tại đọc `results/random_forest.joblib`, `results/xgboost.joblib` và `results/isolation_forest.joblib` từ thư mục trọng số theo từng mô hình sử dụng. Khi chạy trực tiếp, đặt `ML_ARTIFACT_ROOT` tới thư mục chứa `results` nếu trọng số được lưu riêng, ví dụ `./artifacts/<phiên-bản>`. Nếu để trống, Web dùng `DACN_ROOT`. Các notebook xuất gói Joblib chứa `model`, `threshold` và `features`. Nếu nhóm bàn giao XGBoost ở dạng `.json` hoặc `.ubj` từ `save_model`, cần bộ nạp tương ứng và dữ liệu kèm theo về ngưỡng, thứ tự đặc trưng và Platt nếu có. Nếu nhóm lưu riêng biến thể chọn đặc trưng, có thể bàn giao thêm `results/isolation_forest_selected.joblib` với đúng thứ tự đặc trưng mà biến thể đó dùng. `results/*_metrics.json` trong `DACN_ROOT` chứa chỉ số nghiên cứu đã lưu để trình bày.

Tạo `ml-manifest.json` trong DACN_WEB từ phiên bản và SHA-256 do nhóm nghiên cứu xác nhận. Điền một mục cho mỗi artifact đã bàn giao. Ví dụ cấu hình một mô hình có xác suất hiệu chỉnh dùng hệ số từ lần chạy nghiên cứu đã xác nhận.

```json
{
  "xgboost": {
    "version": "research-1",
    "sha256": "SHA256_CUA_XGBOOST_JOBLIB",
    "platt_report_sha256": "SHA256_CUA_COST_AWARE_METRICS_JSON",
    "time_split_dataset_sha256": "SHA256_CUA_CREDITCARD_CSV"
  }
}
```

- Thay các giá trị mẫu bằng SHA-256 viết thường. Chỉ dùng `platt_report_sha256` khi nhóm xác nhận `results/cost_aware_metrics.json` chứa hệ số đi cùng đúng trọng số. Nếu nhóm bàn giao bộ Platt gốc riêng, dùng `calibrator_sha256` cho `results/<model>_platt.joblib`. Hai cách đều áp dụng Platt một lần lên logit của xác suất thô. Bỏ trường Platt với Isolation Forest.
- Đặt `DACN_DATASET_SHA256` bằng SHA-256 của CSV đã xác minh. Chỉ khai báo `time_split_dataset_sha256` sau khi nhóm xác nhận nguồn gốc trọng số và xác nhận Test của lần chia đó được giữ riêng khi huấn luyện, hiệu chỉnh, chọn ngưỡng và chọn mô hình. Replay kiểm tra kích thước và số gian lận của ba tập theo báo cáo.
- **Docker.** Đặt `DACN_HOST_PATH` trỏ đến DACN, `INSTALL_ML=1` và chạy `docker compose -f compose.yaml -f compose.models.yaml up -d --build`. Docker gắn DACN ở chế độ chỉ đọc. Có thể dùng `ML_MANIFEST_HOST_PATH` cho vị trí khác của manifest. Để trình bày các báo cáo đã lưu khi trọng số chưa bàn giao, đặt nội dung manifest là `{}`.
- **Trực tiếp.** Đặt `DACN_ROOT` trỏ đến DACN và `ML_MANIFEST_PATH=./ml-manifest.json`. Nếu CSV nằm ở nơi khác, đặt `DACN_DATASET_PATH` đến bản gốc đã xác minh. Cài ML bằng `.\.venv\Scripts\python.exe -m pip install ".[ml]"` rồi khởi động lại Uvicorn.

Mở [DACN_WEB](http://127.0.0.1:8000/). Backend tự kiểm tra và kích hoạt các mục hợp lệ trong manifest khi khởi động. Đăng nhập `admin` để phát lại tập Test, chạy CSV UTF-8 hoặc thử thay đổi Amount và kịch bản. Mở **So sánh mô hình** để đối chiếu kết quả rồi bấm **Mở đáp án thực tế**. Đăng nhập `analyst` để tiếp nhận và xử lý các giao dịch do mô hình chính đề xuất kiểm tra. Khi thiếu trọng số hoặc CSV gốc, giao diện hiển thị trạng thái bàn giao và vẫn đọc được các báo cáo nghiên cứu có sẵn.
