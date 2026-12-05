# Chạy HeatWatch trên web và điện thoại

## 1. Chạy máy chủ Flask

1. Mở **Laragon** và bật **MySQL**. Dự án trên máy này dùng database `iot_db` ở cổng `3307`.
2. Mở PowerShell trong thư mục `he_thong_nong_buc`.
3. Chạy các lệnh sau. Chỉ cần cài thư viện Python lần đầu hoặc khi đổi môi trường.

```powershell
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Giữ cửa sổ PowerShell mở trong lúc dùng web và app. Nếu Flask đã chạy ở cổng 5000, dùng phiên đang chạy. Bạn có thể mở [trang kiểm tra máy chủ](http://127.0.0.1:5000/api/health) để xem trạng thái MySQL và MQTT.

| Cấu hình MySQL của backend | Giá trị mặc định trong mã |
| --- | --- |
| Máy chủ và cổng | `127.0.0.1:3307` |
| Database | `iot_db` |
| Tài khoản | `root` |
| Mật khẩu | `root`, nếu chưa ghi đè bằng `DB_PASSWORD` |

Nếu bạn đã đặt mật khẩu MySQL riêng trong Laragon, đặt `DB_PASSWORD` theo mật khẩu đó trước khi chạy Flask. Xem thêm [cấu hình Laragon](KET_NOI_LARAGON.md).

## 2. Mở web và đăng nhập quản trị

- **Web công khai** mở tại [127.0.0.1:5000](http://127.0.0.1:5000/), dùng trực tiếp.
- **Web quản trị** mở tại [127.0.0.1:5000/admin](http://127.0.0.1:5000/admin). Tên đăng nhập đã cấu hình là **`admin`**. Dùng mật khẩu quản trị đã đặt trước đó.
- Khi mở web từ điện thoại cùng Wi-Fi, dùng địa chỉ LAN của máy chạy Flask. Địa chỉ Wi-Fi lúc kiểm tra là [192.168.1.24:5000](http://192.168.1.24:5000/). Nếu mạng đổi IP, chạy `ipconfig` trên máy tính và lấy dòng **IPv4 Address** của Wi-Fi.

Mật khẩu quản trị hiện chỉ có bản băm trong cấu hình. Nếu đã quên, đặt mật khẩu mới bằng lệnh sau, nhập lại để xác nhận rồi khởi động lại Flask. Mật khẩu cần ít nhất 12 ký tự. Các phiên quản trị cũ sẽ hết hiệu lực.

```powershell
python tool/manage_admin.py --username admin --replace
```

Xem thêm [hướng dẫn quản trị](QUAN_TRI.md).

### 8 trạm ảo quanh trạm thật

Khi mới có 1 ESP32 thật, có thể bật thêm 8 trạm ảo `ESP32_11` … `ESP32_18`. Các trạm này:
- rải lộn xộn quanh trạm thật, cách khoảng 450 m tới 1,2 km (vẫn trong bán kính 2 km mà chỉ đường dùng), và tự đi theo khi trạm thật đổi chỗ;
- khi trạm thật đang bật (có số đo trong 2 phút), nhiệt độ và độ ẩm bám theo trạm thật, mỗi trạm lệch nhẹ (±0,6 °C, ±2,5 %). Khi trạm thật tắt thì lấy Open-Meteo tại vị trí từng trạm (gọi lại sau mỗi 10 phút);
- UV và mưa lấy của trạm thật nếu cảm biến đó hoạt động, không thì lấy Open-Meteo;
- gửi bản tin giống firmware, đủ trạng thái phần cứng (SHT31, OLED, SIM 4G, GPS, UV, mưa, bụi);
- hiện trên app và web như trạm thật, kể cả cảnh báo trực tiếp;
- không gửi Telegram/Zalo, và không được dùng khi huấn luyện lại LSTM.

**Cách 1 – chạy cùng Flask (mặc định trên máy này):** đặt `VIRTUAL_DEVICES=1` trong `backend/.env` rồi khởi động lại Flask. Đặt `0` để tắt. Các tùy chọn khác:

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `VIRTUAL_AROUND` | trạm thật mới nhất | mã trạm thật làm tâm, ví dụ `ESP32_01` (mã trạm ảo bị bỏ qua) |
| `VIRTUAL_RADIUS_M` | `1200` | khoảng cách xa nhất tới trạm thật (m), 100–5000 |
| `VIRTUAL_INTERVAL` | `30` | số giây giữa 2 lượt gửi, 5–100 (quá 120 giây trạm hiện offline) |
| `VIRTUAL_CENTER` | (trống) | tâm cố định `vĩ_độ,kinh_độ`, không theo trạm thật |

Giá trị sai (chữ, số âm, ngoài khoảng) không làm Flask dừng: Flask ghi cảnh báo vào log rồi dùng giá trị mặc định hoặc giá trị gần nhất trong khoảng.

**Cách 2 – chạy riêng** trong một cửa sổ PowerShell khác:

```powershell
python tool/virtual_devices.py
```

Thêm `--around ESP32_01`, `--radius 2000` hoặc `--center 10.97,106.68` nếu cần. `--off` ẩn trạm ảo khỏi bản đồ; `--purge` xóa hẳn trạm ảo (kể cả các trạm `VIRTUAL_` đời cũ) cùng số đo của chúng.

Chỉ một nơi được gửi trạm ảo tại một thời điểm (khóa MySQL `GET_LOCK`). Nếu Flask đang chạy với `VIRTUAL_DEVICES=1` mà mở thêm `tool/virtual_devices.py`, tool sẽ báo "đang gửi ở nơi khác" và chờ; khi Flask tắt, tool tự gửi tiếp. Số đo không bị ghi trùng.

Kết quả kiểm thử nghiệm thu: [KIEM_THU_THIET_BI_AO.md](KIEM_THU_THIET_BI_AO.md).

## 3. Cài app Android và kết nối

1. Chép file [`app-release.apk`](build/app/outputs/flutter-apk/app-release.apk) vào điện thoại Android, rồi mở file để cài. Nếu chưa có file này, đóng gói lại theo mục bên dưới.
2. Kết nối điện thoại và máy tính chạy Flask vào cùng Wi-Fi.
3. Mở **HeatWatch**, bấm biểu tượng **Kết nối máy chủ** ở góc trên bên phải. Nhập `http://192.168.1.24:5000` hoặc IP LAN hiện tại của máy tính, rồi bấm **Kết nối**. Trên Android Emulator, dùng `http://10.0.2.2:5000`.
4. App dùng trực tiếp, không cần tài khoản. Mở **Thời tiết**, **Bản đồ** hoặc **Cảnh báo** để kiểm tra dữ liệu; danh sách điểm đo nằm dưới bản đồ. Ô địa chỉ máy chủ có hiệu lực trong phiên app hiện tại.

### Đóng gói lại APK từ mã nguồn

Từ thư mục `he_thong_nong_buc`, chạy:

```powershell
flutter pub get
powershell -NoProfile -ExecutionPolicy Bypass -File tool/check_flutter.ps1 -Task release-apk
```

Sau khi đóng gói thành công, file cài nằm ở `build/app/outputs/flutter-apk/app-release.apk`.
