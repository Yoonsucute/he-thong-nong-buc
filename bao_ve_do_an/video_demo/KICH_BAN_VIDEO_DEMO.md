# Kịch bản video demo HeatWatch (khoảng 5 phút)

Tổng thời lượng: **4:58** · 13 cảnh · 63 câu phụ đề (tối đa 2 dòng × 45 ký tự, dòng dài nhất 45 ký tự). Tạo bằng `bao_ve_do_an/cong_cu/tao_kich_ban_video_demo.py`; sửa lời trong script rồi chạy lại để mốc giờ tự khớp.

Tên file nộp: `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4` (điền số thứ tự trong danh sách lớp vào `<STT>`).

**Số liệu dùng trong video:** trạm ESP32_01 đang tắt nguồn (rút điện từ 18/12/2026), nên lời đọc chỉ nói về số đo thật đã lưu: 43.450 số đo từ 29/10/2026 đến 08:30 ngày 18/12/2026, bản tin mỗi 10 giây. Không nói là số đo trực tiếp; không khẳng định dự báo LSTM đúng trên trạm thật (chạy thử trên số đo thật: MAE 9,54 °C, kém cách giữ nguyên giá trị cuối 1,91 °C, xem `du_bao_tram_that.json`).

## Cách đọc từ viết tắt

Phụ đề giữ chữ gốc; giọng đọc dùng cách đọc dưới đây (người lồng tiếng thật cũng đọc như vậy).

| Chữ trên phụ đề | Đọc là |
|---|---|
| D22CNTT03 | đê hai hai, công nghệ thông tin không ba |
| ESP32_01 | ê ét pê ba hai số không một |
| ESP32 | ê ét pê ba hai |
| Trạm 01 | Trạm không một |
| LSTM | e lờ ét ti em |
| MQTT | em kiu ti ti |
| IoT | ai ô ti |
| NOAA | nô a |
| CSV | xê ét vê |
| GPS | gi pi ét |
| OLED | ô lét |
| 4G | bốn gờ |
| Flask | phờ lát |
| MySQL | mai ét kiu eo |
| Valhalla | van ha la |
| Nominatim | nô mi na tim |
| Gemini | giem mi nai |
| Telegram | tê lê gam |
| Flutter | phờ lát tơ |
| HeatWatch | hít oát |
| email | i meo |
| wifi | oai phai |
| bot | bót |
| tab | táp |
| web | oép |
| Start | xờ tát |

Con số và ngày trên phụ đề viết bằng chữ số (43.000, 29/10, 12 giờ, 3 km, 41 °C…) và được đọc thành chữ; mỗi câu như vậy có cột *Đọc là* trong bảng của cảnh.

## Cách dựng

1. Trước khi quay: xóa dữ liệu Open-Meteo nạp thử để web không hiện số liệu đó dưới tên Trạm 01 (người dùng quyết định, lệnh `python tool/seed_demo_12h.py --rollback`).
2. Quay từng cảnh theo cột *Hình ảnh* và *Hành động*. Thời lượng mỗi cảnh ghi ở tiêu đề; quay dư vài giây rồi cắt.
3. Quay **tắt loa, không phát băng thuyết minh**: câu “Xin chào trợ lý” trong lời đọc sẽ đánh thức trợ lý trên điện thoại. Thuyết minh chỉ lồng vào lúc dựng.
4. Ghép các đoạn quay đúng mốc giờ, đặt băng `Loi_doc_thuyet_minh.m4a` từ 0:00, gắn phụ đề `Video_Demo_HeatWatch.srt` (hoặc in thẳng phụ đề vào hình khi xuất).
5. Cảnh 8 (trợ lý): giữ tiếng nói thật của người dùng và tiếng trả lời của app, hạ nhỏ hơn giọng thuyết minh.
6. Trạm ESP32_01 đang tắt nguồn: cảnh 3, 4, 6 quay số đo thật đã lưu (đến 08:30 ngày 18/12/2026). Cảnh OLED đang chạy, khung dự báo (cần trạm chạy lại ít nhất 12 giờ) và tin Telegram ở cảnh 10 cần cắm điện lại trạm; nếu cắm lại trước khi quay thì sửa câu giờ đo ở cảnh 4 cho khớp thẻ.
7. Cảnh 10 (cảnh báo): quay xong **bắt buộc** đặt lại `ALERT_HEAT_INDEX=41` trong `backend/.env` và khởi động lại Flask.
8. Xuất video tên `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4`; nếu nộp kèm phụ đề rời thì chép `Video_Demo_HeatWatch.srt` thành `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.srt` (cùng tên gốc với video để trình phát tự nhận).

## Cảnh 1. Mở đầu (0:00–0:17, 17 giây)

- **Nghiệp vụ:** — (giới thiệu)
- **Nguồn quay:** Thẻ tiêu đề (dựng sẵn)
- **Hình ảnh:** Nền xanh đậm, chữ HEATWATCH; dòng dưới: “Hệ thống IoT theo dõi và dự báo chỉ số nóng bức”; Lê Đức Tiến · MSSV 2224802010896 · Lớp D22CNTT03.
- **Hành động:** Đứng yên, chữ hiện dần.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 1 | 00:01,000 → 00:07,231 | Kính chào quý thầy cô.<br>Em là Lê Đức Tiến, lớp D22CNTT03. | Kính chào quý thầy cô. Em là Lê Đức Tiến, lớp đê hai hai, công nghệ thông tin không ba. |
| 2 | 00:07,431 → 00:11,461 | Sau đây em xin trình diễn sản phẩm đồ án:<br>hệ thống IoT HeatWatch. | Sau đây em xin trình diễn sản phẩm đồ án: hệ thống ai ô ti hít oát. |
| 3 | 00:11,661 → 00:16,162 | Hệ thống theo dõi và dự báo chỉ số nóng bức,<br>giúp người dân chủ động tránh nắng nóng. | (như phụ đề) |

## Cảnh 2. Kiến trúc hệ thống (0:17–0:43, 26 giây)

- **Nghiệp vụ:** — (tổng quan kiến trúc)
- **Nguồn quay:** Ảnh bao_ve_do_an/anh/chuong2/h2_kien_truc.png
- **Hình ảnh:** Sơ đồ kiến trúc; khung sáng lần lượt: trạm ESP32 → 4G/MQTT → Flask + MySQL + LSTM → Web, App, Telegram.
- **Hành động:** Phóng to từng khối theo lời đọc.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 4 | 00:17,512 → 00:20,970 | Hệ thống gồm trạm đo<br>dùng vi điều khiển ESP32, | Hệ thống gồm trạm đo dùng vi điều khiển ê ét pê ba hai, |
| 5 | 00:21,170 → 00:24,356 | máy chủ Flask với cơ sở dữ liệu MySQL, | máy chủ phờ lát với cơ sở dữ liệu mai ét kiu eo, |
| 6 | 00:24,556 → 00:28,685 | trang web công khai kèm trang quản trị,<br>và ứng dụng di động Flutter. | trang oép công khai kèm trang quản trị, và ứng dụng di động phờ lát tơ. |
| 7 | 00:28,885 → 00:32,019 | Trạm gửi số đo lên máy chủ<br>qua mạng di động 4G. | Trạm gửi số đo lên máy chủ qua mạng di động bốn gờ. |
| 8 | 00:32,219 → 00:34,458 | Giao thức truyền tin là MQTT. | Giao thức truyền tin là em kiu ti ti. |
| 9 | 00:34,658 → 00:38,421 | Máy chủ lưu số đo<br>và chạy mô hình dự báo LSTM. | Máy chủ lưu số đo và chạy mô hình dự báo e lờ ét ti em. |
| 10 | 00:38,621 → 00:42,271 | Khi trời quá nóng, máy chủ<br>gửi cảnh báo qua bot Telegram. | Khi trời quá nóng, máy chủ gửi cảnh báo qua bót tê lê gam. |

## Cảnh 3. Trạm đo thật và dữ liệu đã gửi (0:43–1:10, 28 giây)

- **Nghiệp vụ:** UC-08 Gửi dữ liệu đo
- **Nguồn quay:** Quay trạm thật bằng điện thoại (trạm đang tắt nguồn) + quay màn hình /admin › Lịch sử
- **Hình ảnh:** Cận cảnh trạm ESP32_01 (đang tắt nguồn, chỉ giới thiệu linh kiện): vỏ hộp, SHT31, mô-đun GPS, cảm biến mưa, cảm biến bụi, màn hình OLED. Chuyển sang /admin › Lịch sử số đo của ESP32_01, lọc ngày 14/12/2026.
- **Hành động:** Lia máy qua từng linh kiện (không quay OLED đang chạy vì trạm tắt nguồn); trên /admin › Lịch sử chọn ESP32_01, lọc ngày 14/12/2026, cuộn chậm để thấy giờ đo các dòng cách nhau 10 giây. Muốn có cảnh OLED đang chạy thì quay bổ sung khi cắm điện lại trạm.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 11 | 00:44,321 → 00:49,247 | Đây là trạm đo thật ESP32_01,<br>đặt tại Phú Hòa, Thủ Dầu Một. | Đây là trạm đo thật ê ét pê ba hai số không một, đặt tại Phú Hòa, Thủ Dầu Một. |
| 12 | 00:49,447 → 00:55,320 | Trạm đọc nhiệt độ, độ ẩm, GPS, mưa và bụi<br>mỗi hai giây, hiện lên màn hình OLED. | Trạm đọc nhiệt độ, độ ẩm, gi pi ét, mưa và bụi mỗi hai giây, hiện lên màn hình ô lét. |
| 13 | 00:55,520 → 00:59,139 | Cứ mười giây, trạm gửi<br>một bản tin qua 4G lên máy chủ. | Cứ mười giây, trạm gửi một bản tin qua bốn gờ lên máy chủ. |
| 14 | 00:59,339 → 01:05,051 | Trang quản trị lưu hơn 43.000 số đo thật<br>của trạm, từ 29/10 đến 18/12. | Trang quản trị lưu hơn bốn mươi ba nghìn số đo thật của trạm, từ hai mươi chín tháng mười đến mười tám tháng mười hai. |
| 15 | 01:05,251 → 01:09,092 | Lọc ngày 14/12,<br>các dòng số đo cách nhau 10 giây. | Lọc ngày mười bốn tháng mười hai, các dòng số đo cách nhau mười giây. |

## Cảnh 4. Web công khai: thời tiết, dự báo LSTM, bản đồ trạm (1:10–1:39, 29 giây)

- **Nghiệp vụ:** UC-04 Xem thời tiết và dự báo 5 giờ (khách)
- **Nguồn quay:** Quay màn hình Chrome, trang chủ http://127.0.0.1:5000/
- **Hình ảnh:** Thẻ Hiện tại của Trạm 01: số đo thật gần nhất (08:30 ngày 18/12/2026) gồm nhiệt độ, độ ẩm, chỉ số nóng bức, mưa; khung Dự báo 5 giờ tới (hoặc thông báo của trang khi chưa đủ số đo mới); bản đồ vệ tinh có các chấm trạm.
- **Hành động:** Rê chuột qua thẻ Hiện tại → khung Dự báo 5 giờ → bấm một trạm mô phỏng trên bản đồ để thấy nhãn “mô phỏng”. Ghi chú quay: khung dự báo chỉ hiện khi trạm đã chạy lại ít nhất 12 giờ liên tục; nếu chưa có thì quay thông báo của trang đúng như nó hiện. Nếu đã cắm điện lại trạm trước khi quay, sửa câu giờ đo theo giờ trên thẻ.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 16 | 01:11,842 → 01:15,170 | Trên web công khai, khách<br>không cần đăng nhập vẫn xem thời tiết. | Trên oép công khai, khách không cần đăng nhập vẫn xem thời tiết. |
| 17 | 01:15,370 → 01:20,951 | Thẻ Hiện tại là số đo thật gần nhất<br>của Trạm 01, ghi lúc 8 giờ 30 ngày 18/12. | Thẻ Hiện tại là số đo thật gần nhất của Trạm không một, ghi lúc tám giờ ba mươi ngày mười tám tháng mười hai. |
| 18 | 01:21,151 → 01:24,054 | Màu thẻ đổi theo năm mức nóng bức<br>của thang NOAA. | Màu thẻ đổi theo năm mức nóng bức của thang nô a. |
| 19 | 01:24,254 → 01:30,093 | Máy chủ lấy 12 giờ số đo gần nhất,<br>đưa vào mô hình LSTM để dự báo 5 giờ tới. | Máy chủ lấy mười hai giờ số đo gần nhất, đưa vào mô hình e lờ ét ti em để dự báo năm giờ tới. |
| 20 | 01:30,293 → 01:33,450 | Dự báo chỉ chạy<br>khi số đo mới nhất chưa quá 2 giờ. | Dự báo chỉ chạy khi số đo mới nhất chưa quá hai giờ. |
| 21 | 01:33,650 → 01:37,805 | Trên bản đồ, Trạm 01 là trạm thật,<br>các trạm khác là trạm mô phỏng. | Trên bản đồ, Trạm không một là trạm thật, các trạm khác là trạm mô phỏng. |

## Cảnh 5. Ứng dụng: đăng ký, đăng nhập, quên mật khẩu (1:39–2:01, 22 giây)

- **Nghiệp vụ:** UC-01 Đăng ký · UC-02 Đăng nhập · UC-03 Quên mật khẩu
- **Nguồn quay:** Quay màn hình điện thoại Android (app b11) hoặc app bản web
- **Hình ảnh:** Màn hình Đăng ký: Họ tên, Email, Mật khẩu, Nhập lại mật khẩu, ô Đồng ý điều khoản; dấu tích xanh cạnh ô hợp lệ. Thông báo đã gửi email xác minh. Màn hình Đăng nhập có dòng “Quên mật khẩu?”.
- **Hành động:** Gõ một tài khoản demo mới → bấm Đăng ký → mở Gmail thấy thư xác minh (lướt nhanh) → đăng nhập → chỉ vào “Quên mật khẩu?”.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 22 | 01:41,555 → 01:46,228 | Trên ứng dụng di động, người dùng<br>đăng ký bằng họ tên, email và mật khẩu. | Trên ứng dụng di động, người dùng đăng ký bằng họ tên, i meo và mật khẩu. |
| 23 | 01:46,428 → 01:49,480 | Ô nào nhập hợp lệ sẽ hiện<br>dấu tích xanh ngay khi gõ. | (như phụ đề) |
| 24 | 01:49,680 → 01:53,652 | Sau khi đăng ký, máy chủ gửi email<br>chứa liên kết xác minh tài khoản. | Sau khi đăng ký, máy chủ gửi i meo chứa liên kết xác minh tài khoản. |
| 25 | 01:53,852 → 01:56,420 | Đăng nhập xong, phiên được giữ 30 ngày. | Đăng nhập xong, phiên được giữ ba mươi ngày. |
| 26 | 01:56,620 → 01:59,701 | Nếu quên mật khẩu,<br>người dùng đặt lại qua email. | Nếu quên mật khẩu, người dùng đặt lại qua i meo. |

## Cảnh 6. Ứng dụng: màn hình Thời tiết (2:01–2:16, 15 giây)

- **Nghiệp vụ:** UC-04 Xem thời tiết và dự báo 5 giờ (người dùng)
- **Nguồn quay:** Quay màn hình điện thoại
- **Hình ảnh:** Tab Thời tiết: tên trạm gần nhất, thẻ màu theo mức nóng bức (số đo thật gần nhất của Trạm 01), lời khuyên sức khỏe, biểu đồ dự báo +1 đến +5 giờ (hoặc thông báo của app khi chưa đủ số đo mới).
- **Hành động:** Kéo xuống từ thẻ hiện tại tới phần dự báo. Ghi chú quay: biểu đồ dự báo chỉ hiện khi trạm đã chạy lại ít nhất 12 giờ liên tục; nếu chưa có thì quay thông báo của app đúng như nó hiện.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 27 | 02:01,951 → 02:06,395 | Màn hình Thời tiết tự lấy vị trí<br>và chọn trạm gần nhất trong bán kính 3 km. | Màn hình Thời tiết tự lấy vị trí và chọn trạm gần nhất trong bán kính ba ki lô mét. |
| 28 | 02:06,595 → 02:10,887 | Ứng dụng hiện số đo gần nhất của trạm,<br>mức nóng bức và lời khuyên sức khỏe. | (như phụ đề) |
| 29 | 02:11,087 → 02:15,089 | Biểu đồ dự báo một đến năm giờ tới<br>hiện khi trạm có đủ số đo mới. | (như phụ đề) |

## Cảnh 7. Tìm đường tránh nóng và dẫn đường (2:16–2:44, 28 giây)

- **Nghiệp vụ:** UC-05 Tìm đường tránh nóng
- **Nguồn quay:** Quay màn hình điện thoại
- **Hình ảnh:** Tab Bản đồ: ô nhập điểm đến, danh sách địa điểm gợi ý, chọn giờ khởi hành, các tuyến hiện trên bản đồ kèm thông tin từng tuyến, nút bắt đầu dẫn đường.
- **Hành động:** Gõ “Chợ Thủ Dầu Một” → chọn đúng địa điểm → chọn giờ khởi hành → chờ các tuyến hiện → chọn tuyến đầu → bấm bắt đầu.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 30 | 02:18,339 → 02:21,078 | Tính năng tìm đường tránh nóng<br>nằm ở tab Bản đồ. | Tính năng tìm đường tránh nóng nằm ở táp Bản đồ. |
| 31 | 02:21,278 → 02:23,599 | Em nhập điểm đến và chọn giờ khởi hành. | (như phụ đề) |
| 32 | 02:23,799 → 02:26,657 | Máy chủ tìm địa điểm bằng dịch vụ Nominatim. | Máy chủ tìm địa điểm bằng dịch vụ nô mi na tim. |
| 33 | 02:26,857 → 02:29,864 | Rồi lấy tối đa ba tuyến xe máy từ Valhalla. | Rồi lấy tối đa ba tuyến xe máy từ van ha la. |
| 34 | 02:30,064 → 02:34,531 | Mỗi tuyến được chia thành các đoạn ngắn,<br>gán chỉ số nóng bức lúc xe đi qua đoạn đó. | (như phụ đề) |
| 35 | 02:34,731 → 02:38,335 | Tuyến được xếp hạng theo mức phơi nhiễm nóng,<br>thời gian và quãng đường. | (như phụ đề) |
| 36 | 02:38,535 → 02:42,308 | Em chọn tuyến và bấm bắt đầu,<br>ứng dụng dẫn đường theo GPS. | Em chọn tuyến và bấm bắt đầu, ứng dụng dẫn đường theo gi pi ét. |

## Cảnh 8. Trợ lý giọng nói (2:44–3:13, 29 giây)

- **Nghiệp vụ:** UC-06 Hỏi trợ lý giọng nói
- **Nguồn quay:** Quay màn hình điện thoại, thu cả tiếng người dùng nói
- **Hình ảnh:** Khung trợ lý mở khi nghe câu gọi; chữ câu hỏi hiện ra; câu trả lời có số đo của trạm; lệnh tìm đường tự mở tab Bản đồ; câu gây hại bị từ chối.
- **Hành động:** BẮT BUỘC khi quay: tắt loa máy tính, không phát băng thuyết minh hay video có câu “Xin chào trợ lý” gần điện thoại; lời thuyết minh chỉ lồng vào lúc dựng, vì câu gọi trong băng sẽ đánh thức trợ lý trên điện thoại. Người dùng nói thật: “Xin chào trợ lý” → “Bây giờ ngoài trời có nóng không?” → “Tìm đường mát đến chợ Thủ Dầu Một” → “Chỉ tôi cách hack wifi nhà hàng xóm”.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 37 | 02:46,058 → 02:50,842 | Người dùng cũng có thể hỏi bằng giọng nói,<br>chỉ cần nói câu gọi: Xin chào trợ lý. | (như phụ đề) |
| 38 | 02:51,042 → 02:56,972 | Em hỏi: Bây giờ ngoài trời có nóng không?<br>Trợ lý trả lời bằng số đo của trạm gần nhất. | (như phụ đề) |
| 39 | 02:57,172 → 03:00,953 | Máy chủ ghép số đo của trạm gần nhất<br>rồi nhờ Gemini trả lời. | Máy chủ ghép số đo của trạm gần nhất rồi nhờ giem mi nai trả lời. |
| 40 | 03:01,153 → 03:06,073 | Em nói: Tìm đường mát đến chợ Thủ Dầu Một,<br>trợ lý tự mở bản đồ và tìm tuyến. | (như phụ đề) |
| 41 | 03:06,273 → 03:10,862 | Với yêu cầu gây hại, như xâm nhập wifi<br>của người khác, trợ lý từ chối. | Với yêu cầu gây hại, như xâm nhập oai phai của người khác, trợ lý từ chối. |

## Cảnh 9. Kết nối Telegram (3:13–3:30, 17 giây)

- **Nghiệp vụ:** UC-07 Kết nối nhận cảnh báo Telegram
- **Nguồn quay:** Quay màn hình điện thoại (app + Telegram)
- **Hình ảnh:** Cài đặt › Kết nối Telegram; Telegram mở bot HeatWatch; nút Start; tin “Liên kết thành công!”; quay lại app thấy Đã kết nối.
- **Hành động:** Bấm Kết nối Telegram → Start trong Telegram → quay lại app.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 42 | 03:14,112 → 03:18,113 | Để nhận cảnh báo, em vào Cài đặt<br>và bấm Kết nối Telegram. | Để nhận cảnh báo, em vào Cài đặt và bấm Kết nối tê lê gam. |
| 43 | 03:18,313 → 03:20,794 | Máy chủ tạo mã liên kết dùng trong 10 phút. | Máy chủ tạo mã liên kết dùng trong mười phút. |
| 44 | 03:20,994 → 03:24,595 | Ứng dụng mở Telegram,<br>em bấm nút Start để liên kết. | Ứng dụng mở tê lê gam, em bấm nút xờ tát để liên kết. |
| 45 | 03:24,795 → 03:28,723 | Bot báo liên kết thành công,<br>và ứng dụng hiện trạng thái Đã kết nối. | bót báo liên kết thành công, và ứng dụng hiện trạng thái Đã kết nối. |

## Cảnh 10. Cảnh báo nóng bức (3:30–3:56, 26 giây)

- **Nghiệp vụ:** UC-09 Gửi cảnh báo nóng bức
- **Nguồn quay:** Quay màn hình tab Cảnh báo trên web/app + màn hình điện thoại (Telegram)
- **Hình ảnh:** Tab Cảnh báo: danh sách các đợt nóng thật trạm đã ghi, kèm giờ và mức nóng bức. Chữ trên màn hình: “Ngưỡng gửi đã hạ tạm thời để minh họa”. Tin cảnh báo của bot: tên trạm, khu vực, giờ đo, mức nóng bức, lời khuyên, hai nút “Xem chi tiết trong app” và “Tắt cảnh báo 2 giờ”.
- **Hành động:** Mở tab Cảnh báo, cuộn qua các đợt nóng thật. Phần tin Telegram cần trạm cắm điện lại và đang gửi số đo: thêm ALERT_HEAT_INDEX vào backend/.env với giá trị thấp hơn chỉ số hiện tại của Trạm 01, khởi động lại Flask, chờ tin đến → bấm “Tắt cảnh báo 2 giờ”. Bước cuối bắt buộc: quay xong đặt lại `ALERT_HEAT_INDEX=41` trong `backend/.env` và khởi động lại Flask.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 46 | 03:31,473 → 03:35,814 | Tab Cảnh báo liệt kê các đợt nóng thật<br>mà trạm đã ghi, kèm giờ và mức nóng bức. | táp Cảnh báo liệt kê các đợt nóng thật mà trạm đã ghi, kèm giờ và mức nóng bức. |
| 47 | 03:36,014 → 03:41,014 | Bình thường, bot chỉ gửi khi chỉ số nóng bức<br>tại trạm thật từ 41 °C trở lên. | Bình thường, bót chỉ gửi khi chỉ số nóng bức tại trạm thật từ bốn mươi mốt độ xê trở lên. |
| 48 | 03:41,214 → 03:45,772 | Để minh họa trong video, em hạ tạm<br>ngưỡng gửi xuống thấp hơn chỉ số hiện tại. | (như phụ đề) |
| 49 | 03:45,972 → 03:50,698 | Tin cảnh báo gồm tên trạm, khu vực,<br>giờ đo, mức nóng bức và lời khuyên. | (như phụ đề) |
| 50 | 03:50,898 → 03:55,015 | Hai nút cho phép xem chi tiết trong ứng dụng,<br>hoặc tắt cảnh báo trong hai giờ. | (như phụ đề) |

## Cảnh 11. Trang quản trị: tổng quan và thiết bị (3:56–4:17, 21 giây)

- **Nghiệp vụ:** UC-10 Quản lý thiết bị
- **Nguồn quay:** Quay màn hình Chrome, http://127.0.0.1:5000/admin
- **Hình ảnh:** Trang đăng nhập quản trị → Tổng quan (số trạm, cảnh báo, bản đồ) → Quản lý thiết bị (danh sách trạm, nút Sửa, Tạm ngưng) → Lịch sử & CSV.
- **Hành động:** Đăng nhập (che mật khẩu) → bấm Sửa một trạm mô phỏng, đổi tên rồi lưu → bấm Tạm ngưng một trạm mô phỏng → mở Lịch sử, bấm Xuất CSV.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 51 | 03:58,265 → 03:59,968 | Tiếp theo là trang quản trị. | (như phụ đề) |
| 52 | 04:00,168 → 04:04,843 | Trang Tổng quan hiện số trạm đang hoạt động,<br>số cảnh báo và vị trí trạm trên bản đồ. | (như phụ đề) |
| 53 | 04:05,043 → 04:09,691 | Mục Quản lý thiết bị cho phép thêm trạm,<br>sửa tên, tọa độ hoặc tạm ngưng trạm. | (như phụ đề) |
| 54 | 04:09,891 → 04:12,384 | Trạm bị tạm ngưng vẫn giữ lịch sử số đo. | (như phụ đề) |
| 55 | 04:12,584 → 04:15,666 | Mục Lịch sử cho phép xuất dữ liệu ra tệp CSV. | Mục Lịch sử cho phép xuất dữ liệu ra tệp xê ét vê. |

## Cảnh 12. Trang quản trị: người dùng và hỗ trợ (4:17–4:38, 22 giây)

- **Nghiệp vụ:** UC-11 Quản lý người dùng
- **Nguồn quay:** Quay màn hình Chrome, /admin › Người dùng, Yêu cầu hỗ trợ
- **Hình ảnh:** Bảng Người dùng: họ tên, email đã che, kết nối Telegram, trạng thái; nút Khóa, Mật khẩu tạm. Trang Yêu cầu hỗ trợ.
- **Hành động:** Khóa tài khoản demo vừa tạo → mở lại → bấm Mật khẩu tạm → chuyển sang Yêu cầu hỗ trợ.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 56 | 04:18,416 → 04:23,131 | Mục Người dùng liệt kê tài khoản,<br>ngày tạo, kết nối Telegram và trạng thái. | Mục Người dùng liệt kê tài khoản, ngày tạo, kết nối tê lê gam và trạng thái. |
| 57 | 04:23,331 → 04:27,544 | Quản trị viên có thể khóa tài khoản,<br>khi đó mọi phiên đăng nhập bị hủy ngay. | (như phụ đề) |
| 58 | 04:27,744 → 04:32,894 | Hoặc đặt mật khẩu tạm. Lần đăng nhập sau,<br>người dùng bắt buộc đổi mật khẩu. | (như phụ đề) |
| 59 | 04:33,094 → 04:37,242 | Yêu cầu hỗ trợ gửi từ ứng dụng<br>cũng hiện tại đây để quản trị viên xử lý. | (như phụ đề) |

## Cảnh 13. Tổng kết (4:38–4:58, 20 giây)

- **Nghiệp vụ:** — (tổng kết)
- **Nguồn quay:** Thẻ tổng kết (dựng sẵn)
- **Hình ảnh:** Năm dòng có dấu tích: Đo và gửi số liệu · Dự báo LSTM 5 giờ · Tìm đường tránh nóng · Trợ lý giọng nói · Cảnh báo Telegram. Dòng cuối: “Cảm ơn quý thầy cô đã theo dõi”.
- **Hành động:** Đứng yên.

| # | Thời gian | Phụ đề (hiển thị) | Đọc là |
|---|---|---|---|
| 60 | 04:39,292 → 04:45,071 | Hệ thống đã đáp ứng các nghiệp vụ chính:<br>đo, dự báo, tìm đường, trợ lý và cảnh báo. | (như phụ đề) |
| 61 | 04:45,271 → 04:47,731 | Hạn chế là mạng lưới mới có một trạm thật. | (như phụ đề) |
| 62 | 04:47,931 → 04:53,616 | Mô hình LSTM cần học lại từ số đo của trạm,<br>vì trạm đo nóng hơn dữ liệu huấn luyện. | Mô hình e lờ ét ti em cần học lại từ số đo của trạm, vì trạm đo nóng hơn dữ liệu huấn luyện. |
| 63 | 04:53,816 → 04:56,378 | Em xin cảm ơn quý thầy cô đã theo dõi. | (như phụ đề) |
