.\venv\Scripts\python.exe -m pytest tests -q
.\venv\Scripts\python.exe scripts\test_postgres_concurrency.py
venv\Scripts\activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd C:\Users\Nigga\smart-parking-backend

## Chạy bằng Docker trên máy

- Mở Docker Desktop và chạy PostgreSQL hiện có trên máy.
- Đặt hai thư mục `smart-parking-backend` và `smart-parking-frontend` cạnh nhau.
- File `.env` của backend cần có `DB_USER`, `DB_PASSWORD`, `DB_PORT`, `DB_NAME` và `SECRET_KEY`. Docker dùng `host.docker.internal` thay cho `DB_HOST` và bỏ qua `DATABASE_URL`; không đưa `.env` vào image.
- PostgreSQL phải cho phép kết nối từ Docker Desktop. Cấu hình này không tạo hoặc chuyển dữ liệu sang PostgreSQL khác.

Trong thư mục backend:

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f
```

Mở http://localhost:8080. Dừng bằng `docker compose down`; chạy lại bằng `docker compose up -d`. Các container tự khởi động lại theo chính sách `unless-stopped` khi Docker Desktop chạy. Sau khi sửa mã nguồn, chạy lại lệnh có `--build`.

Backend vẫn thực hiện các thao tác khởi động hiện có, gồm tạo bảng khi `AUTO_CREATE_TABLES=true`, bổ sung một số cột nếu thiếu, điều chỉnh sequence PostgreSQL và tạo tài khoản mặc định nếu chưa có. Tiến trình xử lý đơn quá hạn cũng hoạt động khi backend chạy.
