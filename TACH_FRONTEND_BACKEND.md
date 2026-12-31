# Tách Frontend & Backend 24/24 cho HeatWatch

Hệ thống đã được tách sạch thành 2 phần độc lập để **Backend chạy 24/24 trên server** (nhận MQTT từ ESP32, dự báo LSTM, đẩy cảnh báo Telegram, trả API) và **Frontend gọi từ bất kỳ đâu** (Web tĩnh + App Android/Flutter Web).

---

## 1. Cấu trúc sau khi tách

| Thành phần | Thư mục | Vai trò |
|---|---|---|
| **Backend 24/24** | `backend/` | Flask API, MQTT (`paho-mqtt`), LSTM (`.keras`), MySQL, Bot Telegram, Trợ lý Gemini. Điểm vào sản xuất: `backend/wsgi.py`. |
| **Web Frontend tĩnh** | `frontend/` | Trang công khai (`index.html`), trang quản trị (`admin.html`, `admin_login.html`), chỉ chứa HTML/CSS/JS tĩnh. Đổi URL backend tại 1 chỗ duy nhất: `frontend/config.js`. |
| **Flutter App (Android + Web)** | `lib/` | Dùng `--dart-define=API_BASE_URL=https://...` (build 1 lệnh bằng `BUILD_PROD_APK.bat` hoặc `BUILD_PROD_WEB.bat`). |

---

## 2. Chạy Backend 24/24 (Linux VPS / Railway / Render / Fly.io)

### Biến môi trường cần đặt trên server (`.env` hoặc Dashboard của cloud)
```env
DB_HOST=<host-mysql>
DB_PORT=3306
DB_NAME=iot_db
DB_USER=<user-mysql>
DB_PASSWORD=<mat-khau-mysql>

# Liệt kê domain của Frontend tĩnh (không dùng * nếu cần đăng nhập Admin từ domain khác)
CORS_ORIGINS=https://heatwatch.vercel.app,https://heatwatch-web.pages.dev

# Bắt buộc khi chạy sau Nginx / Cloudflare / Railway / Render bằng HTTPS
TRUST_PROXY=1
SESSION_COOKIE_SECURE=1
SESSION_COOKIE_SAMESITE=None

# Admin + Gemini + Telegram (lấy từ máy local)
ADMIN_USER=admin
ADMIN_PASSWORD_HASH=<hash-tu-manage_admin.py>
SECRET_KEY=<chuoi-ngau-nhien-64-ky-tu>
GEMINI_API_KEY=<key>
TELEGRAM_BOT_TOKEN=<token>
TELEGRAM_BOT_USERNAME=<username>
```

### Lệnh chạy 24/24 (QUAN TRỌNG: luôn dùng `--workers 1` để không chạy trùng MQTT và Bot Telegram)
```bash
pip install -r backend/requirements.txt gunicorn
gunicorn --workers 1 --threads 8 --bind 0.0.0.0:5000 backend.wsgi:app
```
> Trên Linux VPS, đặt lệnh trên vào `systemd` (với `Restart=always`) để tự khởi động lại 24/24 khi máy chủ reboot.

---

## 3. Deploy Web Frontend tĩnh (`frontend/`)

1. Mở `frontend/config.js` và đổi `DEFAULT_API_BASE` thành domain HTTPS của Backend 24/24:
   ```js
   var DEFAULT_API_BASE = "https://api.your-domain.com";
   ```
2. Đưa nguyên thư mục `frontend/` lên **Vercel**, **Cloudflare Pages**, hoặc **Netlify** (không cần bước build).
3. Kiểm tra nhanh ở máy local:
   ```powershell
   cd he_thong_nong_buc\frontend
   python -m http.server 8081
   ```
   Mở `http://127.0.0.1:8081/index.html?api=http://127.0.0.1:5000` (hoặc `admin_login.html`).
4. Sau này nếu sửa giao diện trong `backend/templates/` hoặc `backend/static/`, chạy lại 1 lệnh để đồng bộ sang `frontend/`:
   ```powershell
   python tool/sync_frontend.py
   ```

---

## 4. Build Flutter App gọi thẳng Backend 24/24

- **Android APK (chạy mọi nơi qua 4G/5G/Wi-Fi):**
  ```powershell
  BUILD_PROD_APK.bat https://api.your-domain.com
  ```
- **Flutter Web (upload thư mục `build/web` lên Vercel / Cloudflare Pages):**
  ```powershell
  BUILD_PROD_WEB.bat https://api.your-domain.com
  ```
  (Bản Flutter Web còn hỗ trợ đổi nhanh server bằng query `?api=https://api.your-domain.com`.)
