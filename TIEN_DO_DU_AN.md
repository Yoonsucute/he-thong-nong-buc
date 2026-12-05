# Tiến độ dự án HeatWatch

Cập nhật: 05/12/2026. Bảng tổng hợp tích xanh/đỏ: [BAO_CAO_TINH_TRANG.md](BAO_CAO_TINH_TRANG.md). Dựa trên mã nguồn hiện tại và cấu hình `backend/.env` trên máy phát triển.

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
- [x] 108 test backend đều qua.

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
- [x] **8 trạm ảo `ESP32_11`..`ESP32_18` rải lộn xộn quanh trạm thật, cách 450 m – 1,2 km** (`backend/virtual_devices.py`):
  - Đi theo vị trí GPS của trạm thật. Khi trạm thật đang bật, nhiệt độ và độ ẩm bám theo trạm thật, lệch ±0,6 °C và ±2,5 %. Khi trạm thật tắt thì lấy Open-Meteo tại vị trí từng trạm, cache 10 phút. UV và mưa lấy của trạm thật nếu cảm biến hoạt động, không thì lấy Open-Meteo. Gửi bản tin giống firmware, đủ khối phần cứng.
  - Hiện trên app/web như trạm thật, kể cả cảnh báo trực tiếp. Không gửi Telegram/Zalo và không được dùng khi huấn luyện LSTM.
  - Chạy cùng Flask khi có `VIRTUAL_DEVICES=1` (đã bật trong `backend/.env`), hoặc chạy riêng bằng `python tool/virtual_devices.py`.
  - 8 trạm `VIRTUAL_01..08` đời đầu đã được ẩn, vẫn giữ lịch sử; `--purge` xóa hẳn.
  - 12 test trong `backend/test_virtual_devices.py`; tổng cộng 108 test backend đều qua.
  - [x] Kiểm thử nghiệm thu 03/12: 28 tình huống tự động (`backend/test_virtual_acceptance.py`) và 16 kiểm tra thật đều đạt, xem [KIEM_THU_THIET_BI_AO.md](KIEM_THU_THIET_BI_AO.md). Đã sửa 6 lỗi: trạm ảo nhảy khi có nhiều trạm thật; `.env` sai làm Flask không khởi động hoặc ghi MySQL liên tục; `VIRTUAL_AROUND` là trạm ảo; chạy trùng Flask và tool bị ghi trùng (giờ dùng khóa MySQL `GET_LOCK`); MySQL tắt thì log lặp lỗi. Tổng 136 test backend đều qua.
  - [ ] Người dùng tự nghiệm thu theo mục 6 của `KIEM_THU_THIET_BI_AO.md` (sau khi khởi động lại Flask).
- [x] **Website đã có tìm đường** (khung "Tìm đường tránh nóng/mưa" dưới bản đồ, `public.html`). Đã thử với trạm ảo: ra 2 tuyến, 100 % đoạn đường dùng nhiệt từ ESP32, giao diện tối hiển thị đúng.
- [x] **Số đo UV, mưa, bụi của ESP32 đã được dùng thật:**
  - Lưu vào `sensor_logs` qua 3 cột mới `uv_index`, `rain_detected`, `dust_ug_m3`; MySQL tự thêm cột khi khởi động.
  - Linh kiện báo lỗi (`hw.*.ok = false`) thì không lưu số đo của nó.
  - Lịch sử web, trang quản trị và file CSV có thêm cột UV, Mưa, Bụi.
  - `/api/environment` ưu tiên UV và mưa của trạm ESP32 gần nhất: trạm trong bán kính 2 km, số đo không quá 10 phút. Không có trạm thì dùng Open-Meteo, và kết quả trả về ghi rõ nguồn.
  - App: chi tiết trạm có ô UV / Mưa / Bụi tại trạm. Thẻ Thời tiết ghi "UV tại trạm", "Mưa tại trạm" khi dùng số đo ESP32.
- [x] Bật bù dữ liệu thiếu cho dự báo (`FORECAST_IMPUTATION=1` trong `backend/.env`).
- [x] Nhãn trạm trên bản đồ app chỉ còn mã thiết bị và nhiệt độ. Web công khai bỏ popup cảnh báo ở góc phải.
- [x] Vùng nhiệt trên bản đồ (web và app) không còn chồng lên nhau. Bán kính mỗi vùng tối đa 450 m nhưng không quá nửa khoảng cách tới trạm gần nhất, nên mỗi chỗ chỉ mang màu của trạm gần nó nhất. Điểm đang xem thời tiết Open-Meteo chỉ vẽ vòng nét đứt, không tô màu đè lên.
- [x] Bỏ hẳn thanh/popup cảnh báo nổi ở cả app (SnackBar "△ Cảnh báo nóng · …  Xem") và web (trang công khai lẫn trang quản trị); cảnh báo chỉ hiện trong tab/mục Cảnh báo và số trên chuông. Tiếng bíp và thông báo trình duyệt trên web (chỉ khi người dùng bật) tối đa 10 phút một lần; mức cảnh báo tăng lên thì báo ngay.
- [x] Tab Cài đặt trong app bỏ tiêu đề "Cài đặt & Tài khoản" và dòng mô tả.
- [x] Trang quản trị, mục Lịch sử & CSV: có ô chọn thiết bị. Mặc định chọn thiết bị thật (không phải trạm ảo); `/api/devices` có thêm cờ `is_virtual`.
- [x] Khôi phục tìm kiếm trạm theo tên/mã và lọc (tất cả / online / cảnh báo) trong tab Bản đồ của app. Đây là yêu cầu của đề tài, bị mất khi bỏ tab Điểm đo.
- [x] Sửa tài liệu: `README.md` (mô hình huấn luyện bằng CSV thật, mô tả tìm đường trên web, các tab app), `firmware/README.md` (sơ đồ chân GPIO32/33 cùng UV, mưa, bụi), `HUONG_DAN_CHAY.md` (dùng `app-release.apk`, thêm phần trạm ảo).
- [x] Dọn code: bỏ `_stationList` thừa, bỏ chú thích cũ về ảnh đại diện trong `admin_auth.py`, bỏ phần SMTP/APP_ADMIN trong `.env.example`.
- [x] Tạo `CLAUDE.md`: mỗi phiên làm việc đọc file này trước rồi làm tiếp.

## ❌ Chưa làm được / chưa xong

### Chức năng
- [x] Cảm biến UV của `ESP32_01` không còn báo lỗi (`hw.uv.ok = true`, kiểm tra 05/12).
- [ ] **Số đo UV có vẻ thấp:** 11:24 ngày 05/12 trạm báo UV 1,4, Open-Meteo cùng nơi báo 7,3. Kiểm tra bóng che và hệ số quy đổi mV → UV.
- [ ] **Cảm biến bụi mới dùng thông số danh định, chưa hiệu chuẩn** (05/12: Vo 0,237 V nên luôn ra 0 µg/m³, Open-Meteo báo PM2.5 25,3). Cần đo song song với máy đo chuẩn rồi chỉnh hệ số trong firmware. Cách làm có trong `firmware/README.md`.
- [ ] **Chưa có cảnh báo Telegram/Zalo.** Code có sẵn; cần thêm `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` hoặc `ZALO_WEBHOOK_URL` vào `backend/.env`. Người dùng tự thêm vì đây là mã bí mật.
- [ ] **Mô hình LSTM mới ở mức khá (R² 0,61).** Cần thêm dữ liệu đo thật rồi huấn luyện lại.
- [ ] Chưa đặt lịch chạy `ml/auto_finetune.py` (Windows Task Scheduler).
- [ ] App chưa có thông báo đẩy khi đóng; chỉ nhận cảnh báo khi đang mở.
- [ ] **Mới có 1 thiết bị thật (`ESP32_01`).** `DEVICE_ID` và `MQTT_CLIENT_ID` đang viết cứng trong firmware.
- [ ] **Chưa build iOS** (cần máy Mac có Xcode).

### Bảo mật và triển khai
- [ ] **MQTT dùng broker công cộng không mật khẩu** (`broker.emqx.io`); ai biết topic cũng gửi được dữ liệu giả. `app.py` cũng chưa có chỗ đặt tài khoản MQTT/TLS.
- [ ] **Chưa có HTTPS;** `SESSION_COOKIE_SECURE` chưa bật.
- [ ] **Chưa triển khai lên máy chủ thật;** đang chạy `python backend/app.py` trên máy cá nhân.

### Việc dang dở trên máy
- [x] Đã commit các thay đổi ngày 03/12/2026 (`f95674b`).
- [x] **Khởi động lại Flask** (cổng 5000, đã chạy lại 10:27 ngày 05/12; 8 trạm ảo đang gửi) để chạy code backend mới: cột UV/mưa/bụi, tìm đường trên web, bù dữ liệu dự báo, trạm ảo chạy cùng máy chủ.
- [ ] **Build lại APK** để app trên điện thoại có tìm kiếm trạm, ô UV/mưa/bụi tại trạm, chọn trạm ở tab Thời tiết, thẻ Kết nối máy chủ. Chạy `tool/check_flutter.ps1`.
- [x] Sửa lỗi `flutter test` bị crash: cache `.dart_tool/hooks_runner/objective_c` còn ghi ổ `W:\` cũ. Đã chuyển cache ra chỗ khác; test chạy lại được qua `tool/check_flutter.ps1`.
- [x] ~~16/49 test Flutter đang hỏng từ trước~~ Đã sửa: 05/12 chạy 50 đạt, 2 bỏ qua; `flutter analyze` sạch. Ghi chú cũ: (bản commit `f95674b` cũng hỏng đúng 16 test này). Test được viết theo giao diện cũ nên tìm chữ, nút hoặc thứ tự gọi API không còn nữa. Cần sửa lại test theo giao diện hiện tại. Các file: `test/widget_test.dart`, `theme_l10n_test.dart`, `weather_widget_test.dart`.
- [ ] Bảng `app_users`, `app_sessions` và cột `birth_year` vẫn còn trong MySQL dù code không dùng nữa. Phải hỏi người dùng trước khi xóa.
- [ ] Biến `SMTP_*` và `APP_ADMIN_*` trong `backend/.env` không còn dùng, có thể xóa. Người dùng tự xóa.
- [ ] Chưa commit các thay đổi sau `f5edc26` (26 tệp sửa, 2 tệp mới).

## Thứ tự ưu tiên đề xuất
1. Tự nghiệm thu trạm ảo (Flask đã chạy code mới) theo mục 6 của `KIEM_THU_THIET_BI_AO.md`.
2. Commit các thay đổi tiếp theo.
3. Build lại APK.
4. Thêm Telegram/Zalo (người dùng tự điền mã).
5. Hiệu chuẩn cảm biến bụi; thu thêm dữ liệu thật rồi huấn luyện lại LSTM.
6. Bảo mật và triển khai: broker MQTT có mật khẩu, HTTPS, máy chủ thật.
