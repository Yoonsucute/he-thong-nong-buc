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
- khi trạm thật đang bật (có số đo trong 2 phút), nhiệt độ và độ ẩm bám theo trạm thật, mỗi trạm lệch nhẹ (±0,6 °C, ±2,5 %). **Khi trạm thật tắt thì các trạm mô phỏng dừng gửi** (không lấy Open-Meteo, không dùng số mặc định), bật lại trạm thật thì chạy tiếp;
- mưa lấy của trạm thật;
- gửi bản tin giống firmware, đủ trạng thái phần cứng (SHT31, OLED, SIM 4G, GPS, mưa, bụi);
- luôn hiện là "Trạm mô phỏng 11…18" (ghim rỗng, vùng nhạt), không vào danh sách cảnh báo, chuông hay cảnh báo trực tiếp; thời tiết chỉ lấy trạm mô phỏng khi không có trạm thật trong 3 km và ghi rõ "theo trạm mô phỏng";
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

Kết quả kiểm thử nghiệm thu: [docs_archive/KIEM_THU_THIET_BI_AO.md](docs_archive/KIEM_THU_THIET_BI_AO.md).

### Mở app Flutter trên Chrome (bản chạy nhanh)

Không dùng `flutter run -d chrome` để demo: đó là bản debug, mở mất gần 1 phút và giật. Build bản release một lần, rồi mở bằng máy chủ tĩnh:

```powershell
.\tool\check_flutter.ps1 web
python -m http.server 8080 --bind 127.0.0.1 --directory build/web
```

Mở [localhost:8080](http://localhost:8080/) (dùng `localhost`, không dùng `127.0.0.1`, vì Flask chỉ cho phép địa chỉ này gọi API). App hiện dữ liệu sau khoảng nửa giây. Sửa mã Flutter thì build lại bằng lệnh đầu rồi tải lại trang.

### Trợ lý giọng nói (nút mic)

Bấm nút **mic** ở góc dưới bên phải rồi nói, app tự làm luôn. Ví dụ:

| Câu nói | App làm gì |
| --- | --- |
| "Tìm đường tránh nóng đến chợ Bến Thành" | Mở Bản đồ, lấy vị trí của bạn làm điểm đi, điền điểm đến, tìm đường |
| "Chỉ đường từ chợ Thủ Dầu Một đến chợ Bến Thành" | Như trên, với điểm đi bạn nói |
| "Thời tiết ở Đà Lạt", "Hôm nay có nóng không" | Mở tab Thời tiết ở nơi đó, hoặc ở chỗ bạn |
| "Mở bản đồ", "Có cảnh báo gì không", "Mở cài đặt", "Tôi đang ở đâu" | Mở tab tương ứng hoặc định vị bạn |
| "Tôi đang ở Quận 1 muốn tới Quận 3", "Về Bến Tre", "Đường nào đến chợ Bến Thành ít mưa nhất" | Tìm đường, điểm đi là nơi bạn nói (nếu có) |
| "Trạm nào nóng nhất", "Có bao nhiêu trạm", "Trạm ESP32_01" | Đọc số đo trạm |
| "Tìm đường đi làm", "Về nhà" | Hỏi lại địa chỉ cụ thể, vì app chưa biết nhà hay nơi làm của bạn |

#### Dẫn đường và trò chuyện

Sau khi tìm đường, trợ lý hỏi "Bạn muốn bắt đầu dẫn đường không?". Nói "có" (hoặc bấm **Bắt đầu dẫn đường** dưới các tuyến) để bắt đầu. Thanh màu xanh ở đầu tab Bản đồ hiện chỗ rẽ tiếp theo, quãng đường và thời gian còn lại; app đọc to trước mỗi chỗ rẽ và khi phía trước có mưa hoặc nóng.

| Trong lúc đi, nói | Trợ lý làm gì |
| --- | --- |
| "Còn bao xa", "Bao lâu nữa tới" | Đọc quãng đường và thời gian còn lại |
| "Rẽ đâu tiếp", "Bước tiếp theo là gì" | Đọc chỗ rẽ tiếp theo |
| "Phía trước có mưa không", "Đằng trước có nóng không" | Đọc khả năng mưa / độ nóng trên đoạn sắp tới |
| "Mình đi đúng đường chưa" | Trả lời; nếu đang lệch thì tìm đường mới |
| "Tôi đi sai đường rồi", "Tìm đường khác" | Tìm tuyến mới từ chỗ bạn đang đứng |
| "Dừng dẫn đường", "Thôi không đi nữa" | Dừng |

- Đi lệch khỏi tuyến hơn khoảng 40 m thì app tự báo và tìm đường mới, không cần nói gì. Đi ngược hướng thì app nhắc quay đầu.
- **Tắt màn hình hoặc mở app khác vẫn dẫn đường** (Android, iPhone): app vẫn nhận GPS, đọc chỗ rẽ và tìm đường mới khi đi lệch. Trên Android có thông báo "Đang dẫn đường đến …" ghi chỗ rẽ tiếp theo; bấm vào để quay lại app. Vuốt tắt hẳn app hoặc bấm **Dừng** thì ngừng dẫn đường. Trên web (trình duyệt) thì phải để trang mở.
- Nói "tìm đường" mà chưa nói đi đâu thì trợ lý hỏi lại "Bạn muốn đi đến đâu?" và tự nghe tiếp câu trả lời.

- Nói xong thì ngừng khoảng 3 giây, hoặc bấm nút dừng. App đọc câu trả lời bằng giọng tiếng Việt.
- Trên máy tính, dùng Chrome hoặc Edge và cho phép trang dùng micro. Trình duyệt không nhận được giọng nói thì gõ lệnh vào ô bên dưới nút mic.
- Địa điểm được tìm bằng OpenStreetMap. Tên nó không biết (ví dụ "Đại học Thủ Dầu Một") sẽ báo không tìm thấy; nói tên phổ biến hơn hoặc thêm tỉnh/thành.
- **Hiểu câu nói tự do bằng Gemini (miễn phí, khuyên dùng):** vào https://aistudio.google.com, đăng nhập Google, bấm **Get API key** → **Create API key**. Mở `backend/.env`, điền `GEMINI_API_KEY=<khóa vừa tạo>` (không dán khóa vào chat hay gửi cho ai), lưu, khởi động lại Flask. Kiểm tra: mở `http://127.0.0.1:5000/api/assistant/status`, thấy `"provider": "gemini"` là được. Đo độ chính xác: `python tool/eval_assistant.py` (thêm `--model gemini-3.8-flash` để so). Hạn mức gói miễn phí xem trong AI Studio (mục Usage / Rate limit); hết hạn mức thì trợ lý tự dùng bộ luật.
- **Hoặc dùng Claude (trả phí):** đặt `ANTHROPIC_API_KEY` trong `backend/.env` (lấy khóa ở console.anthropic.com), hoặc chạy `ant auth login` rồi đặt `ASSISTANT_AI=1`. Sau đó khởi động lại Flask. Khi đó trợ lý dùng Claude để hiểu câu nói thoải mái hơn và trả lời câu hỏi về số đo. Không có khóa, máy chủ dùng bộ hiểu lệnh tiếng Việt có sẵn cho các câu như bảng trên. Muốn nhanh và rẻ hơn thì đặt `ASSISTANT_MODEL=claude-haiku-5-5`.

### Nhận cảnh báo qua Zalo / Telegram

**Người quản trị làm một lần** (mã bot là mã bí mật, không đưa lên git):

1. Telegram: nhắn @BotFather lệnh `/newbot`, đặt tên, nhận mã dạng `123456:ABC...`.
2. Zalo: vào https://bot.zaloplatforms.com, tạo Zalo Bot, lấy mã bot. Lấy thêm đường dẫn mở chat với bot nếu có.
3. Điền vào `backend/.env`: `TELEGRAM_BOT_TOKEN=...`, `ZALO_BOT_TOKEN=...`, `ZALO_BOT_LINK=...` (có kênh nào điền kênh đó), rồi khởi động lại Flask. Log sẽ có dòng "Đã bật bot Telegram nhận mã liên kết".

**Người dùng** (chỉ việc nhận tin Zalo/Telegram cần tài khoản; thời tiết, bản đồ, tìm đường, dẫn đường, trợ lý, tab Cảnh báo và thông báo nền dùng không cần đăng nhập):

1. **Đăng ký:** tab **Cài đặt** → thẻ **Tài khoản** → **Đăng ký**. Nhập số điện thoại (0912 345 678, +84 912 345 678 hay 84912345678 đều được; máy chủ chuẩn hóa về 0912345678), mật khẩu ít nhất 8 ký tự và nhập lại. Mỗi số chỉ đăng ký một lần. Không cần email, họ tên hay tuổi.
2. **Kết nối:** mở app lần đầu, sau hộp xin quyền vị trí app hỏi "Nhận cảnh báo qua Zalo hoặc Telegram?". Chọn **Nhận qua Telegram** / **Nhận qua Zalo** (chưa đăng nhập thì app mở màn đăng nhập/đăng ký trước, xong tự quay lại bước kết nối) hoặc **Để sau**. Cũng làm được ở tab **Cài đặt** → thẻ **Cảnh báo qua Zalo / Telegram** → **Kết nối**.
3. App hiện mã 6 số (hạn 10 phút). Telegram: bấm **Mở Telegram** rồi **Bắt đầu** (Start), mã tự gửi. Zalo: mở chat với bot rồi gửi mã (bấm **Chép mã** để dán).
4. App báo "Đã kết nối". Một tài khoản kết nối được cả Telegram và Zalo; kết nối gắn với tài khoản, đăng nhập máy khác vẫn thấy. Khi trạm thật thấy chỉ số nóng bức ≥ 41 °C (mức "Nguy hiểm" theo thang NOAA; đổi bằng `ALERT_HEAT_INDEX` trong `backend/.env`, ví dụ `ALERT_HEAT_INDEX=32` khi demo rồi khởi động lại Flask), bot nhắn cho mọi tài khoản đã kết nối, kèm tên trạm, khu vực và giờ đo (tối đa 1 tin mỗi 30 phút mỗi trạm). Bụi chưa hiệu chuẩn nên chưa gửi cảnh báo bụi.
5. Thẻ **Cảnh báo qua Zalo / Telegram** có **Tắt** và **Gửi tin thử**; cũng có thể nhắn "dừng" cho bot. Thẻ **Tài khoản** có **Đổi mật khẩu**, **Đăng xuất**, **Xóa tài khoản** (xóa luôn các kết nối Telegram/Zalo của tài khoản). Đổi mật khẩu hoặc xóa tài khoản làm mọi phiên đăng nhập cũ hết hiệu lực; phiên đăng nhập hết hạn sau 30 ngày.

**Quên mật khẩu:**

- Màn đăng nhập → **Quên mật khẩu?** → nhập số điện thoại → **Gửi mã**. Nếu tài khoản đã kết nối Telegram/Zalo, bot gửi mã 6 số (hạn 10 phút, sai 5 lần thì mã bị hủy; tối đa 3 lần xin mã mỗi 15 phút). Nhập mã và mật khẩu mới hai lần. App luôn báo cùng một câu dù số đó có tài khoản hay không.
- Tài khoản chưa kết nối kênh nào: liên hệ quản trị viên. Quản trị viên vào `/admin` → **Người dùng** → **Đặt lại mật khẩu**; hộp thông báo hiện mật khẩu tạm **một lần** để đọc cho người dùng. Lần đăng nhập đầu bằng mật khẩu tạm, app bắt đặt mật khẩu mới rồi mới dùng tiếp.
- Trang **Người dùng** chỉ hiện số đã che (039\*\*\*\*111), bấm **Xem số** mới hiện đủ; có **Khóa** / **Mở khóa** tài khoản (khóa thì đăng xuất mọi máy).

Đăng nhập sai 10 lần (theo số điện thoại hoặc theo địa chỉ IP) thì bị chặn 15 phút. Máy chủ chưa có mã bot thì app không hỏi, và thẻ trong Cài đặt ghi "Máy chủ chưa cài bot".

**Kết nối cũ (trước khi có tài khoản):** kết nối gắn theo máy trong `backend/instance/notify_subscribers.json` không còn dùng (lúc chuyển có 2 kết nối: 1 Telegram, 1 Zalo, cùng một máy). Người dùng cần đăng nhập rồi kết nối lại. Tệp cũ vẫn giữ, không bị xóa.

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
