# Tiến độ dự án HeatWatch

Cập nhật: 03/12/2026 (tối). Dựa trên mã nguồn hiện tại và cấu hình `backend/.env` trên máy phát triển.

## ✅ Đã làm được

### Thiết bị ESP32 (`firmware/`)
- [x] Đo nhiệt độ, độ ẩm bằng SHT31; tính chỉ số nóng bức (HI) ngay trên mạch.
- [x] Màn OLED hiển thị số đo và trạng thái GPS.
- [x] Gửi dữ liệu qua 4G A7680C bằng MQTT (lệnh AT), chu kỳ 10 giây, không cần WiFi.
- [x] Lấy vị trí bằng GPS ATGM336H; vẫn tương thích vị trí ước lượng qua mạng 4G (LBS).
- [x] Đọc cảm biến UV, mưa, bụi; gửi kèm trạng thái từng linh kiện (khối `hw`).
- [x] Thiết kế hộp in 3D (`firmware/enclosure/`).

### Máy chủ Flask + MySQL (`backend/`)
- [x] Nhận MQTT, lưu MySQL, tự tạo bảng và tự thêm cột còn thiếu.
- [x] API: thiết bị, số đo mới nhất, lịch sử, cảnh báo, kiểm tra máy chủ.
- [x] Đẩy cảnh báo trực tiếp xuống web và app (Server-Sent Events).
- [x] Dự báo 5 giờ bằng LSTM. Mô hình đã huấn luyện bằng CSV thật: MAE 1,90 °C, RMSE 2,52 °C, R² 0,61 (30/11/2026).
- [x] Script tự huấn luyện lại mô hình định kỳ (`ml/auto_finetune.py`).
- [x] Thời tiết, UV, bụi PM2.5 từ Open-Meteo; cảnh báo sức khỏe chung cho mọi người.
- [x] Tìm đường xe máy tránh nóng và mưa: tuyến lấy từ Valhalla; nhiệt lấy từ ESP32, rồi LSTM, rồi Open-Meteo; có xếp hạng tuyến.
- [x] Đăng nhập quản trị: có CSRF, chặn sau 10 lần sai, phiên 8 giờ.
- [x] Tự nạp `backend/.env` khi khởi động (`backend/env_file.py`).
- [x] 96 test backend đều qua.

### Website (`/` và `/admin`)
- [x] Trang công khai: bản đồ vệ tinh (giữ nhãn Hoàng Sa, Trường Sa), danh sách trạm, chi tiết trạm, tình trạng phần cứng.
- [x] Lịch sử có lọc, biểu đồ, xuất CSV.
- [x] Dự báo 5 giờ kèm chỉ số đánh giá mô hình.
- [x] Danh sách cảnh báo cập nhật trực tiếp.
- [x] Trang quản trị: thêm, sửa, tạm ngưng, bật lại thiết bị.

### App Flutter (`lib/`)
- [x] 4 tab: Thời tiết, Bản đồ, Cảnh báo, Cài đặt. Tự làm mới mỗi 15 giây và nhận cảnh báo trực tiếp.
- [x] Chi tiết trạm: lịch sử 24 giờ / 7 ngày, dự báo.
- [x] Định vị người dùng, tìm địa chỉ, lưu địa điểm gần đây.
- [x] Tìm đường tránh nóng/mưa, tô màu từng đoạn.
- [x] Thẻ "Môi trường & Cảnh báo sức khỏe".
- [x] Giao diện sáng/tối, tiếng Việt/tiếng Anh, đổi địa chỉ máy chủ ngay trong app.
- [x] APK release: `build/app/outputs/flutter-apk/app-release.apk`, build lúc 19:46 ngày 03/12/2026. Bản này chưa có các sửa đổi app của buổi tối.

### Đã làm ngày 03/12/2026
- [x] Cảnh báo UV áp dụng chung cho mọi người, không còn theo tuổi.
- [x] Xóa tuổi / năm sinh.
- [x] Xóa đăng nhập, đăng ký, quên mật khẩu (OTP Gmail) của người dùng app. Chỉ giữ đăng nhập quản trị `/admin`.
- [x] Script 8 trạm ảo quanh trung tâm TP.HCM để thử chỉ đường: `python tool/virtual_devices.py`. Dùng `--off` để ẩn, `--purge` để xóa hẳn. Script cũng gửi UV, mưa, bụi giả lập.
- [x] **Website đã có tìm đường** (khung "Tìm đường tránh nóng/mưa" dưới bản đồ, `public.html`). Đã thử với trạm ảo: ra 2 tuyến, 100 % đoạn đường dùng nhiệt từ ESP32, giao diện tối hiển thị đúng.
- [x] **Số đo UV, mưa, bụi của ESP32 đã được dùng thật:**
  - Lưu vào `sensor_logs` qua 3 cột mới `uv_index`, `rain_detected`, `dust_ug_m3`; MySQL tự thêm cột khi khởi động.
  - Linh kiện báo lỗi (`hw.*.ok = false`) thì không lưu số đo của nó.
  - Lịch sử web, trang quản trị và file CSV có thêm cột UV, Mưa, Bụi.
  - `/api/environment` ưu tiên UV và mưa của trạm ESP32 gần nhất: trạm trong bán kính 2 km, số đo không quá 10 phút. Không có trạm thì dùng Open-Meteo, và kết quả trả về ghi rõ nguồn.
  - App: chi tiết trạm có ô UV / Mưa / Bụi tại trạm. Thẻ Thời tiết ghi "UV tại trạm", "Mưa tại trạm" khi dùng số đo ESP32.
- [x] Bật bù dữ liệu thiếu cho dự báo (`FORECAST_IMPUTATION=1` trong `backend/.env`).
- [x] Khôi phục tìm kiếm trạm theo tên/mã và lọc (tất cả / online / cảnh báo) trong tab Bản đồ của app. Đây là yêu cầu của đề tài, bị mất khi bỏ tab Điểm đo.
- [x] Sửa tài liệu: `README.md` (mô hình huấn luyện bằng CSV thật, mô tả tìm đường trên web, các tab app), `firmware/README.md` (sơ đồ chân GPIO32/33 cùng UV, mưa, bụi), `HUONG_DAN_CHAY.md` (dùng `app-release.apk`, thêm phần trạm ảo).
- [x] Dọn code: bỏ `_stationList` thừa, bỏ chú thích cũ về ảnh đại diện trong `admin_auth.py`, bỏ phần SMTP/APP_ADMIN trong `.env.example`.
- [x] Tạo `CLAUDE.md`: mỗi phiên làm việc đọc file này trước rồi làm tiếp.

## ❌ Chưa làm được / chưa xong

### Chức năng
- [ ] **Cảm biến bụi mới dùng thông số danh định, chưa hiệu chuẩn.** Cần đo song song với máy đo chuẩn rồi chỉnh hệ số trong firmware. Cách làm có trong `firmware/README.md`.
- [ ] **Chưa có cảnh báo Telegram/Zalo.** Code có sẵn; cần thêm `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` hoặc `ZALO_WEBHOOK_URL` vào `backend/.env`. Người dùng tự thêm vì đây là mã bí mật.
- [ ] **Mô hình LSTM mới ở mức khá (R² 0,61).** Cần thêm dữ liệu đo thật rồi huấn luyện lại.
- [ ] **Mới có 1 thiết bị thật (`ESP32_01`).** `DEVICE_ID` và `MQTT_CLIENT_ID` đang viết cứng trong firmware.
- [ ] **Chưa build iOS** (cần máy Mac có Xcode).

### Bảo mật và triển khai
- [ ] **MQTT dùng broker công cộng không mật khẩu** (`broker.emqx.io`); ai biết topic cũng gửi được dữ liệu giả.
- [ ] **Chưa có HTTPS;** `SESSION_COOKIE_SECURE` chưa bật.
- [ ] **Chưa triển khai lên máy chủ thật;** đang chạy `python backend/app.py` trên máy cá nhân.

### Việc dang dở trên máy
- [ ] **Chưa commit** các thay đổi ngày 03/12/2026.
- [ ] **Khởi động lại Flask** (cổng 5000) để chạy code backend mới: cột UV/mưa/bụi, tìm đường trên web, bù dữ liệu dự báo.
- [ ] **Build lại APK** để app trên điện thoại có tìm kiếm trạm và ô UV/mưa/bụi tại trạm. Chạy `tool/check_flutter.ps1`.
- [ ] **`flutter test` đang crash** vì công cụ Flutter lỗi khi tạo thư mục build (`W:\`); chưa chạy được test giao diện. `flutter analyze` không báo lỗi.
- [ ] Bảng `app_users`, `app_sessions` và cột `birth_year` vẫn còn trong MySQL dù code không dùng nữa. Phải hỏi người dùng trước khi xóa.
- [ ] Biến `SMTP_*` trong `backend/.env` không còn dùng, có thể xóa. Người dùng tự xóa.

## Thứ tự ưu tiên đề xuất
1. Khởi động lại Flask, chạy `python tool/virtual_devices.py` để thử tìm đường trên web.
2. Commit để giữ lại công việc.
3. Build lại APK.
4. Thêm Telegram/Zalo (người dùng tự điền mã).
5. Hiệu chuẩn cảm biến bụi; thu thêm dữ liệu thật rồi huấn luyện lại LSTM.
6. Bảo mật và triển khai: broker MQTT có mật khẩu, HTTPS, máy chủ thật.
