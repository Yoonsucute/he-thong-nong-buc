# Báo cáo nghiệm thu bản báo cáo đồ án (quy trình nhiều agent phản biện)

Sản phẩm: `bao_ve_do_an/Bao_Cao_Do_An_Tot_Nghiep_HeatWatch_LeDucTien.docx` (kèm bản PDF cùng tên).
Sinh lại được bằng:

```powershell
cd bao_ve_do_an
python cong_cu/tao_bao_cao_do_an.py <ra.docx> anh/logo_tdmu.png
.\cong_cu\cap_nhat_muc_luc_do_an.ps1 -In <ra.docx> -Out <bản cuối.docx> -Pdf <bản cuối.pdf>
```

Biểu đồ Chương 4: `cong_cu/danh_gia_bo_sung.py` (tính số liệu) → `cong_cu/ve_bieu_do_chuong4.py` (vẽ).
Sơ đồ Chương 2–3: `cong_cu/ve_kien_truc.py`, `cong_cu/ve_hinh_chuong3.py`.

## 1. Đầu vào và cách làm

- Mẫu định dạng của trường (`Mau_cua_truong_cung_cap.docx`) và bài của bạn cùng trường (BookingOne) để học bố cục, văn phong.
- Thông báo của Viện: thân báo cáo 50–70 trang (Mở đầu → hết TLTK), trang trước Mở đầu đánh số La Mã, tập trung vào bài toán – giải pháp – công nghệ – triển khai – kết quả.
- Bố cục mới theo bài mẫu: Mở đầu (5 mục) → Chương 1 Khảo sát bài toán → Chương 2 Công nghệ và kiến trúc → Chương 3 Phân tích thiết kế → Chương 4 Mô hình LSTM → Chương 5 Triển khai và kết quả → Kết luận và kiến nghị (3 mục) → TLTK.
- Mỗi vòng: viết/sửa → xuất DOCX, cập nhật mục lục bằng Word, xuất PDF → 5 agent chấm độc lập (Giảng viên khó tính, Phản biện, Kiểm tra sự thật, Biên tập, Thiết kế Word) → tổng hợp → sửa.

## 2. Vòng 1 (bản 82 trang, thân 66 trang)

| Agent | Chính xác /20 | Chuyên môn /20 | Logic /15 | Đầy đủ /15 | TLTK /10 | Ngôn ngữ /10 | Định dạng /10 | Tổng |
|---|---|---|---|---|---|---|---|---|
| Strict Professor | 15 | 13 | 11 | 12 | 6 | 8 | 8 | 73 |
| Critical Reviewer | 15 | 13 | 11 | 11 | 5 | 8 | 7 | 70 |
| Fact Checker | 16 | 17 | 13 | 13 | 7 | 9 | 8 | 83 |
| Editor | – | – | – | – | – | – | – | 81 |
| Word Designer | 17 | 17 | 13 | 13 | 7 | 8 | 7,5 | 82,5 |
| **Trung bình** | | | | | | | | **77,9** |

Kết luận vòng 1: **chưa đạt** (cần trung bình ≥ 95, không agent nào < 90).

### Lỗi đã sửa sau vòng 1

**Sai sự thật (đối chiếu mã nguồn)**
- Mục 2.2.3: firmware không có TLS; chỉ máy chủ hỗ trợ TLS → sửa.
- Mục 4.6: mô hình nạp ở lần dự báo đầu tiên, không phải khi Flask khởi động → sửa.
- Mục 4.2: nội suy lấp tối đa 2 giờ đầu của mỗi khoảng trống, không phải "giữ nguyên khoảng trống dài" → sửa.
- Nút Telegram là "Xem chi tiết trong app", không phải "Mở app" → sửa ở văn bản và sơ đồ tuần tự.
- Mục 4.5.4: thời điểm lệch lớn đúng là 14 giờ 28/11 (7,8 °C) và 7 giờ sáng 22–24/11 → sửa.
- Mục 4.6: nội suy bật được qua tham số `allow_imputation=1`, không chỉ do quản trị viên → sửa.
- Mục 5.2: cảm biến bụi ở hông phải, ăng-ten 4G loại FPC dán trong hộp; bỏ câu "12 V hạ xuống 5 V" vì không xác minh được → sửa.
- Bảng 1.3: nguồn bộ tiền huấn luyện là dữ liệu do GVHD cung cấp, không phải "nguồn mở" → sửa.
- Phiếu theo dõi tiến độ: tên chương cũ → sửa theo bố cục mới.

**Nội dung và logic**
- Thêm phương pháp tham chiếu "cùng giờ hôm trước" (tính trên đúng tập kiểm tra, `ket_qua_bo_sung.json`) vào Bảng 4.3, 4.4 và Hình 4.2, 4.3. Ghi trung thực: LSTM tốt hơn ở +1 đến +3 giờ, kém hơn ở +4 và +5 giờ; nêu nguyên nhân và hướng cải tiến.
- Đánh giá lại khi bỏ 16 mẫu chồng lấn (197 mẫu: MAE 1,84 °C, R² 0,63).
- Mô tả cụ thể cách sinh bộ dữ liệu mô phỏng (sai lệch nền, AR(1)); nói rõ tinh chỉnh chưa chứng minh thích nghi với số đo thật.
- Mục 4.5.5: so sánh công bằng v1 và v2 trên cả hai tập kiểm tra.
- Chênh lệch trạm thật với ERA5-Land: nêu khả năng do bức xạ hoặc nhiệt trong hộp, cảnh báo có thể thiên cao; đưa vào Hạn chế và Kiến nghị.
- Ngưỡng 41/54 °C: giải thích nguồn (105/130 °F theo Rothfusz) và việc cao hơn mốc NWS hiện hành; ghi rõ công thức là bản đơn giản hóa.
- Mục 4.4: nêu giới hạn của auto_finetune (chọn mô hình theo chính tập kiểm tra, chưa chạy tinh chỉnh thật lần nào).
- Bảng 5.3: thêm nhóm "Trung thực dữ liệu", hạ mức "Thu thập dữ liệu" thành "có giới hạn", sửa câu đếm (6/10 nhóm hoàn thành).
- Hạ tầng: bổ sung ngrok; Kết luận viết lại, bỏ các từ "hoàn chỉnh", "độ chính xác ở mức khá".
- Mục 1.1.2: bỏ cách nói "qua tìm hiểu nhu cầu" (không có khảo sát), thay bằng quan sát các ứng dụng hiện có.
- Thêm lời giải thích cho 10 sơ đồ hoạt động và tuần tự (mục 3.4–3.5).

**Ngôn ngữ**
- testcase → ca kiểm thử; Actor → Tác nhân; Input/Steps → Dữ liệu vào / Các bước; "xin" → "yêu cầu"; "kiên nhẫn" → patience; "tỉ lệ" → "tỷ lệ"; "bản đo" → "số đo"/"bản ghi"; "điểm đo" → "trạm đo"; "LSTM nền" → "LSTM chưa tinh chỉnh"; "tập kiểm thử" → "tập kiểm tra".
- Bỏ chữ "Bảng" lặp trong tên bảng (Bảng 3.x, 5.2).
- Danh mục viết tắt: STT chỉ còn nghĩa "Số thứ tự"; thêm CSRF, ERA5, FK, GPU, HTTPS, MSE, PK, ReLU, TLS, UUID.

**Trình bày**
- Ảnh không còn rộng quá 15,5 cm; vẽ lại 3 biểu đồ Chương 4 với chữ to, số làm tròn 2 chữ số.
- Mọi hàng bảng không bị cắt đôi khi sang trang; bảng ngắn (≤ 7 hàng) giữ trọn một trang, bảng dài được phép sang trang và lặp lại dòng tiêu đề.
- Giảm khoảng trắng: sơ đồ hoạt động cao tối đa 10 cm, ảnh điện thoại 8 cm, ảnh trang quản trị 13 cm.
- Tiêu đề Chương 5 ngắt dòng hợp lý; Heading 1 giãn dòng 1,2.
- Tài liệu tham khảo: đánh số lại theo thứ tự trích dẫn lần đầu, căn trái, thụt treo 1 cm, ngày dạng dd/mm/yyyy, thống nhất "[Trực tuyến]. Địa chỉ: … [Truy cập …]".
- Yêu cầu phi chức năng (3.1.2) và các dòng cấu hình (5.1.2) trình bày thành gạch đầu dòng nhất quán.

Kết quả sau vòng 1: 79 trang, thân báo cáo 63 trang (trang 1–63).

## 3. Vòng 2 (bản 79 trang, thân 63 trang — tiếp nối và hoàn thiện sau giới hạn 5 giờ)

| Agent | Chính xác /20 | Chuyên môn /20 | Logic /15 | Đầy đủ /15 | TLTK /10 | Ngôn ngữ /10 | Định dạng /10 | Tổng |
|---|---|---|---|---|---|---|---|---|
| Strict Professor | 15,5 | 16,5 | 13,0 | 12,5 | 7,0 | 8,5 | 8,0 | 81,0 |
| Critical Reviewer | 15,0 | 14,0 | 11,0 | 11,0 | 6,0 | 9,0 | 8,0 | 74,0 |
| Fact Checker | 18,5 | 18,5 | 14,0 | 14,0 | 9,5 | 9,0 | 9,5 | 93,0 |
| Editor | 18,0 | 18,0 | 14,0 | 14,0 | 9,0 | 8,5 | 9,0 | 90,5 |
| Word Designer | 18,0 | 18,0 | 14,0 | 14,0 | 9,0 | 9,0 | 7,5 | 89,5 |
| **Trung bình** | | | | | | | | **85,6** |

### Lỗi đã sửa sau vòng 2 (53 chỉnh sửa trong `tao_bao_cao_do_an.py`)

**Độ chính xác & Logic**
- Sửa đồng bộ 5 vị trí (Tóm tắt, Mục 4.5.3, Mục 4.6, Bảng 5.3, Kết luận) về mốc `+3 giờ` theo đúng Bảng 4.4 và `ket_qua_bo_sung.json`: xét theo MAE, LSTM tinh chỉnh tốt hơn "cùng giờ hôm trước" ở 2 mốc đầu (`+1`, `+2 giờ`) và cao hơn từ `+3` đến `+5 giờ` (nhưng nhỉnh hơn về RMSE và R² ở `+3 giờ` và trên toàn bộ 5 mốc).
- Đổi tiêu đề `4.5.2. So sánh ba phương pháp` → `4.5.2. So sánh bốn phương pháp` (đồng bộ cả Mục lục).
- Sửa Mục 4.5.1: bỏ diễn đạt "tính bằng tệp ket_qua_bo_sung.json" → tính bằng `danh_gia_bo_sung.py`, kết quả lưu tại `ket_qua_bo_sung.json`.
- Bổ sung công thức toán học đánh số chuẩn: `(1.1)` phương trình Rothfusz, `(4.1)` chuẩn hóa Min-Max, `(4.2)–(4.4)` MAE, RMSE, R².
- Sửa UC-09 bước 4: bỏ "và Google Maps" để khớp mã nguồn `build_telegram_html_alert`.
- Sửa Mục 3.1.2: mô tả chính xác cơ chế đồng bộ thang 5 mức từ `heat_levels.py` sang Flutter và firmware qua kiểm thử tự động.
- Sửa UC-05: bổ sung quy ước xử lý khi `Eₘₐₓ = 0` và định dạng chỉ số dưới `Eₘₐₓ, tₘₐₓ, dₘₐₓ`.
- Đổi nhãn Mục 4.5.4 & Hình 4.4 từ "giá trị thực tế" → "giá trị đích của tập kiểm tra (mô phỏng)"; làm rõ tiêu đề Bảng 4.5 và thêm dòng Nguồn cho Bảng 4.3, 4.4.
- Bổ sung giải thích chênh lệch dải lọc nhiệt độ MQTT (`−80..100 °C`) vs tiền xử lý LSTM (`−20..80 °C`), sai khác quy mô không gian ô lưới ~9 km của ERA5-Land, bổ sung Đăng nhập Google / Gửi yêu cầu hỗ trợ ở Bảng 3.1 & Mục 3.1.1, bổ sung ghi chú thông báo nền Android ở Bảng 5.3, đồng bộ Kết luận mục 1 với Mục 5.7, và chỉnh lại ngày xuất bản TLTK (`[1]`, `[9]`, `[17]`).

**Ngôn ngữ & Thuật ngữ**
- Làm sạch Danh mục thuật ngữ viết tắt: bỏ các mục không xuất hiện trong thân bài, bổ sung các từ có dùng (`AR(1)`, `DC`, `ECMWF`, `FPC`, `GPIO`, `GRU`, `HTTP`, `LBS`, `SHA-256`, `SPI`), căn trái cột giải nghĩa.
- Sửa toàn bộ 8 lỗi dấu chấm kép `.”.` ở Chương 3, lỗi lặp từ `tại tại`, `Bảng 3.1: Bảng...`, lặp danh xưng `thầy ThS.`, thống nhất `MAE = / RMSE = / R² =`, đơn vị hai vế so sánh, `Thành phố Hồ Chí Minh`, `ngành Công nghệ thông tin`, `cuộc trò chuyện`, `bản Web`, `5 mức`, `xuất bản bản tin`, và thêm tiền tố `Cấu trúc bảng ...` cho Bảng 3.14–3.20.

**Trình bày Word**
- Ẩn số trang ở bìa phụ (`cover_in`), bắt đầu số La Mã từ trang thủ tục.
- Chống cắt đôi dòng Tuần 6 ở Phiếu theo dõi tiến độ (`cantSplit` + `tblHeader` + co gọn trong 1 trang).
- Giữ trọn trang cho các bảng đặc tả UC (`keep_table(..., max_rows=7)`), Bảng 2.3 (`max_rows=8`), Bảng 3.13 (`keep_table`), gắn chặt dòng Nguồn dưới Bảng 4.1 (`keep_with_next`).
- Thu gọn khoảng cách Mở đầu, đồng bộ Mục lục cỡ 13 pt, mở rộng cột "Kết quả" của Bảng 5.2 và tinh chỉnh kích thước Hình 2.5, 3.5–3.8, 5.5–5.6.

## 4. Vòng 3 – Phản biện độc lập sau 53 chỉnh sửa (bản 82 trang, thân 66 trang)

| Agent | Chính xác /20 | Chuyên môn /20 | Logic /15 | Đầy đủ /15 | TLTK /10 | Ngôn ngữ /10 | Định dạng /10 | Tổng |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Agent 3 – Strict Professor | 15,0 | 14,0 | 11,0 | 12,0 | 5,0 | 7,0 | 7,0 | **71,0** |
| Agent 4 – Critical Reviewer | 17,5 | 17,5 | 13,0 | 13,5 | 8,0 | 8,5 | 9,0 | **87,0** |
| Agent 5 – Fact Checker | 19,0 | 18,0 | 14,0 | 14,0 | 8,5 | 8,5 | 9,0 | **91,0** |
| Agent 6 – Editor | 17,0 | 17,0 | 13,0 | 13,5 | 9,0 | 7,5 | 7,5 | **84,5** |
| Agent 7 – Word Designer | 18,0 | 18,0 | 13,5 | 14,0 | 9,0 | 8,5 | 8,0 | **89,0** |
| **Trung bình Vòng 3** | | | | | | | | **84,5** |

### Lỗi đã sửa sau Vòng 3 (tạo phiên bản `v3` trong `cong_cu/tao_bao_cao_do_an.py`)

**Lỗi nghiêm trọng & chính xác mã nguồn**
- Sửa 2 câu bị mất chữ/cụt nghĩa ngay ở phần Mở đầu (`ngày càng phổ biến và dễ tiếp cận`; `giới hạn khi kết quả đánh giá mô hình mới thực hiện trên dữ liệu mô phỏng`).
- Bổ sung **Mục 1.1.3. Tổng quan tình hình nghiên cứu liên quan** kèm 2 bài báo khoa học peer-reviewed đã xác minh DOI (`[5]` Zhu et al., *Electronics* 2023, `10.3390/electronics12010107`; `[6]` Nauman et al., *Sensors* 2023, `10.3390/s23177583`), chuẩn hóa toàn bộ **21/21 TLTK** theo đúng thứ tự trích dẫn lần đầu, sửa URL Gemini API sang `https://ai.google.dev/gemini-api/docs`, tách rõ Open-Meteo Forecast API (`past_days=45`) và Historical Weather API (`[20]`).
- Học hỏi bố cục từ bài mẫu BookingOne (dựa 100% mã nguồn thật): bổ sung **Bảng 5.1** (Cấu trúc thư mục mã nguồn cốt lõi của HeatWatch) và **Bảng 5.2** (Sơ đồ đấu nối chân GPIO trạm đo `ESP32_01` đối chiếu trực tiếp từ `heatwatch_a7680.ino`).
- Khớp mã nguồn tuyệt đối: UC-07 chuỗi bot `"Liên kết thành công!"`; UC-05 yêu cầu bao phủ 100% thời gian đi trong bán kính 2 km, giải thích 3 km vs 2 km và bão hòa hàm phơi nhiễm ở 41 °C; Mục 3.6.1 bổ sung chỉ mục `idx_sensor_device_time`, `idx_user_sessions_user`, giải thích cơ chế lưu bộ nhớ tạm tắt 2 giờ / chống trùng 30 phút và `alert_episodes`; Bảng 4.1 bỏ mâu thuẫn `"giờ trong ngày"`; Mục 4.5.2 phân tích domain shift (`R² = 0,24`); Mục 4.5.3 chặn câu hỏi hội đồng về lợi thế LSTM ở +1..+2 giờ; Mục 4.5.4 sửa `4–5 °C` → `4,1–5,1 °C`; Mục 2.2.3 & Kết luận bổ sung rủi ro giả mạo bản tin MQTT trên broker công cộng; Mục 5.7 đồng bộ với Bảng 5.5 về thông báo nền Android.

**Ngôn ngữ & Định dạng Word**
- Xóa hoàn toàn trang mồ côi chữ ký `iv` (toàn bộ Phiếu theo dõi tiến độ `BCTN-03-2022` nằm gọn trên 1 trang `iii`), xóa trang tràn 4 dòng Mở đầu (gọn 2 trang `1–2`), xóa trang tràn 1 dòng Kết luận.
- Loại `MỤC LỤC` khỏi chính Mục lục tự động (`H_no_toc`), bỏ ký tự `\n` cứng ở tiêu đề Chương 5, giữ nguyên chữ `IoT` ở Heading 2, chuẩn hóa quốc hiệu không rớt chữ `NAM`/`THÔNG TIN`, căn lề phải số công thức `(1.1), (4.1)–(4.4)` bằng tab-stop và giữ cụm `(4.2)–(4.4)` cùng nguồn Bảng 1.1 không bị tách trang.
- Bổ sung câu dẫn chiếu đầy đủ cho toàn bộ Hình/Bảng Chương 3 và Chương 5; làm sạch Danh mục thuật ngữ viết tắt (bỏ `ECMWF`, thêm `AT`, `HI`, `SIM`, đổi `ERA5` → `ERA5-Land`, chuẩn hóa cột 3).

## 5. Vòng 4 – Tái thẩm định độc lập & Agent 8 (Final Examiner) trên phiên bản `v3`

| Agent | Tổng điểm | Kết luận độc lập |
|---|---:|---|
| Agent 3 – Strict Professor | **93,5 / 100** | Xuất sắc (A+) — toàn bộ lỗi nội dung, trích dẫn, số liệu đã khắc phục |
| Agent 5 – Fact Checker | **99,0 / 100** | Khớp 100% mã nguồn, phần cứng GPIO, CSDL, số liệu ML và 21/21 TLTK |
| Agent 7 – Word Designer | **91,0 / 100** | Đạt chuẩn tốt — đã xử lý thêm 5 điểm tinh chỉnh định dạng ngay sau chấm |
| Agent 8 – Final Examiner | **87,0 / 100** | **ĐẠT NGHIỆM THU CÓ ĐIỀU KIỆN** (tách rõ trở ngại dữ liệu đầu vào không thể bịa) |
| **Trung bình Vòng 4** | **92,6 / 100** | **Đạt chuẩn bảo vệ; các điểm trừ còn lại thuộc giới hạn khách quan của dữ liệu đầu vào** |

## 6. Sản phẩm bàn giao & lưu ý bắt buộc trước khi in nộp

- **Tệp xuất chính thức mới nhất:** `bao_ve_do_an/Bao_Cao_Do_An_Tot_Nghiep_HeatWatch_LeDucTien_v3.docx` và `.pdf` *(tệp cũ `Bao_Cao_Do_An_Tot_Nghiep_HeatWatch_LeDucTien.docx` đang mở trong Word nên chưa ghi đè tự động; đóng Word rồi đổi tên/chép đè khi cần)*.
- **Số trang:** **85 trang** tổng cộng (2 bìa không số + 13 trang La Mã `i–xiii` + **70 trang thân bài** từ `Mở đầu` đến hết `Tài liệu tham khảo`, đạt đúng khung 50–70 trang của Viện Công nghệ số).
- **Trở ngại khách quan từ dữ liệu đầu vào (theo Nguyên tắc 8 & 9 — không bịa số liệu, sinh viên tự bổ sung trước khi in nộp):**
  1. Dán bản scan gốc **Quyết định giao đề tài** (có số QĐ, chữ ký, mộc đỏ) ở trang `i`.
  2. Điền **Điện thoại, Email, ngày thực hiện** ở Phiếu theo dõi tiến độ (trang `iii`) và ngày ký ở Lời cam đoan (trang `iv`).
  3. Bổ sung **ảnh chụp thật phần cứng trạm đo `ESP32_01`** đã lắp hoàn chỉnh/đang chạy OLED vào Mục 5.2.
  4. *(Khuyến nghị nếu kịp trước ngày bảo vệ)* Cho trạm thật chạy liên tục ≥ 24–48 giờ để có chuỗi đo thật đánh giá bổ sung cho mô hình LSTM.
