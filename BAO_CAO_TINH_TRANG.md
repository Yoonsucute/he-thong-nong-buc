# Báo cáo tình trạng dự án HeatWatch

Ngày kiểm tra: **05/12/2026**. Kết quả dựa trên việc đọc mã nguồn (backend, website, app Flutter, firmware, công cụ), chạy toàn bộ test và gọi thử máy chủ Flask đang chạy trên máy.

**Chú thích:** ✅ = đã làm được, đã kiểm chứng · ❌ = chưa làm hoặc chưa xong

## Tóm tắt nhanh

| Hạng mục | Kết quả |
| --- | --- |
| Test backend (6 bộ test) | ✅ **138/138 đạt** |
| Test Flutter (`tool/check_flutter.ps1`) | ✅ **50 đạt, 2 bỏ qua** (2 test chụp ảnh xem trước, chỉ chạy khi bật cờ) |
| `flutter analyze` | ✅ Không có lỗi |
| Flask cổng 5000 | ✅ Đang chạy code mới (khởi động 10:27 ngày 05/12), MQTT đã kết nối |
| Trạm thật `ESP32_01` | ✅ Trực tuyến, GPS FIX 12 vệ tinh, 4G LTE, gửi đủ số đo |
| 8 trạm ảo `ESP32_11..18` | ✅ Đang gửi dữ liệu |
| Mã nguồn đã commit | ❌ 26 tệp sửa + 2 tệp mới chưa commit |
| APK trên điện thoại | ❌ Bản 03/12 lúc 19:46, cũ hơn mã nguồn hiện tại |

---

## 1. Thiết bị ESP32 (`firmware/heatwatch_a7680/heatwatch_a7680.ino`)

| | Chức năng | Ghi chú |
| --- | --- | --- |
| ✅ | Đo nhiệt độ, độ ẩm bằng SHT31, tính chỉ số nóng bức (HI) trên mạch | Lúc kiểm tra: 33,7 °C, 68,1 %, HI 44,9 °C |
| ✅ | Màn OLED hiển thị số đo và trạng thái GPS | `hw.oled.ok = true` |
| ✅ | Gửi MQTT qua 4G A7680C bằng lệnh AT, không cần WiFi | CSQ 23, LTE, `mqtt = true` |
| ✅ | GPS ATGM336H (GPIO32/33), dự phòng vị trí qua mạng 4G (LBS) | FIX, 12 vệ tinh, HDOP 1,5 |
| ✅ | Cảm biến mưa (DO GPIO25, AO GPIO34) | `ok = true` |
| ✅ | Cảm biến bụi (LED GPIO14, Vo GPIO27), có tự báo lỗi khi ADC bão hòa hoặc nhiễu | Bản sửa chưa commit: lỗi khi ≥ 3150 mV hoặc dao động > 1200 mV |
| ✅ | Gửi trạng thái từng linh kiện (khối `hw`) | sht31, gps, sim4g, oled, uv, rain, dust |
| ✅ | Thiết kế hộp in 3D (`firmware/enclosure/`) | Có STL, SCAD, ảnh xem trước |
| ✅ | Cảm biến UV không còn báo lỗi | Trước đây `ok = false`, nay `ok = true` |
| ❌ | **Số đo UV có vẻ thấp hơn thực tế** | 11:24 ngày 05/12: trạm báo UV **1,4**, Open-Meteo cùng nơi báo **7,3**. Kiểm tra cảm biến có bị che bóng hoặc hệ số quy đổi mV → UV chưa đúng |
| ❌ | **Cảm biến bụi chưa hiệu chuẩn** | Vo 0,237 V thấp hơn mức 0 nên luôn ra **0 µg/m³**, trong khi Open-Meteo báo PM2.5 25,3. Cần đo song song với máy chuẩn rồi chỉnh `DUST_ZERO_VOLTAGE`, `DUST_SENSITIVITY` |
| ❌ | Mới có 1 thiết bị thật | `DEVICE_ID`, `MQTT_CLIENT_ID`, topic đang viết cứng trong firmware |
| ❌ | MQTT không mật khẩu, không mã hóa | Dùng broker công cộng `broker.emqx.io:1883` |

## 2. Máy chủ Flask + MySQL (`backend/`)

| | Chức năng | Ghi chú |
| --- | --- | --- |
| ✅ | Nhận MQTT, lưu MySQL, tự tạo bảng và tự thêm cột thiếu | `app.py` |
| ✅ | API thiết bị: xem, thêm, sửa, tạm ngưng/bật lại | `/api/devices` GET/POST/PUT/DELETE, có cờ `is_virtual` |
| ✅ | API số đo mới nhất, lịch sử, cảnh báo, kiểm tra máy chủ | `/api/sensor/latest`, `/history`, `/api/alerts`, `/api/health` |
| ✅ | Đẩy cảnh báo trực tiếp (Server-Sent Events) | `/api/alerts/stream` |
| ✅ | Lưu UV, mưa, bụi của ESP32; bỏ số đo của linh kiện báo lỗi | Cột `uv_index`, `rain_detected`, `dust_ug_m3` |
| ✅ | Dự báo 5 giờ bằng LSTM, có bù dữ liệu thiếu bằng Open-Meteo | `/api/sensor/forecast`, `FORECAST_IMPUTATION=1` |
| ✅ | Chỉ số đánh giá mô hình | `/api/model/metrics`: MAE 1,90 °C, RMSE 2,52 °C, R² 0,61 |
| ✅ | Thời tiết, UV, PM2.5 từ Open-Meteo; lời khuyên sức khỏe chung | `/api/weather`, `/api/environment`; ưu tiên số đo trạm trong bán kính 2 km, 10 phút |
| ✅ | Tìm đường xe máy tránh nóng và mưa | `/api/rain-route`, `/api/rain-route/geocode`; tuyến từ Valhalla, nhiệt lấy ESP32 → LSTM → Open-Meteo |
| ✅ | Đăng nhập quản trị: CSRF, chặn sau 10 lần sai, phiên 8 giờ | `admin_auth.py`, tạo tài khoản bằng `tool/manage_admin.py` |
| ✅ | Tự nạp `backend/.env` | `env_file.py` |
| ✅ | 8 trạm ảo quanh trạm thật, khóa MySQL chống ghi trùng | `virtual_devices.py`; `VIRTUAL_01..08` cũ đã tạm ngưng (`enabled = false`) |
| ✅ | `.env` ghi sai không làm Flask dừng | Bản sửa chưa commit: kiểm tra và giới hạn `VIRTUAL_INTERVAL`, `VIRTUAL_RADIUS_M`, `VIRTUAL_CENTER` |
| ✅ | Code gửi cảnh báo Telegram/Zalo | Ngưỡng HI ≥ 38, UV ≥ 8, bụi ≥ 55,5; có thời gian chờ chống gửi lặp; không gửi cho trạm ảo |
| ✅ | Script huấn luyện lại mô hình | `ml/train_model.py`, `ml/auto_finetune.py`, `ml/fetch_local_sensor_csv.py` |
| ❌ | **Telegram/Zalo chưa hoạt động** | `backend/.env` chưa có `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` hoặc `ZALO_WEBHOOK_URL` (bạn tự điền) |
| ❌ | **Chưa đặt lịch tự huấn luyện lại** | `auto_finetune.py` có sẵn nhưng chưa có tác vụ trong Windows Task Scheduler |
| ❌ | Mô hình LSTM mới ở mức khá | R² 0,61; dữ liệu huấn luyện chỉ 1.080 giờ (~45 ngày) từ CSV |
| ❌ | Máy chủ chưa hỗ trợ tài khoản MQTT | `app.py` không có `username_pw_set`/TLS, chỉ đọc `MQTT_BROKER`, `MQTT_PORT` |
| ❌ | Chưa có HTTPS | `SESSION_COOKIE_SECURE` chưa bật |
| ❌ | Chưa triển khai lên máy chủ thật | Đang chạy `python backend/app.py` trên máy cá nhân |
| ❌ | Dữ liệu cũ còn trong MySQL | Bảng `app_users`, `app_sessions`, cột `birth_year` không còn dùng (cần bạn đồng ý mới xóa) |
| ❌ | Biến thừa trong `backend/.env` | `SMTP_*` và `APP_ADMIN_*` không còn được code nào đọc (bạn tự xóa) |

## 3. Website (`/` công khai và `/admin` quản trị)

| | Chức năng | Ghi chú |
| --- | --- | --- |
| ✅ | Bản đồ vệ tinh, giữ nhãn Hoàng Sa, Trường Sa | Leaflet + ảnh Esri |
| ✅ | Danh sách trạm, chi tiết trạm, tình trạng phần cứng | |
| ✅ | Vùng nhiệt không chồng nhau | Bán kính ≤ 450 m và ≤ nửa khoảng cách tới trạm gần nhất |
| ✅ | Lịch sử có lọc theo thiết bị/thời gian, biểu đồ, xuất CSV | Có cột UV, Mưa, Bụi; mặc định chọn trạm thật |
| ✅ | Dự báo 5 giờ kèm chỉ số đánh giá mô hình | Chart.js |
| ✅ | Nhật ký cảnh báo cập nhật trực tiếp | Không còn popup nổi; bíp và thông báo trình duyệt tối đa 10 phút một lần |
| ✅ | Thời tiết hiện tại từ Open-Meteo | `weather.js` |
| ✅ | Tìm đường tránh nóng/mưa trên web | `rain_routes.js` |
| ✅ | Định vị người xem | `user_location.js` |
| ✅ | Quản trị: thêm, sửa, tạm ngưng, bật lại thiết bị | Bootstrap 5.3 |
| ✅ | Thanh bên trang quản trị làm lại | Bản sửa chưa commit: thẻ tài khoản, nút mở trang công khai, nút đăng xuất |

## 4. App Flutter (`lib/`)

| | Chức năng | Ghi chú |
| --- | --- | --- |
| ✅ | 4 tab: Thời tiết, Bản đồ, Cảnh báo, Cài đặt | Số cảnh báo trên chuông |
| ✅ | Tự làm mới 15 giây, nhận cảnh báo trực tiếp (SSE) | |
| ✅ | Bản đồ trạm, tìm trạm theo tên/mã, lọc tất cả/online/cảnh báo | `station_map.dart` |
| ✅ | Chi tiết trạm: lịch sử 24 giờ/7 ngày, dự báo, ô UV/Mưa/Bụi tại trạm | `station_detail_screen.dart` |
| ✅ | Định vị người dùng, tìm địa chỉ, lưu địa điểm gần đây | |
| ✅ | Tìm đường tránh nóng/mưa, tô màu từng đoạn | `rain_route_panel.dart` |
| ✅ | Thẻ "Môi trường & Cảnh báo sức khỏe" | |
| ✅ | Chọn trạm ngay trên tab Thời tiết | Bản sửa chưa commit: ô chọn khi có nhiều trạm |
| ✅ | Sáng/tối, tiếng Việt/tiếng Anh | |
| ✅ | Đổi địa chỉ máy chủ trong app | Bản sửa chưa commit: thẻ "Kết nối máy chủ" trong tab Cài đặt |
| ✅ | Toàn bộ test Flutter đều qua | Trước đây hỏng 16/49; bản sửa test chưa commit |
| ❌ | **APK chưa build lại** | `app-release.apk` build 03/12 19:46, chưa có tìm kiếm trạm, ô UV/Mưa/Bụi, chọn trạm, thẻ máy chủ |
| ❌ | Chưa có thông báo đẩy khi app đóng | App chỉ nhận cảnh báo khi đang mở (không có gói thông báo nền như `flutter_local_notifications`/FCM) |
| ❌ | Chưa build iOS | Có thư mục `ios/` nhưng cần máy Mac có Xcode |

## 5. Kiểm thử và tài liệu

| | Mục | Ghi chú |
| --- | --- | --- |
| ✅ | 138 test backend | weather, app, rain_routes, admin_auth, virtual_devices, virtual_acceptance |
| ✅ | 50 test Flutter + `flutter analyze` sạch | |
| ✅ | Biên bản nghiệm thu trạm ảo (phần tự động) | `KIEM_THU_THIET_BI_AO.md`: 28 tình huống tự động + 16 kiểm tra thật đạt |
| ✅ | Tài liệu: `README.md`, `HUONG_DAN_CHAY.md`, `QUAN_TRI.md`, `KET_NOI_LARAGON.md`, `firmware/README.md` | |
| ✅ | Công cụ kiểm tra giao diện, vị trí, MQTT | `tool/check_*.py` |
| ❌ | Bạn chưa tự nghiệm thu trạm ảo | 6 mục ở phần 6 của `KIEM_THU_THIET_BI_AO.md` còn trống |
| ❌ | Chưa commit thay đổi từ sau `f5edc26` | 26 tệp sửa, 2 tệp mới (`KIEM_THU_THIET_BI_AO.md`, `backend/test_virtual_acceptance.py`) |

---

## Việc nên làm tiếp (theo thứ tự)

1. ❌ Commit các thay đổi đang có.
2. ❌ Build lại APK: `.\tool\check_flutter.ps1 release-apk`.
3. ❌ Tự nghiệm thu trạm ảo theo phần 6 của `KIEM_THU_THIET_BI_AO.md`.
4. ❌ Kiểm tra cảm biến UV (đang báo 1,4 khi Open-Meteo báo 7,3) và hiệu chuẩn cảm biến bụi.
5. ❌ Điền mã Telegram/Zalo vào `backend/.env`.
6. ❌ Đặt lịch chạy `auto_finetune.py`, thu thêm dữ liệu thật rồi huấn luyện lại LSTM.
7. ❌ Bảo mật và triển khai: broker MQTT có mật khẩu (sửa cả firmware lẫn `app.py`), HTTPS, máy chủ thật.
8. ❌ Thông báo đẩy cho app khi đóng; build iOS nếu có máy Mac.
