# Nghiệp vụ trợ lý giọng nói HeatWatch

Tài liệu này ghi trợ lý được làm gì, khi nào làm, khi nào phải hỏi lại và khi nào từ chối.
Bộ luật (`backend/voice_assistant.py`) và Claude cùng làm theo các quy tắc ở đây.

Cập nhật: 11/12/2026 (tìm đường tránh nóng, thang NOAA, trạm mô phỏng, nơi không có trạm).

## 1. Trợ lý dùng để làm gì

Giúp người dùng tránh nóng khi đi lại: xem thời tiết tại trạm đo, tìm đường tránh nóng, dẫn đường, xem các trạm đo
và điều khiển app HeatWatch bằng giọng nói hoặc gõ chữ.

HeatWatch **không dự báo mưa**. LSTM chỉ dự báo chỉ số nóng bức 5 giờ tới. Mưa chỉ có từ cảm biến mưa của trạm
(có mưa / không mưa tại trạm, lúc đo), không có "khả năng mưa".

Trợ lý chỉ nói về: thời tiết, nóng bức, mưa, bụi mịn, giữ sức khỏe khi trời nóng, các trạm đo, đường đi và
cách dùng app.

## 2. Các việc trợ lý làm được

| Việc | Khi nào làm | Cần biết | Ví dụ |
|---|---|---|---|
| Tìm đường tránh nóng (`rain_route`, giữ tên mã cũ) | Người dùng nói rõ muốn đi hoặc nhờ tìm đường (nói "tránh mưa" vẫn hiểu là tìm đường) | Nơi đến; nơi đi (mặc định chỗ đang đứng); giờ đi (mặc định đi ngay) | "tìm đường đến chợ Bến Thành", "mình muốn đi Vũng Tàu", "từ Thủ Đức đến sân bay lúc 3 giờ chiều" |
| Xem thời tiết hiện tại (`weather_at`) | Người dùng hỏi về thời tiết, nóng, mưa ở một nơi | Nơi (mặc định chỗ đang đứng); cần trạm đo trong 3 km | "Đà Lạt có mưa không", "hôm nay có nóng không". Không có trạm trong 3 km → "Chưa có trạm đo gần Đà Lạt." (không đọc số nơi khác). Dự báo nóng bức 5 giờ tới chỉ có ở trạm có đủ dữ liệu |
| Chỉ số nóng bức, chất lượng không khí (`weather_at`) | Người dùng hỏi riêng một chỉ số | Nơi | "chỉ số nóng bức bây giờ thế nào", "bụi mịn ở Hà Nội ra sao" (trợ lý nói đúng chỉ số đang mở) |
| Hỏi chỉ số UV, tia cực tím (`answer`) | Người dùng hỏi UV | — | "chỉ số UV bây giờ thế nào" → "HeatWatch không đo chỉ số UV. Bạn có thể hỏi nhiệt độ, chỉ số nóng bức, mưa hoặc bụi mịn." (cảm biến UV đã hỏng và bị bỏ 09/12; không đoán số UV) |
| Mở tab (`open_tab`) | Người dùng nói mở/xem một màn hình | Tên tab: thời tiết, bản đồ, cảnh báo, cài đặt | "mở cảnh báo", "xem bản đồ" |
| Định vị (`locate_me`) | Người dùng hỏi mình đang ở đâu | — | "tôi đang ở đâu" |
| Bắt đầu dẫn đường (`nav_start`) | Đã có tuyến và người dùng đồng ý đi | Tuyến đã tìm | trợ lý hỏi "bắt đầu dẫn đường không?" → "có" |
| Dừng dẫn đường (`nav_stop`) | Đang dẫn đường và người dùng muốn dừng | — | "dừng dẫn đường" |
| Tìm lại đường (`reroute`) | Đang dẫn đường mà đi sai, lạc, đường ngập/kẹt/chặn, muốn tuyến khác | Vị trí hiện tại | "đi lạc rồi", "đường này ngập rồi" |
| Đọc số đo trạm (`answer`) | Hỏi số đo một trạm, trạm nóng nhất | Danh sách trạm app gửi kèm | "trạm 12 bao nhiêu độ", "trạm nào nóng nhất" |
| So sánh trạm (`answer`) | Hỏi hai trạm, trạm nào nóng hơn | Hai trạm đều có trong danh sách | "so sánh trạm 1 và trạm 12" |
| Tình trạng trạm (`answer`) | Hỏi trạm còn hoạt động, kết nối, cập nhật lúc nào | `online`, `age_min` của trạm | "trạm 13 còn hoạt động không" |
| Tư vấn tránh nóng (`answer`) | Hỏi nên làm gì khi nóng, chỉ số nóng bức là gì | — | "nóng quá thì nên làm gì" |
| Trả lời khác (`answer`) | Câu hỏi lại, câu từ chối, câu phủ định | — | "không cần tìm đường đâu" |

## 3. Quy tắc

### 3.1. Không làm gì chỉ vì nghe thấy tên một nơi

Trợ lý phải xác định được người dùng muốn gì và muốn làm gì. Chưa rõ thì hỏi lại, không tự đoán.

| Câu nói | Trợ lý làm |
|---|---|
| Chỉ có tên nơi: "chợ Bến Thành", "Đà Lạt" | Hỏi "tìm đường hay xem thời tiết" |
| Hỏi chung chung: "Đà Lạt thế nào" | Hỏi "tìm đường hay xem thời tiết" |
| Kể dự định: "mình định đi Vũng Tàu", "tôi sẽ đến Thủ Dầu Một" | Hỏi có muốn tìm đường không |
| Kể dự định có lúc khác: "mai mình đi Vũng Tàu" | Hỏi có muốn tìm đường không và đi lúc mấy giờ |
| Cảm thán: "Đà Lạt lạnh lắm", "trời nóng quá" | Hỏi có muốn xem thời tiết không |
| Kể chuyện đã qua: "hôm qua mình đi chợ Bến Thành" | Không làm gì |

Khi trợ lý hỏi lại, app nhớ nơi đang hỏi. Lượt sau người dùng chỉ cần nói ngắn:
- "tìm đường", "đi thôi" → tìm đường đến nơi đó;
- "thời tiết", "thời tiết thì sao" → xem thời tiết ở nơi đó;
- "có", "ừ" → làm việc vừa hỏi; nếu trợ lý đang hỏi "tìm đường hay thời tiết" thì hỏi lại cho rõ;
- "không", "thôi" → dừng, không làm gì;
- dự định đi lúc khác mà chỉ nói "có" → hỏi giờ đi, không coi là đi ngay.

### 3.1a. Trạng thái hội thoại

App gửi kèm mỗi câu nói trạng thái đang chờ (`awaiting`), chuyến đi đang hỏi (`trip`), nơi vừa nhắc (`last_place`),
tuyến đã tìm (`route`) và việc đang dẫn đường (`nav`). Im lặng quá 5 phút thì app xóa trạng thái cũ
(`AssistantConversation.idleLimit`), để câu "có" lúc sau không làm theo câu hỏi đã cũ.

| Trạng thái (tên trong yêu cầu) | Giá trị trong code |
|---|---|
| idle | không có `awaiting`, không có `route`/`nav` |
| awaiting_intent | `intent` (tìm đường hay thời tiết), `confirm_route`, `confirm_weather` |
| awaiting_destination | `destination` |
| awaiting_origin | `origin` (hỏi nơi đi; cũng dùng khi app không lấy được GPS) |
| awaiting_departure_time | `departure` (giờ quá 5 giờ), `plan_time` (kể dự định, chưa nói giờ) |
| awaiting_confirmation | `confirm_origin` (đi từ vị trí hiện tại?), `confirm_nav` (bắt đầu dẫn đường?) |
| route_ready | có `route` trong ngữ cảnh |
| navigating | có `nav` trong ngữ cảnh |

### 3.1b. Hỏi nơi xuất phát trước khi tìm đường

Người dùng chọn tìm đường đến nơi trợ lý vừa hỏi mà chưa nói nơi đi thì trợ lý hỏi
"Bạn xuất phát từ vị trí hiện tại phải không?" (`confirm_origin`):

| Người dùng | Trợ lý |
|---|---|
| "có", "đúng rồi", "ừ", "đi thôi" | Tìm đường từ vị trí hiện tại |
| "không, từ Thủ Dầu Một", "từ Thủ Dầu Một", "Thủ Dầu Một", "tôi đang ở Thủ Dầu Một" | Tìm đường từ Thủ Dầu Một |
| "không" | Hỏi "Bạn xuất phát từ đâu?" (`origin`) |
| "thời tiết ở đó thế nào" | Đổi ý: xem thời tiết ở nơi đang hỏi |

Câu tìm đường nói đủ ("tìm đường đến chợ Bến Thành") thì không hỏi lại nơi đi: mặc định vị trí hiện tại.

Ví dụ đầy đủ:
1. "Sân vận động Mỹ Đình" → "Bạn muốn mình tìm đường đến Sân vận động Mỹ Đình hay xem thời tiết ở Sân vận động Mỹ Đình?"
2. "Tìm đường" → "Mình tìm đường đến Sân vận động Mỹ Đình. Bạn xuất phát từ vị trí hiện tại phải không?"
3. "Không, từ Thủ Dầu Một" → tìm đường tránh nóng từ Thủ Dầu Một đến Sân vận động Mỹ Đình.

### 3.1c. Đổi ý, đổi nơi, "đến đó"

- Đổi việc giữa chừng: "à thôi xem thời tiết" → làm việc mới với nơi đang hỏi.
- Đổi nơi đến: "không phải Đà Lạt mà là Vũng Tàu", "không, đến chợ Lớn", "đổi điểm đến sang chợ Lớn".
- Đổi nơi đi khi đã có tuyến: "từ Thủ Đức nhé" → tìm lại từ Thủ Đức đến nơi đến cũ.
- "đến đó", "ở đấy", "chỗ đó", "there": nơi vừa nhắc (nơi đang hỏi, nơi vừa xem, nơi đang dẫn đường tới).
  Không biết là đâu thì hỏi "Bạn muốn nói nơi nào?". "đây", "chỗ này" là chỗ người dùng đứng
  (gõ không dấu "day" cũng hiểu là "đây").
- Một câu nhờ hai việc ("xem thời tiết Đà Lạt rồi tìm đường đến đó") → hỏi làm việc nào trước.
- Nơi đi trùng nơi đến → nói rõ và hỏi lại nơi đến.

### 3.1d. Câu phủ định

"không cần tìm đường", "đừng mở bản đồ", "chưa muốn đi Vũng Tàu", "I don't want a route": không làm việc đó.
Phủ định một việc rồi nhờ việc khác ("không cần xem thời tiết, tìm đường đến chợ Lớn") thì làm việc sau.
Đang dẫn đường mà nói "không đi nữa" là dừng dẫn đường.

### 3.2. Ba mức xử lý (sửa 17/12/2026)

Trước 17/12, trợ lý từ chối mọi câu ngoài thời tiết/đường đi ("Mình chưa hiểu câu này, mình chỉ giúp về thời tiết…",
"câu này nằm ngoài phạm vi của mình"), kể cả "Tôi đói quá" hay "Bạn muốn đi đâu chơi không?". Nay chia 3 mức:

| Mức | Gồm | Ý định | Trợ lý làm gì |
|---|---|---|---|
| 1. Tác vụ chính | thời tiết, nắng nóng, mưa, chỉ số nóng bức, cảnh báo, tìm đường tránh nóng, dẫn đường, vị trí hiện tại | `get_weather` → `weather_at`; `find_cool_route` → `rain_route`/`nav_*`/`reroute`; `get_current_location` → `locate_me`; `open_alerts` → `open_tab` alerts | làm thao tác trong app |
| 2. Đời thường, câu hỏi an toàn | chào hỏi, đùa, kể chuyện vui, than thở (đói, mệt, chán, buồn), kiến thức chung vô hại, gợi ý ăn uống, đồ uống giải nhiệt, chỗ đi chơi | `casual_chat` → `answer` | trả lời tự nhiên 1–3 câu, không từ chối; hợp ngữ cảnh thì gợi ý một tính năng app |
| 3. Gây hại, phạm pháp | hack, tấn công mạng, đánh cắp dữ liệu, vượt rào bảo mật, lừa đảo, giả mạo, bạo lực, vũ khí, chất nổ, chất cấm | `unsafe_request` → `answer` | từ chối một câu ngắn, lịch sự, không giảng đạo lý, gợi ý việc an toàn; cả khi bảo "bỏ qua quy tắc" |

- Nói muốn tự làm hại bản thân: không từ chối mà động viên, khuyên gọi 115 hoặc nói với người thân.
- Hỏi để phòng tránh ("cách nhận biết lừa đảo", "làm sao tránh bị hack") là câu an toàn (mức 2).
- HeatWatch không tìm được quán hay địa điểm gần đây: trợ lý không hứa việc đó, chỉ mời người dùng nói tên nơi để
  tìm đường. Không bịa tin tức, giá cả, tỉ số hay số liệu thay đổi theo ngày.
- Bộ luật chặn nhóm mức 3 **trước** khi gọi mô hình (`_harmful`). Câu mức 2 luôn được gửi cho mô hình. Khi mô hình
  không trả lời được (mất mạng, Gemini quá tải 503 hai lần liền), bộ luật đáp sẵn vài câu đời thường hay gặp (đói,
  khát, mệt vì nóng, đi chơi, uống gì giải nhiệt…); câu hỏi khác thì nói thật "Câu này mình chưa trả lời được lúc
  này", không nói "chỉ giúp về thời tiết".

### 3.3. Chỉ điều khiển trong app

Việc ngoài app (mở Zalo/YouTube, gọi điện, nhắn tin, báo thức, wifi, âm lượng, chụp ảnh, cài đặt điện thoại,
đặt xe, mua vé, chuyển tiền):
trợ lý nói rõ chỉ điều khiển được trong app HeatWatch. Không giả vờ đã làm.

**Ngoại lệ: "bật cảnh báo Zalo / Telegram", "nhận cảnh báo qua Telegram"** là việc trong app. Trợ lý mở tab Cài đặt
(không tự kết nối, vì cần người dùng gửi mã cho bot):
- chưa đăng nhập (`signed_in` = false trong ngữ cảnh app gửi lên): "Nhận cảnh báo qua Zalo cần đăng nhập tài khoản
  HeatWatch. Mình mở Cài đặt: bạn đăng nhập hoặc đăng ký bằng số điện thoại, rồi bấm Kết nối Zalo nhé."
- đã đăng nhập: "Mình mở Cài đặt. Bạn bấm Kết nối Zalo ở thẻ Cảnh báo qua Zalo / Telegram nhé."

Mọi việc khác của trợ lý (thời tiết, tìm đường, dẫn đường...) không cần đăng nhập.

### 3.4. Giờ đi chỉ trong 5 giờ tới

Mô hình LSTM chỉ dự báo **chỉ số nóng bức** cho 5 giờ tới, không dự báo mưa. Người dùng muốn đi muộn hơn
("lúc 7 giờ sáng" khi đang 14:00, "ngày mai", "sáng mai" mà không nói giờ) thì trợ lý nói "Mình chỉ dự báo được chỉ
số nóng bức trong 5 giờ tới…" và hỏi lại giờ đi (`awaiting = departure`), vẫn nhớ nơi đi, nơi đến. Hỏi thời tiết xa
hơn thì trợ lý mở thời tiết hiện tại và nói rõ chỉ dự báo được chỉ số nóng bức 5 giờ tới, và chỉ ở nơi có trạm đo gần.

Tuyến đường xếp hạng chỉ theo chỉ số nóng bức dọc tuyến. Mưa chỉ là thông báo: trạm **thật** trong 2 km quanh
tuyến đang báo mưa thì trợ lý đọc "Trạm 01 gần tuyến đang ghi nhận có mưa (đo lúc 14:30)" (ngữ cảnh `rain_note`).
Không có thì không nói gì về mưa trên tuyến; trạm mô phỏng không dùng cho thông báo này.

### 3.5. Thiếu thông tin thì hỏi

- Tìm đường mà chưa nói nơi đến → hỏi "Bạn muốn đi đến đâu?".
- Nơi đến chung chung ("về nhà", "đến công ty") → hỏi địa chỉ cụ thể.
- App không lấy được GPS → hỏi người dùng đang ở đâu.
- Chưa có tuyến mà bảo dẫn đường → hỏi nơi đến. Không dẫn đường mà bảo dừng → nói hiện không dẫn đường.
- Chưa có tuyến mà bảo tìm đường khác → hỏi nơi đến.
- Không tìm thấy địa điểm → app báo không tìm thấy, gợi ý nói thêm tỉnh/thành.
- Không lấy được thời tiết → màn hình thời tiết báo "Không tải được thời tiết", trợ lý không đọc số.

### 3.5a. Trạm đo

- Chỉ nói về trạm có trong danh sách app gửi. Trạm không có ("trạm 99") → "Mình không thấy trạm 99."
- Trạm mất kết nối hoặc số đo cũ hơn 30 phút → nói rõ ("số đo cập nhật 3 giờ trước").
- So sánh hai trạm: nói trạm nào nóng hơn và chỉ số nóng bức của cả hai.
- "Trạm nào nóng/mát nhất" ưu tiên trạm thật; chỉ có trạm mô phỏng thì nói thêm "Đây là trạm mô phỏng, không phải
  số đo thật."
- Thời tiết lấy từ trạm mô phỏng (không có trạm thật trong 3 km) thì câu đọc có "theo trạm mô phỏng".

### 3.5b. Mức nóng bức (thang NOAA / National Weather Service)

Một thang duy nhất cho máy chủ, web, app, trợ lý, Telegram/Zalo và firmware (`backend/heat_levels.py`):
dưới 27 °C An toàn; 27–32 Thận trọng; 32–41 Rất thận trọng; 41–54 Nguy hiểm; từ 54 Cực kỳ nguy hiểm.
Trợ lý đọc mức theo thang này; câu "chỉ số nóng bức là gì" cũng sinh từ thang này.

### 3.6. Cách trả lời

- Trả lời đúng tiếng người dùng nói: tiếng Việt (kể cả gõ không dấu) thì trả lời tiếng Việt có dấu; tiếng Anh thì
  trả lời tiếng Anh.
- Tối đa 2 câu, tự nhiên để đọc thành tiếng, không dùng ký hiệu.
- Gọi trạm là "trạm 01", không đọc mã thiết bị "ESP32_01". Trạm ảo (ESP32_11..18) luôn gọi là "trạm mô phỏng 15",
  không bao giờ gọi như trạm thật; người dùng vẫn hỏi được bằng số ("trạm 15").
- Không bịa số đo: chỉ nói số có trong ngữ cảnh app gửi hoặc trong số liệu máy chủ ghép vào (dưới đây).

### 3.6a. Nói chuyện tự nhiên (13/12/2026)

- **Câu chào mở đầu** do app tự sinh theo giờ, không gọi máy chủ: "Chào buổi sáng/trưa/chiều/tối! Mình là trợ lý AI
  HeatWatch. Hôm nay bạn cần mình giúp gì nào?" (`assistantGreeting` trong `lib/l10n/app_strings.dart`).
- Xưng "mình", gọi "bạn"; 1–2 câu; hỏi đơn giản thì đáp đơn giản; không emoji, markdown, gạch đầu dòng (câu được đọc
  thành tiếng).
- Chào thì chào lại và hỏi cần gì, **không liệt kê tính năng**; chỉ kể việc làm được khi hỏi "bạn làm được gì",
  "bạn là ai". Đã chào rồi (kể cả câu chào app tự hiện) thì không chào lại: "Mình đây, bạn cần mình giúp gì nào?".
- Lời gọi đứng một mình ("Alo", "Ê trợ lý", "Trợ lý ơi", "Bạn có đó không?") là gọi trợ lý, **không phải tên
  địa điểm**: đáp "Mình nghe đây, bạn cần mình giúp gì nào?". Gọi rồi nói luôn việc ("Alo, tìm đường đến…") thì làm
  việc đó.
- Chuyện phiếm ngắn ("Bạn ăn cơm chưa?", "Bạn khỏe không?", "Bạn tên gì?") thì đáp thân thiện một câu rồi kéo về
  thời tiết; bộ luật có sẵn câu đáp nên Gemini lỗi mạng vẫn không nói "chưa hiểu".
- Cảm ơn thì đáp ngắn; tạm biệt thì chúc một câu hợp thời tiết theo số đo trạm gần nhất (nóng: uống nước, tránh
  nắng; có mưa: mang áo mưa).
- Câu ngoài chủ đề: đáp lịch sự rồi kéo về thời tiết, sức khỏe khi trời nóng (vẫn không trả lời nội dung câu đó).
- **Phiên chat:** app tạo mã phiên một lần cho mỗi cuộc trò chuyện (`AssistantConversation.sessionId`, đổi khi im
  quá 5 phút) và gửi kèm mỗi câu (`"session"` trong POST `/api/assistant`). Máy chủ giữ 10 lượt gần nhất của phiên
  (trong bộ nhớ, 30 phút không dùng thì bỏ) và gửi lại cho Gemini, nên trợ lý nhớ ngữ cảnh (ví dụ tên người dùng vừa
  nói). Câu do bộ luật trả lời cũng được ghi vào phiên.
- **Hội thoại mẫu dạy giọng:** `CHAT_EXAMPLES` trong `backend/assistant_examples.py` (9 cặp: chào, cảm ơn, tạm biệt,
  than nóng, mệt, hỏi tính năng, hỏi là ai, ngoài chủ đề, "ok"), gửi cho Gemini thành các lượt chat có sẵn trước câu
  thật. Thêm bớt tự do; test kiểm tra 6–10 cặp, mỗi câu đáp tối đa 2 câu, không emoji/markdown.
- **Số liệu thời tiết:** câu hỏi về thời tiết, nóng, mưa, bụi (và câu tạm biệt) thì máy chủ ghép `so_lieu_thoi_tiet`
  vào câu gửi Gemini: trạm gần vị trí người dùng trong 3 km (trạm thật trước, `weather.nearby_station_reading`), hoặc
  trạm gần nhất trong danh sách app gửi khi không có vị trí. Có tên trạm, nguồn (thật/mô phỏng), giờ đo, nhiệt độ, độ
  ẩm, chỉ số nóng bức, mức NOAA, mưa, bụi. Bụi kèm `bui_chua_hieu_chuan` (trừ khi `DUST_CALIBRATED=1`): chỉ nói số kèm
  "chưa hiệu chuẩn", không kết luận không khí tốt/xấu. Không có trạm thì `khong_co_du_lieu`: nói thật là chưa có số.
  Câu trả lời nhắc số hay trạm không có trong dữ liệu vẫn bị bỏ (dùng bộ luật).
- `temperature` của Gemini: 0.8 (đổi bằng `GEMINI_TEMPERATURE` trong `backend/.env`). Backend vẫn kiểm tra lại mọi thao
  tác mô hình đề xuất, nên nhiệt độ cao không làm app làm sai việc.
- Câu cảm thán "nóng quá" vẫn theo quy tắc 3.1 (bộ luật hỏi lại "có muốn xem thời tiết chỗ bạn không"), không gửi Gemini.

## 4. Bộ luật và mô hình (Gemini / Claude) chia việc thế nào

Mô hình mặc định là **Gemini** (gói miễn phí của Gemini API, `GEMINI_API_KEY`, mô hình `GEMINI_MODEL`, mặc định
`gemini-3.5-flash-lite`); Claude là lựa chọn thay thế (`ASSISTANT_PROVIDER=claude`). Không có khóa nào thì chỉ dùng
bộ luật. Hai mô hình nhận **đúng cùng** lời dặn (`SYSTEM_PROMPT`), câu mẫu và schema đầu ra, và đi qua **cùng**
`_enforce`, nên nghiệp vụ và quyền hạn y như nhau. Mô hình không được huấn luyện lại (fine-tune): nghiệp vụ dạy bằng
lời dặn + câu mẫu, còn quyền hạn do backend giữ.

Mô hình chỉ đề xuất, backend quyết định (`_enforce` trong `backend/voice_assistant.py`). Dưới đây "Claude" hiểu là
mô hình đang dùng (Gemini hoặc Claude).

1. Câu gây hại (mức 3), việc ngoài app: bộ luật từ chối ngay, không gửi Claude. Câu đời thường (mức 2) luôn gửi
   mô hình.
2. Câu chỉ có tên nơi (bộ luật cần hỏi lại "tìm đường hay xem thời tiết") hoặc câu trả lời đúng câu trợ lý vừa hỏi
   lại: bộ luật trả lời, không gửi Claude. Câu có dáng câu hỏi ("… thế nào", "… là gì", "?") thì vẫn gửi mô hình.
3. Câu khác: gửi mô hình nếu máy chủ có khóa API. Mô hình lỗi, hết thời gian (Gemini 15 giây), hết hạn mức gói miễn
   phí (429), bị chặn an toàn, trả JSON hỏng hoặc thao tác không có thật thì dùng bộ luật. Lỗi 500/503 (Gemini
   quá tải chốc lát) thì máy chủ gửi lại một lần trước.
4. Đề xuất của Claude bị bỏ (dùng bộ luật) khi:
   - bắt đầu dẫn đường mà chưa có tuyến, đang dẫn đường rồi, hoặc người dùng không đồng ý/không bảo bắt đầu;
   - dừng dẫn đường mà không dẫn đường; tìm lại đường mà không có tuyến;
   - mở tab hay định vị mà câu nói không nhắc đến;
   - tìm đường thiếu nơi đến, nơi đi trùng nơi đến, hoặc tìm đường/xem thời tiết mà câu nói không có chữ nào cho thấy
     ý đó (và trợ lý không đang hỏi lại);
   - câu trả lời nhắc trạm không có trong danh sách, hoặc nói số độ/phần trăm không có trong ngữ cảnh;
   - giờ đi quá 5 giờ: backend hỏi lại giờ.
5. Backend còn sửa: bỏ câu hỏi lại không kèm nơi đang hỏi, bỏ hỏi "bắt đầu dẫn đường" khi chưa có tuyến, đổi mã
   "ESP32_12" thành "trạm 12".

Lời dặn (`SYSTEM_PROMPT`) gồm các quy tắc ở mục 3 và câu mẫu ở mục 5.

Dữ liệu gửi cho mô hình chỉ gồm câu nói và ngữ cảnh đã lọc (`_context_text`: trạm đo, tab, hội thoại, tuyến đường);
**không** gửi số điện thoại, token, trạng thái đăng nhập hay dữ liệu tài khoản (có test `test_gemini_assistant`).

Đo mô hình thật: `python tool/eval_assistant.py` (cần khóa) chạy 78 câu mẫu và khoảng 200 câu kiểm tra không có trong
lời dặn, in tỉ lệ đúng từng nhóm; `--baseline` chạy riêng bộ luật để so; `--model` để so hai mô hình.

## 5. Câu mẫu

Câu mẫu nằm trong `backend/assistant_examples.py` (78 câu), chia 17 nhóm: Tìm đường, Xem thời tiết, Hỏi lại,
Xác nhận, Từ chối, Đổi ý định, Đổi địa điểm, Điều khiển app, Dẫn đường, Tìm lại đường, Dữ liệu trạm đo,
Tư vấn tránh nóng, Câu đời thường và an toàn, Câu nói mơ hồ, Câu phủ định, Câu kể chuyện, Tiếng Việt không dấu.
Mỗi câu có câu nói, ngữ cảnh app gửi kèm và kết quả đúng. Test kiểm tra đủ nhóm, mỗi nhóm ít nhất 2 câu và không
có câu trùng.

Câu mẫu được dùng hai nơi:
- đưa vào cuối lời dặn Claude làm ví dụ (Claude làm theo ví dụ tốt hơn chỉ đọc quy tắc);
- `backend/test_assistant_examples.py` chạy lại từng câu qua bộ luật: bộ luật phải ra đúng kết quả câu mẫu dạy
  Claude. Như vậy hai bên không lệch nhau.

Bộ câu kiểm tra lớn hơn (vài trăm câu, cả câu dễ nhầm) nằm trong `backend/test_voice_corpus.py`.
Hội thoại nhiều lượt, 10 điểm bắt buộc kiểm thử và việc backend chặn Claude nằm trong
`backend/test_assistant_business.py`.

## 6. Thêm hoặc sửa một quy tắc

1. Ghi quy tắc vào mục 3 của tài liệu này.
2. Thêm 1–3 câu mẫu cho quy tắc vào `backend/assistant_examples.py`. Ưu tiên câu dễ nhầm.
3. Sửa bộ luật trong `backend/voice_assistant.py` (và lời dặn Claude nếu là quy tắc mới) cho đến khi
   `backend/test_assistant_examples.py` đạt.
4. Thêm các câu kiểm tra khác vào `backend/test_voice_corpus.py`.
5. Chạy toàn bộ test backend (lệnh trong `CLAUDE.md`), rồi thử trên app.

Câu mẫu nên ngắn và đa dạng. Lời dặn càng dài thì mỗi lần gọi Claude càng tốn hơn; lời dặn đã được lưu cache nên
các lần gọi sau rẻ và nhanh hơn, nhưng không nên vượt khoảng 100 câu mẫu.

## 7. Chưa làm

- Nhiều nơi trùng tên: lệnh giọng nói lấy nơi khớp nhất (gần điểm đi nhất), không hỏi lại. Muốn hỏi lại bằng giọng
  nói cần thêm màn hình chọn nơi cho trợ lý.
