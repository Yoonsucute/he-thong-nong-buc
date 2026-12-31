# HeatWatch — Theo dõi và dự báo nóng bức

> **Tài liệu bàn giao chung (trạng thái thực tế, phân công Claude/Neon, việc còn lại): [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md).** Tiến độ chi tiết: [TIEN_DO_DU_AN.md](TIEN_DO_DU_AN.md). Báo cáo cũ đã lưu trữ ở `docs_archive/`.

[Hướng dẫn chạy web, cài app Android và đăng nhập quản trị](HUONG_DAN_CHAY.md)

Website `/` dành cho người xem công khai, không cần đăng nhập/đăng ký. Quản trị viên đăng nhập tại `/admin` để thêm, sửa hoặc tạm ngưng thiết bị; các API quản lý được bảo vệ bằng phiên admin và CSRF. Cách tạo/đổi tài khoản: [QUAN_TRI.md](QUAN_TRI.md).

Hệ thống dùng chung một REST API Flask/MySQL cho website quản trị và ứng dụng Flutter. Dữ liệu cảm biến được nhận qua MQTT. Không tự điền số 0 hoặc dữ liệu mô phỏng khi mất kết nối. Trạm mô phỏng (trạm ảo, chỉ để thử nghiệm) luôn được ghi rõ "Trạm mô phỏng" trên website, app, trợ lý và bản đồ — xem mục [Dữ liệu thật và dữ liệu mô phỏng](#dữ-liệu-thật-và-dữ-liệu-mô-phỏng).

## Chức năng theo yêu cầu đồ án

| Website · HTML/CSS/JavaScript/Bootstrap | Ứng dụng điện thoại · Flutter |
| --- | --- |
| Thêm, sửa tên/vị trí, tạm ngưng và bật lại thiết bị | Danh sách điểm đo, tìm theo tên hoặc mã thiết bị |
| Theo dõi số đo hiện tại, thời gian cập nhật và trạng thái kết nối | Xem nhiệt độ, độ ẩm, chỉ số nóng bức tại từng điểm |
| Lọc lịch sử theo thiết bị/thời gian, bảng, biểu đồ và xuất CSV | Bản đồ vị trí các điểm đo; chạm ghim để mở chi tiết |
| Biểu đồ và kết quả dự báo từng giờ trong 5 giờ tiếp theo | Mức cảnh báo, thời gian đo, lịch sử và dự báo từng trạm |
| Nhật ký cảnh báo từ các bản đo thực tế | Kết nối Flask qua REST API; đổi địa chỉ máy chủ trong ứng dụng |
| Thời tiết hiện tại từ trạm đo gần nhất | Thời tiết hiện tại theo trạm hoặc vị trí của người xem |
| So sánh tuyến đường theo nóng bức, mưa, quãng đường và thời gian | Cùng API định tuyến, hiển thị nguy cơ và nguồn dữ liệu từng đoạn |

Hai giao diện dùng ảnh vệ tinh Esri không có nhãn địa danh in sẵn; giữ nhãn tiếng Việt Hoàng Sa và Trường Sa. Cần Internet để tải ảnh bản đồ và các thư viện CDN của website.

## 1. Máy chủ và website

Cần Python có phiên bản được TensorFlow hỗ trợ nếu muốn chạy mô hình, MySQL, Flutter SDK và Android SDK để biên dịch điện thoại.

Từ thư mục gốc dự án, cài các gói Python:

```powershell
python -m pip install -r backend/requirements.txt
```

Tạo database `iot_db` nếu chưa có. Cấu trúc tham khảo ở `backend/schema.sql`. Khi kết nối lần đầu, máy chủ tự thêm các bảng còn thiếu và đăng ký những thiết bị đã có trong `sensor_logs`; giữ nguyên lịch sử hiện có.

Đặt biến môi trường bằng PowerShell rồi chạy:

```powershell
$env:DB_HOST = 'localhost'
$env:DB_PORT = '3307'
$env:DB_NAME = 'iot_db'
$env:DB_USER = 'root'
$env:DB_PASSWORD = 'mat-khau-mysql-cua-ban'
$env:MQTT_ENABLED = '1'
$env:PORT = '5000'
python backend/app.py
```

Danh sách biến môi trường: `backend/.env.example`. Chép thành `backend/.env` để máy chủ tự nạp khi khởi động (biến đặt sẵn trong PowerShell được ưu tiên). Đặt `MQTT_ENABLED=0` khi chỉ cần xem dữ liệu đã lưu. Dừng máy chủ Flask cũ trước khi khởi động phiên bản mới trên cùng cổng. Xem [cấu hình MySQL Laragon](KET_NOI_LARAGON.md) cho máy đang dùng cổng 3307.

Mở website **http://127.0.0.1:5000/**. Mặc định API và website cùng máy chủ; không cần chạy Flutter Web để xem website Bootstrap. Website tự cập nhật mỗi 15 giây và giữ lựa chọn bộ lọc khi cập nhật.

Gói dữ liệu MQTT gửi tới topic cấu hình bằng `MQTT_TOPIC`:

```json
{
  "device_id": "ESP32_01",
  "temperature": 31.2,
  "humidity": 65,
  "location_pending": true
}
```

Tọa độ cấu hình thiết bị được ưu tiên trên bản đồ. Khi MQTT gửi tọa độ mới, máy chủ cập nhật vị trí thiết bị; tọa độ gốc của từng lần đo vẫn được giữ trong lịch sử. Tạm ngưng thiết bị không xóa lịch sử; mở **Sửa** để bật lại.

## 2. Chạy ứng dụng điện thoại

```powershell
flutter pub get
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:5000
```

Thay `192.168.1.10` bằng IP LAN của máy tính chạy Flask. Điện thoại thật và máy tính cần cùng mạng, máy chủ Flask lắng nghe cổng 5000. Android Emulator mặc định dùng `http://10.0.2.2:5000`; iOS Simulator dùng `http://127.0.0.1:5000`.

Có thể chạm biểu tượng **Kết nối máy chủ** trên thanh trên cùng hoặc mở thẻ **Kết nối máy chủ** trong mục **Cài đặt** để đổi IP ngay trong ứng dụng. Địa chỉ nhập có hiệu lực trong phiên hiện tại; dùng `API_BASE_URL` để đặt mặc định khi biên dịch.

Mục **Bản đồ** tự căn tới các thiết bị ESP32 có vị trí. Mỗi ghim hiển thị mã thiết bị; chạm ghim để xem dữ liệu của đúng ESP32 đó. Thiết bị mất tín hiệu vẫn giữ ghim màu xám tại vị trí đã lưu trong MySQL.

Ứng dụng có bốn mục **Thời tiết**, **Bản đồ**, **Cảnh báo** và **Cài đặt**, dùng trực tiếp không cần tài khoản. **Chỉ việc nhận cảnh báo qua Telegram/Zalo cần tài khoản** (đăng ký bằng số điện thoại + mật khẩu ở Cài đặt → Tài khoản; chi tiết, quên mật khẩu và việc của quản trị viên: [HUONG_DAN_CHAY.md](HUONG_DAN_CHAY.md#nhận-cảnh-báo-qua-zalo--telegram)). Danh sách điểm đo nằm dưới bản đồ, có ô tìm theo tên/mã thiết bị và lọc đang hoạt động/có cảnh báo. Kéo xuống để làm mới. Chọn điểm đo để xem chỉ số, thời gian cập nhật, lịch sử 24 giờ/7 ngày và dự báo của riêng điểm đó. Dữ liệu cũ được ghi chú khi thiết bị hoặc máy chủ mất kết nối. Số đo tự làm mới mỗi 15 giây; chi tiết trạm mỗi 30 giây.

Android đã có quyền Internet và kết nối HTTP cho máy chủ nội bộ. iOS đã có mô tả quyền mạng nội bộ; lần đầu chạy cần cho phép kết nối mạng nội bộ trên điện thoại. Việc biên dịch iOS cần macOS/Xcode.

## 3. Vị trí và ghim thiết bị ESP32

**Định vị tôi** hiển thị vị trí người xem bằng chấm xanh và vòng độ chính xác riêng. Website cần HTTPS hoặc localhost để xin quyền vị trí. Có thể nhập điểm đi thủ công khi thiếu quyền. Điểm đi được gửi khi bấm **Tìm đường**; mục **Thời tiết** gửi tọa độ làm tròn khi chọn **Dùng vị trí của tôi**.

Ghim biểu diễn **vị trí ESP32**, không dùng GPS của điện thoại đang xem ứng dụng. `device_id` là mã định danh ổn định của từng ESP32. Vị trí được lưu trong bảng `devices` của MySQL; app của những người dùng khác đọc cùng dữ liệu từ API.

- **ESP32 lắp cố định:** trên website quản trị, mở **Thiết bị & vị trí → Sửa** và nhập tọa độ thực nơi lắp đặt. ESP32 chỉ gửi nhiệt độ/độ ẩm vẫn có ghim tại vị trí đã lưu.
- **ESP32 di chuyển:** firmware lấy vị trí từ module (LBS trên A7680C hoặc GPS/GNSS nếu phần cứng hỗ trợ) và gửi cả `latitude`, `longitude` trong cùng bản tin MQTT. Máy chủ lưu cặp vị trí mới, ứng dụng đồng bộ mỗi 15 giây.
- Bản tin thiếu hoặc sai một tọa độ giữ nguyên vị trí trước đó, vẫn lưu số đo hợp lệ. Thiết bị chưa từng có vị trí hợp lệ được ghi là chưa có vị trí, không tự đặt ghim ở tọa độ mẫu.

Ví dụ MQTT trên là số đo chưa có vị trí. Khi module định vị thành công, firmware tự gửi cặp tọa độ thực cùng `location_source: "lbs"` hoặc `"gnss"`, `location_age_s` và `location_pending: false`; không thêm tọa độ mẫu vào firmware.

### ESP32 + ATGM336H + SIMCom A7680C đang dùng trong đồ án

Mã hoàn chỉnh: [firmware/heatwatch_a7680/heatwatch_a7680.ino](firmware/heatwatch_a7680/heatwatch_a7680.ino), sơ đồ chân chi tiết ở [firmware/README.md](firmware/README.md):
- **SIM 4G A7680C (UART2, 115200 baud):** `RX = GPIO16`, `TX = GPIO17`
- **GPS ATGM336H (UART1, 9600 baud):** `GPS_RX = GPIO32` (nối `TXD` của GPS), `GPS_TX = GPIO33` (nối `RXD` của GPS)
- **SHT31 (`0x44`) & OLED SSD1306 (`0x3C`):** I²C `SDA = GPIO21`, `SCL = GPIO22` (OLED chỉ hiển thị Nhiệt độ, Độ ẩm và Chỉ số nóng bức)
- **Cảm biến mưa LM393:** `DO = GPIO25`, `AO = GPIO34`
- **Cảm biến bụi Sharp GP2Y1010AU0F:** `LED = GPIO14`, `Vo = GPIO27`
- Cảm biến UV GUVA-S12SD đã hỏng và được bỏ (09/12/2026): HeatWatch không đo và không hiển thị chỉ số UV nữa.

Firmware gửi gói JSON mỗi 10 giây qua MQTT (`AT+CMQTT*` chia cụm 64 byte chống tràn đệm UART), gồm số đo nhiệt ẩm, chỉ số nóng bức, mưa, nồng độ bụi mịn ước tính, tọa độ GPS thực (`location_source: "gps"`, `gps_valid`, `satellites`, `location_age_s`) và khối `hw` báo sức khỏe của cả 6 module phần cứng. Khi mất khóa GPS trong nhà, máy chủ giữ tọa độ GPS hợp lệ gần nhất (`last_known`); bản tin LBS cũ (`location_source: "lbs"`) vẫn tương thích nhưng không được ghi đè vị trí GPS đã xác nhận. Khi một cảm biến môi trường báo nhiễu/hở dây (`hw.<module>.ok = false`), máy chủ lưu cảnh báo phần cứng cho trang Quản trị nhưng loại bỏ số ảo khỏi bảng lịch sử `sensor_logs`.

## 4. Dự báo và cảnh báo

LSTM nhận **12 giờ dữ liệu liên tiếp của cùng một thiết bị**, gộp trung bình theo giờ, rồi xuất 5 mốc giờ tiếp theo. Khi thiếu dữ liệu, thiếu tệp mô hình hoặc không tải được TensorFlow, API trả lỗi rõ ràng và giao diện hiển thị “Chưa có dự báo”.

Mô hình đi kèm được huấn luyện hai bước bằng `backend/ml/train_model.py`: mô hình nền trên dữ liệu khí tượng dài hạn (279.660 giờ), rồi tinh chỉnh (fine-tune) trên `backend/ml/phu_hoa_tdm_45d.csv` (1.080 giờ, 45 ngày). **Tệp CSV này không phải số đo của cảm biến:** nó được tạo bằng `backend/ml/fetch_local_sensor_csv.py` từ số liệu Open-Meteo tại tọa độ Phú Hòa (Thủ Dầu Một) cộng dao động cục bộ mô phỏng (AR(1)); cột `device_id = ESP32_01` và `location_source = gps` trong tệp chỉ là nhãn để tương thích định dạng. Kết quả trên tập kiểm tra của chính tệp này: MAE 1,90 °C, RMSE 2,52 °C, R² 0,61 (xem `backend/ml/evaluation_metrics.json` hoặc `/api/model/metrics`). **Các chỉ số này chưa được kiểm chứng trên dữ liệu cảm biến thật.** Tính đến 10/12/2026, trạm thật `ESP32_01` mới có 41 giờ dữ liệu, chuỗi liên tục dài nhất 6 giờ, nên chưa đủ 12 giờ liên tục để dự báo trực tiếp và chưa đủ để đánh giá; cần để trạm chạy liên tục (khuyến nghị từ 7 ngày) rồi đánh giá lại. `backend/ml/auto_finetune.py` huấn luyện lại định kỳ. Trên máy phát triển đã có tác vụ Windows **HeatWatch Auto Finetune** chạy `tool/auto_finetune_task.cmd` mỗi Chủ nhật 21:00 (nhật ký `backend/ml/auto_finetune.log`). Script chỉ huấn luyện khi đã qua 30 ngày và có ít nhất 17 giờ dữ liệu ESP32 liên tục, và chỉ thay mô hình khi mô hình mới có RMSE thấp hơn.

App Android có **Thông báo khi đóng app** (tab Cài đặt, mặc định bật): 15 phút/lần kiểm tra `/api/alerts` tại địa chỉ máy chủ đã lưu, gộp cảnh báo của trạm thật trong 20 phút gần nhất thành 1 thông báo, tối đa 1 lần mỗi giờ trừ khi mức cảnh báo tăng. Trạm ảo không tạo thông báo.

Mức nóng bức theo thang **NOAA / National Weather Service**, dùng chung cho máy chủ, web, app, trợ lý, Telegram/Zalo và firmware (một chỗ duy nhất: `backend/heat_levels.py`; app `kHeatLevelThresholds` có test đối chiếu): dưới 27 °C “An toàn”; 27–32 “Thận trọng”; 32–41 “Rất thận trọng”; 41–54 “Nguy hiểm”; từ 54 “Cực kỳ nguy hiểm”. Tab Cảnh báo, chuông và thông báo nền tính từ 32 °C; Telegram/Zalo gửi từ 41 °C (`ALERT_HEAT_INDEX` trong `.env`). `GET /api/heat-levels` trả thang này. Trạng thái thiết bị đang hoạt động khi có bản đo trong 120 giây, có thể chỉnh bằng `DEVICE_ONLINE_SECONDS`.

Trên **Bản đồ**, mở **Tìm đường tránh nóng**, chọn điểm đi, điểm đến, phương tiện và giờ khởi hành (trong 5 giờ tới). Valhalla cung cấp tuyến; HeatWatch xếp hạng tuyến **chỉ theo chỉ số nóng bức** theo thời gian đi qua từng đoạn. Nguồn chỉ số nóng bức của mỗi đoạn: **trạm thật trước** (số đo còn mới của trạm thật có GPS gần nhất trong bán kính 2 km, rồi dự báo LSTM của trạm thật tại giờ đi qua); chỉ khi không có trạm thật nào cho được số mới dùng trạm mô phỏng (số đo hoặc dự báo), và đoạn đó ghi nguồn `simulated`, có nhãn và mẫu tô riêng "Trạm mô phỏng", tỉ lệ nguồn của tuyến tách riêng phần mô phỏng. HeatWatch **không dự báo mưa**: cảm biến mưa chỉ dùng để thông báo khi một trạm thật trong 2 km quanh tuyến đang ghi nhận có mưa (kèm giờ đo). Đoạn thiếu dữ liệu có màu xám; khi phần thời gian đi có số liệu chưa đủ, app nói rõ lý do, tỉ lệ có số liệu và hiện tuyến ngắn nhất. Tìm đường chỉ có trên app Flutter.

### Dữ liệu thật và dữ liệu mô phỏng

| Nguồn | Thật hay mô phỏng | Dùng ở đâu |
| --- | --- | --- |
| Trạm `ESP32_01` (SHT31, mưa, bụi, GPS qua 4G/MQTT) | **Thật** | Số đo, lịch sử, cảnh báo, dự báo khi đủ 12 giờ liên tục |
| Trạm ảo `ESP32_11..18` (`VIRTUAL_DEVICES=1`) | **Mô phỏng** — bám theo trạm thật ± lệch nhỏ; **dừng gửi khi trạm thật tắt** (không có số mới trong 2 phút) | Minh họa mạng lưới nhiều trạm: bản đồ (ghi "Trạm mô phỏng NN", ghim rỗng/vùng nhạt), nguồn nhiệt trên tuyến chỉ khi không có trạm thật trong 2 km (nhãn "Trạm mô phỏng"), thời tiết chỉ khi không có trạm thật trong 3 km (`simulated: true`, câu đọc "theo trạm mô phỏng"). **Không** dùng cho: danh sách cảnh báo, chuông, cảnh báo trực tiếp, thông báo nền, Telegram/Zalo, thông báo mưa trên tuyến, huấn luyện LSTM |
| `phu_hoa_tdm_45d.csv` | **Mô phỏng** — Open-Meteo + dao động AR(1) | Fine-tune LSTM hiện tại |
| Cảm biến bụi GP2Y1010 | Thật nhưng **chưa hiệu chuẩn** | Chỉ hiện "Bụi (ước tính) · chưa hiệu chuẩn" để tham khảo; không xếp loại chất lượng không khí, không dùng cho khuyến nghị hay cảnh báo cho tới khi đặt `DUST_CALIBRATED=1` sau khi hiệu chuẩn với máy đo chuẩn |

Dự báo của trạm mô phỏng được API gắn `simulated: true` và giao diện ghi "Dự báo trên chuỗi số liệu của trạm mô phỏng". Gọi `/api/sensor/forecast` không kèm `device_id` sẽ chọn trạm thật gửi gần nhất.

#### Kiểm tra dữ liệu trạm thật và đánh giá LSTM

- Trang admin, mục Dự báo, thẻ **"Dữ liệu trạm thật"** (API `GET /api/model/real-data-status`): số giờ có số đo, chuỗi liên tục hiện tại, còn bao nhiêu giờ để dự báo (12 giờ) và tiến độ dữ liệu đánh giá (152 cửa sổ 17 giờ ≈ 7 ngày liên tục). Chỉ tính trạm IoT thật, không bù giờ thiếu.
- Chấm điểm mô hình trên số đo thật, so với dự báo "giữ nguyên" (persistence); script chỉ đọc MySQL:

```powershell
python backend\ml\evaluate_real_station.py --device ESP32_01
python backend\ml\evaluate_real_station.py --device ESP32_01 --model backend\ml\v2_era5_land\heat_index_lstm_v2.keras --scaler backend\ml\v2_era5_land\scaler_v2.pkl
```

Chưa có đoạn 17 giờ liên tục thì script chỉ báo "chưa đủ dữ liệu" (mã thoát 2); dưới 152 cửa sổ thì kết quả ghi **sơ bộ**. Ngày 10/12/2026: ESP32_01 có 41 giờ, dài nhất 6 giờ liên tục, **chưa có kết quả đánh giá trên dữ liệu thật**.

## 5. Kiểm tra và đóng gói

```powershell
python -m unittest backend.test_app -v
flutter analyze
flutter test
flutter build apk --debug --dart-define=API_BASE_URL=http://192.168.1.10:5000
```

Flutter hiện tại có lỗi sinh mã test với dấu nháy đơn trong đường dẫn Windows như `Due'bass`. Script đi kèm dùng một ổ đĩa tạm trỏ tới cùng dự án, không di chuyển tệp và tự gỡ ổ sau khi chạy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tool/check_flutter.ps1 -Task test
powershell -NoProfile -ExecutionPolicy Bypass -File tool/check_flutter.ps1 -Task apk
```

Script dùng đường dẫn Flutter đã cài tại `C:\sr\Flutter\flutter`; sửa `$flutterCommand` nếu SDK ở vị trí khác. APK debug ở `build/app/outputs/flutter-apk/app-debug.apk`; có thể đổi địa chỉ máy chủ trong app sau khi cài.

## API chính

| Phương thức | Đường dẫn | Chức năng |
| --- | --- | --- |
| GET | `/api/health` | Kiểm tra máy chủ/MySQL/MQTT |
| GET, POST | `/api/devices` | Danh sách và thêm thiết bị |
| PUT, DELETE | `/api/devices/<device_id>` | Sửa hoặc tạm ngưng thiết bị |
| GET | `/api/sensor/latest?device_id=...` | Bản đo gần nhất |
| GET | `/api/sensor/history?device_id=...&start=...&end=...&limit=200` | Lịch sử theo thời gian, thứ tự tăng dần |
| GET | `/api/sensor/forecast?device_id=...` | Dự báo 5 giờ riêng từng thiết bị |
| GET | `/api/alerts?device_id=...&limit=100` | Các bản đo vượt ngưỡng, mới nhất trước |
| GET | `/api/weather?point=lat,lon&current_only=1` | Thời tiết hiện tại trực tiếp từ trạm đo ESP32 gần nhất (không dùng Open-Meteo ở runtime) |
| GET | `/api/rain-route?start=lat,lon&end=lat,lon&vehicle=motorcycle` | So sánh tuyến xe máy và nguồn dữ liệu từng đoạn (ESP32 + LSTM) |

Thời gian API dùng ISO 8601 kèm múi giờ Việt Nam `+07:00`; bộ lọc chấp nhận cả UTC. Thư mục `lib/models`, `lib/services`, `lib/screens`, `lib/widgets` tách dữ liệu, REST API, màn hình và các thành phần giao diện.

## Dữ liệu khí tượng lịch sử 5 năm & Thử nghiệm LSTM v2 (ngoại tuyến)

- **Thu thập dữ liệu ngoại tuyến** (`backend/ml/fetch_historical_era5_noaa.py`, lưu tại `backend/ml/datasets/` — tách biệt hoàn toàn với runtime Web/App và cảm biến thật `ESP32_01`):
  - **ERA5-Land (tái phân tích lưới `~9–11 km` tại Phú Hòa, không phải đo trực tiếp):** `43.183` giờ hợp lệ từ `01/01/2022 00:00` đến `05/12/2026 06:00` (`43.167` cửa sổ 17h, 0 giờ nội suy; 137 giờ cuối chưa phát hành đã cắt bỏ).
  - **NOAA ISD / METAR Tân Sơn Nhất (`VVTS`, quan trắc trực tiếp độc lập):** `31.389` giờ (`2022–25/08/2025`) + `400` bản tin METAR (`02/12–10/12/2026`), chỉ dùng đối chiếu độc lập, không trộn vào chuỗi Phú Hòa.
  - **Cảm biến thật `ESP32_01`:** trích xuất riêng (`41` giờ rời rạc, chuỗi liên tục dài nhất `6` giờ — chưa đủ `17` giờ để đánh giá dự báo 5 giờ độc lập).
- **Huấn luyện & so sánh LSTM v2** (`backend/ml/train_lstm_v2.py`, lưu riêng tại `backend/ml/v2_era5_land/` — **giữ nguyên mô hình sản xuất `heat_index_lstm.keras` không ghi đè**):
  - Trên tập Test ERA5-Land 2026 (`6.462` mẫu): `LSTM v2` đạt `MAE = 1,4873 °C`, `RMSE = 2,0121 °C`, `R² = 0,7770` (vượt `Persistence`: `MAE = 2,5963 °C`, `R² = 0,2957`). Đây là đánh giá trên dữ liệu tái phân tích, không phải số đo cảm biến; chưa xác minh được dữ liệu huấn luyện nền của v1 có trùng năm 2026 hay không.
  - Trên `phu_hoa_tdm_45d.csv` (`213` mẫu test; **dữ liệu mô phỏng** Open-Meteo + dao động AR(1), cũng là dữ liệu v1 đã fine-tune nên v1 có lợi thế sẵn): `LSTM v1` hiện tại tốt hơn (`MAE = 1,9041 °C`, `R² = 0,6132`) so với `LSTM v2 Zero-shot` (`2,4409 °C`) và `LSTM v2 Fine-tuned` (`2,2168 °C`) → **giữ nguyên `LSTM v1` làm mô hình chạy thật**. So sánh v1/v2 trên số đo thật chỉ làm được khi ESP32_01 đủ dữ liệu liên tục (xem `evaluate_real_station.py` ở trên).
- **Báo cáo chi tiết (`backend/ml/reports/`):** `DATA_SOURCE_DOCUMENTATION.md`, `DATA_QUALITY_REPORT.md`, `LSTM_TRAINING_REPORT.md`, `MODEL_EVALUATION_REPORT.md`.

## Tài khoản người dùng (chỉ cho Telegram/Zalo)

- Bảng MySQL mới, tự tạo khi khởi động: `user_accounts` (số điện thoại chuẩn hóa, hash mật khẩu werkzeug, cờ mật khẩu tạm, khóa), `user_sessions` (lưu **hash SHA-256** của token, hết hạn 30 ngày), `user_notify_links` (kết nối Telegram/Zalo theo tài khoản; xóa tài khoản thì tự xóa). Bảng cũ `app_users`, `app_sessions` để nguyên, không dùng.
- API: `/api/account/*` (config, register, login, logout, me, password, forgot, reset, `DELETE /api/account`). App gửi `Authorization: Bearer <token>`; token lưu bằng `flutter_secure_storage` (Android Keystore). Mọi `/api/notify/*` bắt buộc token; các API công khai khác không đổi.
- Chống dò: đăng nhập sai 10 lần theo số hoặc theo IP thì chặn 15 phút; đăng ký tối đa 5 lần/giờ mỗi IP; xin mã quên mật khẩu tối đa 3 lần/15 phút mỗi số. Lỗi đăng nhập và câu trả lời "quên mật khẩu" không cho biết số đó có tài khoản hay không.
- Số điện thoại không ghi log, không có trong API công khai; trang `/admin` → **Người dùng** chỉ hiện dạng che (`091****678`).
- Mã đặt lại mật khẩu và bộ đếm chống dò nằm trong bộ nhớ máy chủ: khởi động lại Flask thì mã đang chờ mất hiệu lực (người dùng xin mã mới).
