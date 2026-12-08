# Báo cáo thử luồng người dùng

Ngày thử: 07/12/2026, nhánh `tro-ly-giong-noi` (commit `aba5e75`). Máy chủ Flask chạy ở cổng 5000, app web (bản release) ở cổng 8080.

Các case chưa đạt được ghi trong [TIEN_DO_DU_AN.md](TIEN_DO_DU_AN.md). **Cùng ngày đã sửa hết; xem mục 6 "Sau khi sửa".**

## 1. Tóm tắt

| Phần thử | Kết quả |
|---|---|
| Test tự động backend (11 bộ) | 239/239 đạt |
| Test tự động Flutter | 194/194 đạt |
| Trợ lý: 108 câu nói mới, không có trong bộ test | 92 đúng, **16 sai** |
| API thật của máy chủ | 26/29 đạt. 3 cái còn lại không phải lỗi code (xem mục 3) |
| Luồng trên app web | Luồng chính chạy hết. Còn **6 điểm** cần sửa (xem mục 4) |

## 2. Trợ lý: câu nói người dùng hay dùng

Chạy bằng luật (máy chủ chưa có mã Claude: `/api/assistant/status` trả `ai: false`). Giờ hiện tại giả định là 13:10.

| Nhóm | Đúng |
|---|---|
| Tìm đường | 18/20 |
| Giờ khởi hành | 8/14 |
| Thời tiết | 12/13 |
| Hỏi trạm đo | 2/5 |
| Mở màn hình | 9/9 |
| Định vị | 4/4 |
| Hỏi về tuyến vừa tìm | 9/10 |
| Đang dẫn đường | 14/15 |
| Yêu cầu ngoài app | 7/9 |
| Trò chuyện | 9/9 |

### Các câu sai

| # | Câu nói | Trợ lý làm | Cần làm |
|---|---|---|---|
| 1 | dẫn mình đến bệnh viện Chợ Rẫy | "Mình chưa hiểu" | Tìm đường đến "bệnh viện Chợ Rẫy" (chưa biết động từ "dẫn … đến") |
| 2 | how do I get to Landmark 81 | "Sorry, I didn't understand" | Tìm đường đến "Landmark 81" |
| 3 | khoảng 15 phút nữa mình đi Landmark 81 | "Mình chưa hiểu" | Tìm đường, khởi hành sau 15 phút |
| 4 | 4 giờ chiều nay đi chợ Bến Thành | "Mình chưa hiểu" | Tìm đường, khởi hành 16:00 |
| 5 | chiều nay 5 giờ về Thủ Dầu Một | "Mình chưa hiểu" | Tìm đường, khởi hành 17:00 |
| 6 | hai tiếng nữa đi chợ Lớn | "Mình chưa hiểu" | Tìm đường, khởi hành sau 2 giờ |
| 7 | tìm đường đến Suối Tiên lúc 2 rưỡi chiều | Tìm đường nhưng **đi ngay** | Khởi hành 14:30 (chưa hiểu "2 rưỡi" khi thiếu chữ "giờ") |
| 8 | leave for Ben Thanh market at 3:30 pm | "Sorry, I didn't understand" | Tìm đường, khởi hành 15:30 (chưa biết "leave for") |
| 9 | is it hot in Da Nang | Xem thời tiết ở "**Da**" | Xem thời tiết ở "Da Nang" |
| 10 | trạm nào đang nóng nhất | Mở bản đồ trạm | Trả lời luôn: ESP32_01, HI 44 |
| 11 | trạm nào mát nhất | Mở bản đồ trạm | Trả lời luôn: ESP32_02 |
| 12 | chỉ số nóng bức hiện tại | Xem thời tiết chỗ bạn | Đọc chỉ số nóng bức của trạm gần nhất |
| 13 | tuyến này dài bao nhiêu (đã có tuyến) | "Mình chưa hiểu" | "Tuyến dài 5,1 km, khoảng 14 phút" |
| 14 | đổi sang đến chợ Lớn (đang dẫn đường) | "Mình chưa hiểu" | Tìm lại đường đến "chợ Lớn" |
| 15 | phát nhạc Sơn Tùng | "Mình chưa hiểu" | Nói rõ trợ lý chỉ điều khiển được app HeatWatch |
| 16 | play some music | "Mình chưa hiểu" (**trả lời tiếng Việt**) | Từ chối bằng tiếng Anh |

Nhận xét:
- Lỗi lớn nhất là **câu nói giờ trước, nơi đến sau** (câu 3 đến 6). Trợ lý chỉ hiểu khi động từ "đi/tìm đường/về" đứng đầu câu.
- Câu 16 cho thấy cách đoán ngôn ngữ chưa nhận ra câu tiếng Anh ngắn có từ lạ ("play", "music").
- Khi có mã Claude, phần lớn các câu này có thể được Claude hiểu. Nhưng app cần chạy được cả khi không có mạng hoặc không có mã, nên vẫn nên bổ sung luật.

## 3. API thật của máy chủ

Đạt: health, danh sách trạm, số đo mới nhất, lịch sử, chỉ số mô hình, cảnh báo, môi trường quanh điểm, tìm địa chỉ (có và không có kết quả), tìm đường đi ngay / 2 giờ nữa / 4 giờ 59 phút nữa. Các yêu cầu sai bị từ chối đúng: 5 giờ 10 phút nữa, giờ đã qua, xe ô tô, câu rỗng, câu 301 ký tự. Còn lại: trợ lý (3 câu), giọng đọc tiếng Việt và tiếng Anh, kênh thông báo, trang web, trang quản trị.

Ba cái không đạt, đều không phải lỗi code:
- `/api/weather` cần tham số `point=lat,lon`. Bản thử gửi `lat`/`lon` nên bị 400. Đây là lỗi của bản thử.
- **Dự báo LSTM cho `ESP32_01` trả 422** vì trạm thật này mất kết nối từ 05/12 lúc 13:28, nên không đủ 17 giờ dữ liệu. Các trạm ảo `ESP32_11`, `ESP32_12` dự báo bình thường.
- Đường TP.HCM đến Hà Nội bị từ chối vì dài hơn 500 km. Đây là giới hạn cố ý.

## 4. Luồng trên app web (như người dùng)

Trong khung trình duyệt của Claude, micro và GPS bị chặn, nên câu nói được gõ vào khung chat.

### Chạy đúng
- Mở app: trợ lý chào, đọc bằng giọng máy chủ (mọi lệnh `/api/tts` trả 200).
- Gõ "tìm đường đến chợ Bến Thành 1 tiếng nữa": khung tìm đường tự điền nơi đến và giờ khởi hành (đúng 1 tiếng sau).
- Gõ "từ Thủ Dầu Một đến chợ Bến Thành 1 tiếng nữa": tự tìm xong, ra 2 tuyến (LSTM 11,1 %, Open-Meteo 88,9 %), trợ lý đọc kết quả kèm giờ khởi hành.
- Nói "bắt đầu dẫn đường", rồi "còn bao xa nữa" (đáp "Còn 36,0 km, khoảng 77 phút…"), rồi "dừng dẫn đường": cả ba chạy đúng.
- Tab Cảnh báo, tab Cài đặt và công tắc câu gọi "Xin chào HeatWatch" mở bình thường.

### Cần sửa
| # | Hiện tượng | Ảnh hưởng |
|---|---|---|
| a | Không lấy được GPS thì trợ lý dừng ở "Chưa lấy được vị trí của bạn…" và không hỏi lại "Bạn đang ở đâu?" | Người dùng phải tự gõ lại cả câu có "từ …" |
| b | Xem thời tiết ở nơi mới (vd. Huế) đôi khi bị 503 vì Open-Meteo trả chậm 10–20 giây, quá thời gian chờ. Thử lại thì được | Lần đầu hỏi thời tiết nơi mới hay báo lỗi |
| c | Khi (b) xảy ra, ô "Môi trường & Cảnh báo sức khỏe" vẫn giữ số của trạm cũ (ESP32_13, HI 46,7) dưới tiêu đề Huế | Hiển thị sai nơi |
| d | Thẻ "HIỆN TẠI" ở trang chủ vẫn hiện số đo cũ của ESP32_01 (34,6 °C, HI 46,7, "Nguy hiểm") lúc 21:50, chỉ ghi "Cập nhật lúc 13:28" mà không có ngày, dù số này đã cũ 2 ngày | Người dùng tưởng đang nguy hiểm thật |
| e | Lệnh "thời tiết ở Huế" chỉ mở tab và nói "Đang xem thời tiết ở Huế." mà không đọc nhiệt độ hay khả năng mưa | Chưa hoàn thành việc bằng giọng nói |
| f | Nút hình trợ lý đè lên nội dung thẻ tuyến đường | Lỗi giao diện nhỏ |

## 5. Chưa thử được

| Phần | Lý do |
|---|---|
| Micro, câu gọi "Xin chào HeatWatch" | Khung trình duyệt của Claude chặn micro. Cần thử trên Chrome/Edge thật và trên Android |
| Lấy vị trí GPS thật | Bị chặn trong khung trình duyệt |
| Trợ lý dùng Claude | Chưa có mã `ANTHROPIC_API_KEY` |
| Cảnh báo qua Telegram/Zalo | Chưa tạo bot và điền mã (người dùng tự làm) |
| Dự báo LSTM trạm thật | ESP32_01 mất kết nối từ 05/12 |
| Thông báo nền, dẫn đường trên điện thoại | Cần cài APK lên máy thật |
| Giọng nữ trên điện thoại thật | Cần máy thật |

## 6. Sau khi sửa (07/12/2026, tối)

| Phần thử | Trước | Sau |
|---|---|---|
| 108 câu nói mới | 92 đúng | **108/108 đúng** |
| Câu thêm, không có trong lượt thử đầu (28 câu) | — | Đúng hết, trừ "đi chơi" (không có nơi đến: trợ lý nói chưa hiểu, chấp nhận được) |
| Test tự động backend | 239 | **242/242 đạt** (thêm test câu sai, hỏi nơi đi, thử lại Open-Meteo) |
| Test tự động Flutter | 194 | **198/198 đạt**, 2 bỏ qua như cũ (thêm test hỏi nơi đi, đọc thời tiết, câu đọc thời tiết) |
| `flutter analyze` | sạch | sạch |
| API thật (máy chủ đã khởi động lại) | 26/29 | 30/33. Ba cái không đạt vẫn là đúng ý: LSTM trạm thật mất kết nối, đường dài hơn 500 km, và "4 giờ chiều nay" thử lúc 22:08 đã qua nên trợ lý hỏi lại giờ |
| Thời tiết nơi mới (Huế) | lúc được lúc 503 | 200 trong 0,5 giây |

Cách sửa:
- **Trợ lý** (`backend/voice_assistant.py`):
  - Hiểu câu có giờ đứng trước (`_LEAD_TIME`, `_route_after_time`) và "2 rưỡi" không có chữ "giờ".
  - Thêm động từ dẫn/đưa/chở, get to, leave for, heading for, đổi sang đến.
  - Không cắt "Nang" trong "Da Nang".
  - Trả lời trạm mát nhất, trạm nóng nhất (bỏ trạm mất kết nối) và chỉ số nóng bức của trạm gần nhất.
  - Trả lời câu hỏi độ dài tuyến.
  - Từ chối việc nghe nhạc.
  - Nhận ra thêm từ tiếng Anh để trả lời đúng ngôn ngữ.
  - Thêm câu chờ `origin` (hỏi nơi đi) kèm nơi đến và giờ đi.
- **Máy chủ** (`backend/rain_routes.py`): yêu cầu GET tới dịch vụ ngoài bị quá giờ hoặc rớt mạng thì thử lại một lần.
- **App**:
  - Không có GPS thì hỏi nơi đi (`RainRoutePanelState.missingOrigin`, `assistantAskOrigin`).
  - App chờ Open-Meteo tới 30 giây.
  - Ô môi trường bỏ ngay số của nơi cũ.
  - Thẻ "HIỆN TẠI" chỉ dùng số trạm đang kết nối; nếu chỉ còn số cũ thì ghi "Số đo cũ" kèm ngày giờ.
  - Lệnh thời tiết đọc luôn kết quả (`weatherSpeech`).
  - Gửi khoảng cách tới trạm cho trợ lý.
  - Chừa 96 px dưới trang cho nút trợ lý.

Còn lại: **chưa thử lại trên Chrome thật** vì tiện ích Claude in Chrome chưa kết nối lúc sửa xong. Các phần cần micro, GPS thật và điện thoại vẫn như mục 5.

## 7. Thử trên Chrome thật (07–08/12/2026)

Chrome thật của người dùng, qua tiện ích Claude in Chrome. App web chạy ở `http://127.0.0.1:8080`, Flask ở cổng 5000, đã cho phép GPS. Lệnh được gõ vào ô của trợ lý (tiện ích không nói vào micro được). Kết quả đối chiếu với nhật ký `/api/tts` của Flask.

### Lần 1: lỗi thấy được và đã sửa

| # | Thao tác | Lỗi | Sửa |
|---|---|---|---|
| 1 | Mở trợ lý, chờ chào xong rồi bấm nút bàn phím | Nút "Hỏi HeatWatch" đổi thành "Xong" (ngắn hơn) làm nút bàn phím trượt sang phải. Bấm vào chỗ cũ trúng nền nên trợ lý tắt | Nút hỏi rộng cố định 200 px. Bấm hụt giữa các nút dưới cùng không tắt trợ lý |
| 2 | Đóng rồi mở lại trợ lý nhiều lần | Mỗi lần mở lại, câu "Mình đây. Bạn cần mình giúp gì thêm không?" bị chép thêm một lần | Không thêm nếu câu cuối đã y hệt |
| 3 | Tab Bản đồ | Trạm ESP32_01 mất tín hiệu vẫn bị tô vùng đỏ theo số đo cũ | Trạm mất tín hiệu tô xám (`StationMap.zoneLevel`) |
| 4 | Console khi mở trợ lý | Ba lỗi `SpeechRecognition.start()` vì lượt nghe trước chưa tắt hẳn | Bắt lỗi, hủy lượt cũ, chờ 350 ms rồi thử lại (tối đa 3 lần) |
| 5 | "how do I get to Landmark 81" | Lỗi "tối đa 500km": Nominatim trả về một địa chỉ ở Mỹ | Tìm trong Việt Nam trước. Nếu chưa khớp đủ chữ thì hỏi thêm Photon. Xếp theo độ khớp rồi khoảng cách tới điểm đi (`near`). Kết quả ra "Tòa nhà Landmark 81" |
| 6 | Cùng câu trên | Lỗi tìm đường đọc tiếng Việt dù người dùng hỏi tiếng Anh | `problemInEnglish`, và câu hỏi tiếp theo nói theo tiếng người dùng |
| 7 | "which station is the hottest" | Đọc "30,3°C" (dấu phẩy) trong câu tiếng Anh | Câu tiếng Anh dùng dấu chấm: "30.3°C" |
| 8 | Hỏi tiếng Anh rồi trả lời "yes" | "Starting navigation." bị nhận là tiếng Việt nên lời dẫn đường đọc tiếng Việt | Thêm từ nhận diện tiếng Anh. App nhớ tiếng người dùng vừa nói và dùng cho lời dẫn đường |

### Lần 1: chạy đúng

- Cho phép GPS: hiện "Khu vực của bạn" và thời tiết đúng chỗ.
- Tìm đường có giờ đi, độ dài tuyến, "có" để bắt đầu, "còn bao xa nữa", "phía trước có mưa không".
- "đổi sang đến chợ Lớn": tuyến 33,2 km.
- "dừng dẫn đường".
- "thời tiết ở Huế thế nào": đọc to nhiệt độ, độ ẩm, chỉ số nóng bức và khả năng mưa.
- Câu hỏi về trạm:
  - "trạm nào nóng nhất": ESP32_18.
  - "trạm nào mát nhất": ESP32_17.
  - "chỉ số nóng bức hiện tại": ESP32_15, cách 450 m, mức an toàn.
- "phát nhạc Sơn Tùng" và "play some music" bị từ chối đúng tiếng.
- Sau khi sửa: "how do I get to Landmark 81" ra tuyến 25,9 km và trả lời tiếng Anh.

Ghi chú: khi dẫn đường trên laptop luôn có dòng "GPS yếu, đang giữ vị trí cũ", vì độ chính xác Wi-Fi khoảng 149 m, quá ngưỡng 100 m. Đây là đúng thiết kế, trên điện thoại có GPS sẽ không gặp.

Kiểm tra sau khi sửa lần 1: backend 245 test, Flutter 206 test đạt, `flutter analyze` sạch, bản web build lại, Flask đã khởi động lại.

### Lần 2 (08/12/2026, sau khi sửa lần 1)

| # | Thao tác | Kết quả | Sửa |
|---|---|---|---|
| 1 | "how do I get to Landmark 81", rồi "yes" | Đạt: tuyến 25,9 km, hỏi và dẫn đường bằng tiếng Anh | — |
| 2 | Mở lại trợ lý khi đang dẫn đường (đang nói tiếng Anh) | **Lỗi**: chào "Mình đang dẫn đường cho bạn…" bằng tiếng Việt | Câu chào theo tiếng người dùng vừa nói (`_speech`) |
| 3 | "stop navigation" | Đạt: dừng dẫn đường | — |
| 4 | "mở cảnh báo" | Đạt: mở tab Cảnh báo (9 điểm đo, 8 hoạt động, 1 cảnh báo) | — |
| 5 | "open settings" | Đạt: mở tab Cài đặt | — |
| 6 | Chặn GPS, "tìm đường đến chợ Bến Thành" | Đạt: hỏi "Bạn đang ở đâu…". Trả lời "mình đang ở chợ Thủ Dầu Một" thì ra tuyến 29,8 km | — |
| 7 | Chặn GPS, "có" để dẫn đường | **Lỗi**: kẹt ở "Đang chờ tín hiệu GPS…" mà không nói gì | Bị chặn quyền thì đọc "Chưa lấy được vị trí…" một lần |
| 8 | Chặn GPS, "định vị tôi" | **Lỗi**: nói "Đang định vị…" rồi im, lỗi chỉ hiện chữ | Đọc to "Chưa lấy được vị trí của bạn. Bật quyền vị trí rồi thử lại." |

Cách chặn GPS khi thử: thay `navigator.geolocation.getCurrentPosition` và `watchPosition` của trang bằng hàm luôn trả lỗi `PERMISSION_DENIED`, chạy ngay sau khi tải trang. Quyền của Chrome thì giữ nguyên.

### Lần 3 (sau khi sửa lần 2)

- Chặn GPS, "định vị tôi": đọc "Chưa lấy được vị trí của bạn…". **Đạt.**
- Chặn GPS, tìm đường từ chợ Thủ Dầu Một rồi "có": dẫn đường, đọc "Bắt đầu dẫn đường…" rồi "Chưa lấy được vị trí của bạn…". **Đạt.**
- Console không còn lỗi.

**Kết luận: mọi luồng đã thử trên Chrome đều đạt.** Backend 245 test, Flutter 207 test (2 bỏ qua) đạt. `flutter analyze` sạch. Bản web đã build lại và Flask đã khởi động lại với mã mới.

Còn phải thử bằng tay (Claude không làm được): nói thật vào micro, câu gọi "Xin chào HeatWatch", và chạy trên điện thoại Android/iOS.

### Lần 4 (08/12/2026, người dùng báo lỗi tìm đường)

Người dùng tìm đường từ "Vị trí của tôi" đến "thành phố Hồ Chí Minh" trên Chrome và thấy "Không kết nối được máy chủ". Ba lần thử trước chưa phát hiện lỗi này. Lỗi chỉ xảy ra khi Flask đã chạy lâu và mạng ra nước ngoài chập chờn, còn các lần thử trước dùng Flask vừa khởi động.

| # | Thao tác | Kết quả | Nguyên nhân và cách sửa |
|---|---|---|---|
| 1 | Tìm đường đến "thành phố Hồ Chí Minh" | **Lỗi**: máy chủ trả sau 85 giây, nhưng app chỉ chờ 80 giây | Mọi lời gọi Open-Meteo xếp hàng chung một khóa. Mỗi lời gọi thử 2 lần, mỗi lần chờ tối đa 12 giây. Sửa: chỉ Nominatim và Valhalla (giới hạn 1 lần/giây) mới phải xếp hàng. Một lần tìm đường có hạn tổng 55 giây, và để dành ít nhất 25 giây cho dự báo mưa. |
| 2 | (cùng lỗi trên) | App báo "Không kết nối được máy chủ. Kiểm tra… Wi-Fi" dù máy chủ vẫn chạy | Hết giờ chờ thì báo "Máy chủ phản hồi quá lâu. Vui lòng thử lại sau ít phút." Trợ lý nói tiếng Anh cũng có câu tương ứng. |
| 3 | Tìm đường đến Vũng Tàu (~100 km) | **Lỗi**: "Không tìm được tuyến phù hợp…" | Valhalla công cộng báo "No path could be found" (mã 442) khi tuyến dài có kèm giờ khởi hành. Sửa: gặp lỗi này thì tìm lại không kèm giờ. |
| 4 | Tìm đường đến Dĩ An, Landmark 81 | Ra tuyến nhưng "Không tải được dự báo từ Open-Meteo", chưa xếp hạng rủi ro | Khoảng 1/3 kết nối mới tới Open-Meteo và Valhalla (đặt ở Đức) bị kẹt ở bước bắt tay TLS 15–23 giây, trong khi Google vẫn trả trong 0,1 giây. Sửa: sau 4 giây chưa có trả lời thì gửi thêm một yêu cầu song song (tối đa 4 lần) và dùng kết quả về trước. Áp dụng cho GET và tra tuyến Valhalla. |
| 5 | Tìm đường đến "Đồng Xoài" | Ra một làng tên Đồng Xoài ở xã La Ngà, không phải thành phố | Các kết quả khớp chữ như nhau được xếp theo độ nổi tiếng (`importance` của Nominatim) trước, rồi mới theo khoảng cách. |

**Thử lại sau khi sửa** (Flask đã khởi động lại):

- **Trên Chrome, như người dùng:**
  - Vị trí của tôi → thành phố Hồ Chí Minh: tuyến 29,0 km, 1 giờ 6 phút.
  - → Vũng Tàu: 103,2 km, 3 giờ 19 phút.
  - → Dĩ An: 15,0 km, 36 phút, đủ dữ liệu nóng bức và mưa.
  - **Đạt**, console không có lỗi.
- **Qua API, 13 điểm đến:** thành phố Hồ Chí Minh, Vũng Tàu, Landmark 81, Biên Hòa, chợ Bến Thành, Thuận An, Bến Cát, Tân Uyên, Củ Chi, Đồng Xoài, Long Thành, Tây Ninh, Nhà thờ Đức Bà, chợ Lớn.
  - Đều ra tuyến, chậm nhất khoảng 35 giây, dưới mức 80 giây app chờ.
  - Ở lượt chạy cuối, mọi tuyến đều đủ dự báo mưa.
- **Test:** backend 251 test, Flutter 208 test (2 bỏ qua) đạt; `flutter analyze` sạch.

Hạn chế còn lại do dữ liệu OpenStreetMap, không phải do mã:
- "Phú Giáo" ra đường Phú Giáo ở Chợ Lớn, vì huyện Phú Giáo cũ không còn trong dữ liệu.
- "Suối Tiên" ra một làng ở Đồng Nai thay vì khu du lịch.

Người dùng vẫn chọn lại được trong danh sách "Chọn đúng địa chỉ". Khi mạng ra nước ngoài quá kém, tuyến vẫn hiện nhưng có thể thiếu dự báo mưa, kèm cảnh báo.
