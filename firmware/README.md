# Firmware HeatWatch ESP32 + ATGM336H + A7680C

Tệp nạp: [heatwatch_a7680.ino](heatwatch_a7680/heatwatch_a7680.ino). Bảng dưới đây khớp với các hằng số chân trong tệp nạp; đổi chân thì sửa cả hai nơi.

## Chân kết nối

Sơ đồ chân tổng thể kèm nguồn điện nằm trong thư mục [so_do_chan/](so_do_chan/): [so_do_chan_tong_the.svg](so_do_chan/so_do_chan_tong_the.svg) (bản ảnh: [so_do_chan_tong_the.png](so_do_chan/so_do_chan_tong_the.png)). Sơ đồ được dựng bằng `python firmware/so_do_chan/ve_so_do_chan.py` từ ảnh linh kiện trong `so_do_chan/hinh_linh_kien/`; đổi chân thì sửa script rồi chạy lại.

| Thiết bị | Nối với ESP32 |
| --- | --- |
| A7680C TX / RX (UART2, 115200 baud) | GPIO16 (RX) / GPIO17 (TX) |
| ATGM336H TXD / RXD (UART1, 9600 baud) | GPIO32 (`GPS_RX`) / GPIO33 (`GPS_TX`) |
| SHT31 và OLED SSD1306 (I²C, OLED 0x3C) | SDA GPIO21, SCL GPIO22 |
| Cảm biến mưa LM393: DO / AO | GPIO25 / GPIO34 |
| Cảm biến UV GUVA-S12SD: OUT | GPIO39 |
| Cảm biến bụi Sharp GP2Y1010AU0F: LED / Vo | GPIO14 (LOW = bật LED) / GPIO27 qua cầu chia áp 0,6 |
| Tất cả module | GND chung |

Sketch chỉ đọc GPS nên có thể để hở RX của module GPS. Cấp nguồn và mức tín hiệu UART theo tài liệu của bo module thực tế.

Hiệu chuẩn:
- **Mưa:** coi là mưa khi AO ≤ `RAIN_AO_ON` (2500) và DO ở mức thấp, xác nhận 3 lần liên tiếp; hết mưa khi AO ≥ `RAIN_AO_OFF` (3000).
- **UV:** bỏ qua tín hiệu dưới 50 mV, quá 1200 mV coi là lỗi. ADC suy hao 6 dB đọc ~142 mV với dao động 0 khi chân OUT gần 0 V; firmware báo UV 0 kèm `hw.uv.floor = true`, máy chủ không lưu số này và dùng UV Open-Meteo. Nếu ban ngày vẫn ở mức sàn, kiểm tra cửa sổ UV trên nắp có bị che, nguồn 3,3 V và dây OUT của GUVA-S12SD (ngoài nắng trưa OUT phải khoảng 0,5–1 V).
- **Bụi:** `DUST_ZERO_VOLTAGE` (0,9 V) và `DUST_SENSITIVITY` (200 µg/m³ mỗi V) là giá trị danh định; cần đo lại trong không khí sạch để hiệu chuẩn. Đặt `DUST_DIVIDER_RATIO = 1.0` nếu Vo nối thẳng vào ADC. Firmware tự cảnh báo bất thường (`hw.dust.ok = false`) khi ADC bão hòa (`dustRaw >= 3150`) hoặc nhiễu xung lớn (`dustSpread > 1200`).

## Mở và biên dịch

Trong Arduino IDE, cài/chọn ESP32 by Espressif Systems và các thư viện:

- Adafruit SHT31 Library
- Adafruit GFX Library
- Adafruit SSD1306
- Adafruit BusIO (phụ thuộc của các thư viện trên)
- TinyGPSPlus

Mở tệp `.ino`, chọn đúng loại bo ESP32 đang dùng và cổng USB. Sketch không cần thêm TinyGSM, PubSubClient hoặc ArduinoJson: MQTT sử dụng bộ lệnh AT sẵn có trên A7680C, giữ cùng broker/topic của chương trình cũ.

Broker có tài khoản: điền `MQTT_USER`, `MQTT_PASS` (và `MQTT_HOST`, `MQTT_PORT`) trong sketch, rồi đặt `MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_BROKER`, `MQTT_PORT` giống vậy trong `backend/.env`. Để trống thì kết nối không mật khẩu như broker công cộng.

`DEVICE_ID` mặc định là `ESP32_01`, trùng thiết bị hiện có trong MySQL. Nếu thêm ESP32 khác, đặt **cả `DEVICE_ID` và `MQTT_CLIENT_ID` riêng** cho mỗi thiết bị; backend và app nhận diện bằng `device_id`.

Biến `MOBILE_APN` để trống nhằm giữ cấu hình APN của module/SIM. Nếu context PDP chưa hoạt động, điền APN đúng của nhà mạng; không chép APN nhà mạng khác hoặc thay đổi IMEI. Context mặc định là `PDP_CID = 1`.

## Dữ liệu MQTT và kiểm tra

- Firmware đọc tọa độ từ bản tin NMEA GGA của ATGM336H, kể cả trong lúc chờ
  lệnh AT của modem. Fix hợp lệ có checksum đúng, chất lượng fix đo được,
  vệ tinh tham gia và tọa độ hợp lệ. Fix hết hiệu lực sau 5 giây thiếu cập nhật.
- Chu kỳ MQTT là 10 giây. Payload có `location_source: "gps"`, `gps_valid`,
  `satellites`, `latitude`, `longitude`. Khi GPS hợp lệ có thêm `location_age_s`.
- Payload còn có `uv_index`, `uv_mv`, `rain_detected`, `rain_ao`,
  `dust_ug_m3_estimate` và khối `hw` báo tình trạng từng linh kiện; máy chủ
  lưu chúng cùng số đo để vẽ lịch sử và cảnh báo.
  Khi GPS chưa có fix, hai tọa độ là `null`. Nếu SHT31 chưa có số đo hợp lệ,
  firmware vẫn gửi trạng thái GPS/LTE và bỏ các trường số đo.
- Flask lưu tọa độ trạm vào MySQL theo `device_id`. Khi GPS mất fix, API
  giữ tọa độ hợp lệ gần nhất cùng thời điểm gốc và báo trạng thái tương ứng.
  Bản tin LBS cũ vẫn tương thích và không ghi đè vị trí GPS đã xác nhận.
- Mở Serial Monitor ở 115200 baud để xem payload thực tế, trạng thái 7 module phần cứng và ACK MQTT.
  Màn hình OLED giữ giao diện tối giản, chỉ hiển thị **Nhiệt độ**, **Độ ẩm** và **Chỉ số nóng bức**; chi tiết sóng 4G, vệ tinh GPS, UV, mưa và bụi mịn hiển thị trên Serial Monitor và hộp thoại Chi tiết thiết bị của trang Quản trị (`/admin`).
  Kiểm tra cùng `device_id` trên `/api/devices` và hai bản đồ.
