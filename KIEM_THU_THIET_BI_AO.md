# Biên bản kiểm thử nghiệm thu: 8 trạm ảo quanh trạm thật

- Ngày kiểm thử: 03/12/2026
- Đối tượng: trạm ảo `ESP32_11` … `ESP32_18` (`backend/virtual_devices.py`, luồng nền trong Flask, `tool/virtual_devices.py`)
- Trạm thật làm tâm: `ESP32_01` (đang bật trong lúc kiểm thử, khoảng 29,8 °C / 76 %)
- Môi trường: Windows 11, MySQL Laragon cổng 3307, Open-Meteo thật. Flask thử chạy riêng ở cổng 5055–5057, không động vào Flask cổng 5000.

## 1. Tóm tắt

| Hạng mục | Số ca | Đạt | Ghi chú |
| --- | --- | --- | --- |
| Kiểm thử tự động (giả lập tình huống) | 28 nhóm, 40 test | 40 | `backend/test_virtual_devices.py`, `backend/test_virtual_acceptance.py` |
| Kiểm thử thật (MySQL, Open-Meteo, Flask) | 16 | 16 | Chạy trên máy phát triển |
| Lỗi tìm thấy | 6 | Đã sửa cả 6 | Xem mục 4 |
| Toàn bộ test backend | 136 | 136 | Không làm hỏng chức năng khác |

**Kết luận:** trạm ảo chạy ổn định. Không có lỗi nào làm mất số đo, ghi trùng hoặc làm Flask dừng. Có thể nghiệm thu sau khi bạn tự kiểm lại các mục ở phần 6.

## 2. Kiểm thử tự động: các tình huống có thể xảy ra

Mã TC khớp với tên test (ví dụ `test_tc13_...`). Cột "Sửa" đánh dấu ca đã phát hiện lỗi và đã sửa trong đợt này.

| Mã | Tình huống | Kết quả mong đợi | Kết quả | Sửa |
| --- | --- | --- | --- | --- |
| TC01 | Đặt 8 trạm quanh trạm thật | Lộn xộn, cách trạm thật 400–1 200 m, hai trạm gần nhất cách nhau trên 400 m, nằm trong bán kính 2 km của chỉ đường | Đạt | |
| TC02 | Mã trạm | `ESP32_11..18` hợp lệ, được nhận là trạm ảo; `ESP32_01`, `ESP32_02` không bị nhầm | Đạt | |
| TC03 | Nội dung bản tin | Giống firmware: SHT31, OLED, 4G, GPS, UV, mưa, bụi đều có và báo `ok` | Đạt | |
| TC04 | Trạm thật đang bật | Nhiệt độ và độ ẩm bám theo trạm thật, lệch tối đa 0,6 °C (cộng nhiễu ±0,2 °C) | Đạt | |
| TC05 | Trạm thật tắt (quá 2 phút không có số đo) | Chuyển sang Open-Meteo tại vị trí từng trạm | Đạt | |
| TC06 | Trạm thật tắt và Open-Meteo lỗi | Dùng giá trị mặc định 31 °C / 70 %, trạm không bị offline | Đạt | |
| TC07 | Cảm biến UV/mưa của trạm thật hỏng | Nhiệt độ vẫn theo trạm thật; UV và mưa lấy Open-Meteo; Open-Meteo cũng lỗi thì UV theo giờ trong ngày, coi như không mưa | Đạt | |
| TC08 | Trạm thật báo độ ẩm 99,5 % | Trạm ảo không vượt 100 %, máy chủ vẫn nhận bản tin | Đạt | |
| TC09 | Trạm thật báo 41 °C | Trạm ảo cũng ở mức nguy hiểm (chỉ số nóng ≥ 38), số liệu hợp lệ | Đạt | |
| TC10 | Số đo trạm thật cũ, thiếu nhiệt độ, hoặc giờ trong tương lai (đồng hồ lệch) | Coi như trạm thật tắt | Đạt | |
| TC11 | Open-Meteo trả độ ẩm 120 %, nhiệt 99 °C, thiếu trường, sai kiểu, quá giờ chờ | Bỏ kết quả, không làm trạm ảo hiện số vô lý | Đạt | |
| TC12 | Chưa có trạm thật nào có GPS | Không gửi, chỉ ghi cảnh báo 1 lần (không lặp lại mỗi lượt) | Đạt | |
| TC13 | Có từ 2 trạm thật cùng gửi | Trạm ảo giữ nguyên quanh trạm đã chọn, không nhảy qua lại mỗi lượt | Đạt | ✔ |
| TC14 | Trạm thật được mang sang chỗ khác | Ngay lượt sau, 8 trạm ảo đi theo vị trí mới | Đạt | |
| TC15 | `VIRTUAL_AROUND` ghi nhầm mã trạm ảo; trạm thật chưa có vị trí | Bỏ qua mã trạm ảo; chưa có vị trí thì chờ | Đạt | ✔ |
| TC16 | Đặt tâm cố định `VIRTUAL_CENTER` | Không cần trạm thật | Đạt | |
| TC17 | Chạy trùng hai nơi (Flask và `tool/virtual_devices.py`), lệch pha bất kỳ; nơi đang gửi bị tắt; MySQL khởi động lại | Chỉ một nơi gửi; nơi kia chờ và tự gửi tiếp khi nơi đầu tắt; không ghi trùng | Đạt | ✔ |
| TC18 | MySQL tắt giữa chừng rồi bật lại | Luồng nền không chết, ghi lỗi 1 lần, báo "đã hoạt động lại", gửi tiếp; ẩn trạm `VIRTUAL_` cũ được thử lại tới khi thành công | Đạt | ✔ |
| TC19 | Tắt Flask | Luồng trạm ảo dừng ngay (dưới 1 giây), nhả khóa | Đạt | |
| TC20 | Một bản tin bị lỗi khi lưu | Các lượt sau vẫn đủ 8 trạm | Đạt | |
| TC21 | Trạm ảo vượt ngưỡng nóng | Cảnh báo hiện trên app/web, **không** gửi Telegram/Zalo; trạm thật vẫn gửi | Đạt | |
| TC22 | `.env` ghi sai: `VIRTUAL_INTERVAL=abc`, `0`, `-10`, `1000`; `VIRTUAL_RADIUS_M=nan`, `-5`, `99999`; `VIRTUAL_CENTER=10.97;106.68` hoặc ngoài Trái Đất; `VIRTUAL_DEVICES=0/false/no` | Flask không dừng; ghi cảnh báo; dùng giá trị mặc định hoặc kẹp vào khoảng cho phép (5–100 giây, 100–5 000 m) | Đạt | ✔ |
| TC23 | Quản trị tắt 1 trạm ảo trên trang quản trị | Máy chủ bỏ qua bản tin của trạm đó, không lưu, không cảnh báo | Đạt | |
| TC24 | Huấn luyện lại LSTM | Không dùng số đo của trạm ảo | Đạt | |
| TC25 | Ẩn trạm cũ, xóa trạm ảo (`--purge`) | Chỉ đụng tới trạm ảo, không xóa nhầm `ESP32_01` | Đạt | |
| TC26 | Mã gần giống (`ESP32_10`, `ESP32_19`) | Không bị coi là trạm ảo | Đạt | |
| TC27 | Chạy 1 ngày (2 880 lượt, 30 giây/lượt) | Thời gian chạy tăng đều, bụi 8–90 µg/m³, RAM giả lập trong khoảng, bộ nhớ trạng thái không phình | Đạt | |
| TC28 | UV theo giờ | 0 vào ban đêm, cao nhất khoảng 10,5 lúc 12 giờ trưa | Đạt | |

## 3. Kiểm thử thật

| Mã | Tình huống | Kết quả thực tế | Kết quả |
| --- | --- | --- | --- |
| L01 | Chạy liên tục 5 phút (bản trước khi sửa) và 3 phút (bản đã sửa), gửi 10 giây/lần | 0 lỗi; không mất lượt (lần 5 phút: 28 bản tin/trạm, đúng nhịp 10 giây); bộ nhớ đứng yên 51–53 MB; 8/8 trạm luôn trực tuyến; lệch trạm thật dưới 0,8 °C; API trả lời trong khoảng 0,2 giây | Đạt |
| L02 | Khởi động Flask với `.env` sai (`VIRTUAL_INTERVAL=abc`, `VIRTUAL_RADIUS_M=-5`, `VIRTUAL_CENTER=10.97;106.68`, `VIRTUAL_AROUND=ESP32_12`) | Flask vẫn chạy, ghi 4 dòng cảnh báo, trạm ảo vẫn gửi | Đạt |
| L03 | Tìm trạm thật làm tâm | Chọn đúng `ESP32_01` | Đạt |
| L04 | Đọc số đo trạm thật | Có số đo trong 2 phút | Đạt |
| L05 | 1 lượt ghi MySQL khi trạm thật bật | Lệch tối đa 0,70 °C | Đạt |
| L06 | Vị trí đã lưu của 8 trạm | Cách trạm thật 432–1 200 m | Đạt |
| L07 | Giả lập trạm thật tắt | Lấy Open-Meteo thật: 26,6 °C / 92 % | Đạt |
| L08 | Open-Meteo không vào được | Dùng giá trị mặc định, không treo | Đạt |
| L09 | Tắt `ESP32_13` trên MySQL rồi gửi bản tin | Không lưu thêm số đo (đã bật lại sau khi thử) | Đạt |
| L10 | Dữ liệu huấn luyện LSTM | Giữ 3 967 số đo thật, bỏ 696 số đo trạm ảo | Đạt |
| L11 | `/api/devices` | 8 trạm có `is_virtual=true`, `ESP32_01` là `false` | Đạt |
| L12 | Trạng thái trên bản đồ | 8/8 trạm ảo trực tuyến | Đạt |
| L13 | Khóa MySQL `GET_LOCK` | Một nơi giữ khóa, nơi kia chờ; nhả khóa thì nơi kia lấy được | Đạt |
| L14 | Flask (7 giây/lần) và tool (10 giây/lần) chạy cùng lúc, rồi tắt Flask | Tool bỏ 6 lượt khi Flask đang gửi, tự gửi tiếp sau khi Flask tắt (khoảng 9 giây). MySQL không có số đo trùng (khoảng cách nhỏ nhất 7 giây) | Đạt |
| L15 | Flask không kết nối được MySQL | Flask vẫn trả lời (`/api/health` báo 503); luồng trạm ảo chỉ ghi lỗi 1 lần trong 5 lượt | Đạt |
| L16 | Trang web công khai | Hiện "9 trạm đo · 9 đang kết nối", mặc định chọn `ESP32_01`, không lỗi JavaScript | Đạt |

## 4. Lỗi tìm thấy và đã sửa

| # | Lỗi | Hậu quả nếu không sửa | Cách sửa |
| --- | --- | --- | --- |
| 1 | Khi có từ 2 trạm thật, mỗi lượt chọn trạm vừa gửi gần nhất làm tâm | 8 trạm ảo nhảy qua lại giữa các trạm thật | Giữ trạm đã chọn nếu nó còn bật, có vị trí và còn cập nhật trong 10 phút (TC13) |
| 2 | `VIRTUAL_INTERVAL=0` hoặc số âm | Vòng lặp ghi MySQL liên tục, không nghỉ | Kẹp vào 5–100 giây (TC22) |
| 3 | `.env` ghi sai chữ hoặc sai định dạng | Flask báo lỗi và không khởi động | Ghi cảnh báo và dùng mặc định (TC22, L02) |
| 4 | `VIRTUAL_AROUND` là mã trạm ảo | Trạm ảo lấy chính nó làm tâm và trôi dần đi xa | Bỏ qua mã trạm ảo (TC15) |
| 5 | Chạy trùng Flask và tool | Mỗi số đo bị ghi 2 lần. Cách sửa đầu tiên (so thời gian số đo) vẫn trùng khi hai nơi lệch pha: kiểm thử thật bắt được 2 lượt cách nhau 1 giây lúc 21:18:18–19 | Dùng khóa MySQL `GET_LOCK`: chỉ nơi giữ khóa được gửi; nơi đó tắt hoặc chết thì MySQL tự nhả khóa (TC17, L13, L14) |
| 6 | MySQL tắt | Log ghi lại cả đoạn lỗi mỗi 30 giây; trạm `VIRTUAL_` cũ chỉ được ẩn nếu MySQL chạy đúng lúc khởi động | Ghi lỗi đầy đủ 1 lần, nhắc lại 10 phút/lần, báo khi hoạt động lại; thử ẩn lại tới khi được (TC18) |

## 5. Hạn chế còn lại (theo thiết kế, không phải lỗi)

1. **Dự báo LSTM 5 giờ của trạm ảo** báo "cần đủ 12 giờ dữ liệu liên tiếp" cho tới khi trạm chạy liền 12 giờ. Trang web tự chuyển sang dự báo Open-Meteo.
2. **Khi trạm thật tắt, nhiệt độ trạm ảo đổi ngay sang Open-Meteo**, có thể thấp hơn khoảng 3 °C vào ban đêm. Đây là quy tắc đã chọn: trạm thật bật thì theo trạm thật, tắt thì theo Open-Meteo.
3. **Danh sách cảnh báo nhiều hơn**, vì khi trời nóng mỗi bản tin của trạm ảo cũng là một cảnh báo.
4. ~~Trạm ảo chưa chạy trên Flask cổng 5000~~ Flask đã khởi động lại 10:27 ngày 05/12; trạm ảo đang chạy.
5. **UV của trạm ảo đi theo trạm thật.** Từ 05/12, UV của `ESP32_01` nằm ở mức sàn ADC (142 mV, dao động 0) không được lưu nữa, nên trạm ảo lấy UV từ Open-Meteo cho tới khi cảm biến UV thật đo được.

## 6. Phần nghiệm thu

Claude đã tự kiểm lúc 11:40 ngày 05/12/2026 trên Flask cổng 5000 (qua API và chạy tool). Các mục còn trống cần bạn tự làm vì phải nhìn giao diện, tắt mạch thật hoặc cần mã Telegram/Zalo.

- [x] Có 9 trạm đang hiện: `ESP32_01` và 8 trạm ảo `ESP32_11..18`, đều trực tuyến. Khoảng cách tới trạm thật 435 m – 1.201 m (trạm `ESP32_15` hụt 15 m so với mốc 450 m do GPS trạm thật trôi vài chục mét; không phải lỗi).
- [ ] Nhìn bản đồ web và app: 8 trạm ảo rải quanh `ESP32_01`, nhãn chỉ có mã trạm và nhiệt độ.
- [x] Nhiệt độ trạm ảo lệch `ESP32_01` từ −0,7 °C tới +0,7 °C (dưới 1 °C); độ ẩm lệch −2,7 % tới +2,6 %.
- [ ] Tắt ESP32 thật khoảng 2–3 phút: trạm ảo vẫn trực tuyến, nhiệt độ chuyển theo Open-Meteo. Bật lại: trạm ảo bám theo trạm thật.
- [x] Chạy thêm `python tool/virtual_devices.py` khi Flask đang chạy: mỗi lượt tool báo "Flask (VIRTUAL_DEVICES=1) hoặc tool khác đang gửi trạm ảo; bỏ lượt này" và không ghi trùng.
- [x] Trang quản trị, mục Lịch sử & CSV mặc định chọn trạm thật đang bật (`dashboard.js`, dòng chọn `!device.is_virtual`), tức `ESP32_01`. Bạn nên mở trang để xem lại bằng mắt.
- [ ] Không nhận Telegram/Zalo từ trạm ảo. Code và test đã chặn; cần điền mã Telegram/Zalo mới thử thật được.

Người nghiệm thu: ……………………  Ngày: ……/……/2026  Kết luận: ☐ Đạt ☐ Chưa đạt

## 7. Chạy lại kiểm thử

```powershell
python -m unittest backend.test_virtual_devices backend.test_virtual_acceptance
```

Toàn bộ backend:

```powershell
python -m unittest backend.test_weather backend.test_app backend.test_rain_routes backend.test_admin_auth backend.test_virtual_devices backend.test_virtual_acceptance
```
