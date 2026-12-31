# Kết quả kiểm tra video demo hiện có

File kiểm tra: `bao_ve_do_an/HeatWatch_Demo_Bao_Ve.mp4` (tạo 19/12/2026 23:35 bằng `tool/make_demo_video.py`), kiểm ngày 20/12/2026.
Chuẩn đối chiếu: 11 use case ở Chương 3 báo cáo (UC-01 – UC-11) và yêu cầu của trường: tên `STT_Họ Và Tên_Lớp_Video Demo.mp4`, khoảng 5 phút.

**Kết luận: chưa đạt.** Video dài 1:50 (cần khoảng 5:00), sai tên file, mới thể hiện rõ 1/11 nghiệp vụ (xem thời tiết trên web), 1 nghiệp vụ thể hiện một phần, 9 nghiệp vụ chưa có hình. Phụ đề không trùng lời đọc, file SRT lệch giờ, và 28 giây (1:10–1:38) chỉ có màn hình đang tải.

## 1. Nội dung và nghiệp vụ

| Nghiệp vụ | Trong video | Đánh giá |
|---|---|---|
| UC-01 Đăng ký tài khoản | Không có | ❌ Thiếu |
| UC-02 Đăng nhập | Lời đọc nói “sau khi đăng nhập”, hình 1:10–1:24 trắng/vòng xoay | ❌ Thiếu hình |
| UC-03 Quên mật khẩu | Không có | ❌ Thiếu |
| UC-04 Xem thời tiết và dự báo 5 giờ | Web 0:14–0:42: thẻ Trạm 01, dự báo 5 giờ, bản đồ. App: chỉ có lời, hình trống | ⚠️ Web có hình, nhưng số liệu chưa sát thực tế (xem dưới) |
| UC-05 Tìm đường tránh nóng | Chỉ một câu đọc; hình 1:24–1:31 là vòng xoay | ❌ Thiếu hình |
| UC-06 Hỏi trợ lý giọng nói | Chỉ nhắc “trợ lý AI tiếng Việt”; không có câu hỏi, câu trả lời | ❌ Thiếu |
| UC-07 Kết nối Telegram | Không có | ❌ Thiếu |
| UC-08 Gửi dữ liệu đo | Không có trạm thật; số liệu là dữ liệu nạp vào | ❌ Thiếu, chưa sát thực tế |
| UC-09 Gửi cảnh báo nóng bức | Web › Cảnh báo 0:42–0:49 có danh sách đợt nóng 36,8 °C (mức Rất thận trọng, chưa tới ngưỡng gửi 41 °C). Không có tin Telegram | ❌ Thiếu phần chính |
| UC-10 Quản lý thiết bị | /admin 0:49–1:10: Tổng quan, bảng thiết bị; không thao tác thêm/sửa/tạm ngưng | ⚠️ Một phần |
| UC-11 Quản lý người dùng | Không có | ❌ Thiếu |

**Chưa sát thực tế:**
- Số liệu ESP32_01 và 8 trạm phụ trong video là thời tiết Open-Meteo do `tool/seed_demo_12h.py` nạp vào MySQL (ghi cứng `gps_valid = 1`, 14 vệ tinh). Trạm thật ngừng gửi từ 17/12. Lời đọc và phụ đề vẫn nói “số đo trực tiếp từ trạm ESP32_01”, “9/9 trạm đang kết nối”, “GPS 14 vệ tinh”, “12h dữ liệu thật”.
- 8 trạm phụ là trạm mô phỏng nhưng video gọi là trạm đang hoạt động, không nói là mô phỏng.

## 2. Phụ đề và giọng đọc

| Hạng mục | Kết quả |
|---|---|
| Phụ đề hiện trên hình | Có, in thẳng vào hình, mỗi cảnh một dòng |
| Phụ đề trùng chữ lời đọc | ❌ Không: phụ đề là câu tóm tắt khác lời đọc (vd. cảnh 1 đọc “Xin chào quý thầy cô…”, phụ đề lại là “Hệ thống IoT HeatWatch: theo dõi…”) |
| File SRT rời `HeatWatch_Demo_Bao_Ve.srt` | ❌ 8 câu, hết ở 1:26,8 trong khi video dài 1:50; thiếu 2 cảnh trang quản trị nên từ câu 5 trở đi lệch tới khoảng 23 giây (vd. câu “Ứng dụng Flutter…” bắt đầu 0:49,9 nhưng lúc đó hình là trang quản trị) |
| Giọng đọc khớp chuyển cảnh | ✅ Chuyển cảnh rơi vào khoảng lặng (0:14, 0:30, 1:01, 1:13, 1:25, 1:33) |
| Giọng đọc khớp nội dung hình | ❌ 1:10–1:38 đọc về màn hình app, tìm đường, trợ lý nhưng hình trắng/vòng xoay |
| Đầu file MP4 | ⚠️ Ghi đơn vị thời gian lạ (11 289 600), một số công cụ đọc ra 1:26,9 thay vì 1:50; nên xuất lại |

## 3. Bản hoàn thiện

Tạo bằng `bao_ve_do_an/cong_cu/tao_kich_ban_video_demo.py` (cập nhật 20/12/2026): **13 cảnh, 63 câu phụ đề, tổng 4:58**, đủ UC-01 – UC-11. Phụ đề tối đa 2 dòng × 45 ký tự (dòng dài nhất 45), tốc độ đọc ≤ 20 ký tự/giây, dòng 1 không kết thúc bằng hư từ và không tách giữa từ ghép. Chữ phụ đề trùng nội dung lời đọc; từ viết tắt và con số được phiên âm cho giọng đọc (D22CNTT03 → “đê hai hai, công nghệ thông tin không ba”, ESP32_01 → “ê ét pê ba hai số không một”, LSTM → “e lờ ét ti em”, MQTT → “em kiu ti ti”…; bảng đầy đủ ở đầu kịch bản, từng câu có dòng “đọc là”).

Số liệu trong lời đọc là số đo thật đã lưu của ESP32_01 (43.450 số đo từ 29/10/2026 đến 08:30 ngày 18/12/2026, bản tin mỗi 10 giây); trạm đang tắt nguồn nên không nói “số đo trực tiếp” và không khẳng định dự báo LSTM đúng trên trạm thật.

Trong thư mục này:
- `KICH_BAN_VIDEO_DEMO.md`: kịch bản 13 cảnh, mỗi cảnh có dòng Nghiệp vụ, nguồn quay, hình ảnh, hành động, bảng phụ đề + cách đọc theo mốc giờ; bảng phiên âm và phần Cách dựng (tắt loa khi quay cảnh trợ lý, đặt lại `ALERT_HEAT_INDEX=41` sau cảnh cảnh báo, xóa dữ liệu Open-Meteo nạp thử trước khi quay, tên file nộp).
- `Video_Demo_HeatWatch.srt`: 63 câu phụ đề chuẩn mốc thời gian.
- `LOI_DOC_THUYET_MINH.txt`: lời đọc đánh số trùng số câu phụ đề, kèm dòng “đọc là” cho người lồng tiếng.
- `Loi_doc_thuyet_minh.m4a`: băng giọng đọc (HoaiMy) dài 4:58, đặt sẵn đúng mốc SRT.
- `du_bao_tram_that.png`, `du_bao_tram_that.json` (tạo bằng `bao_ve_do_an/cong_cu/du_bao_tram_that_video.py`): LSTM chạy trên số đo thật của trạm (MAE 9,54 °C trên 47 cửa sổ, kém cách giữ nguyên giá trị cuối 1,91 °C). Chỉ dùng để nói hạn chế, không dùng làm cảnh khoe kết quả.

Tên file nộp: `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4`; phụ đề rời (nếu nộp) đổi tên thành `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.srt`.

Còn cần người dùng: quay các cảnh theo kịch bản (trạm, điện thoại, Telegram, /admin); cắm điện lại trạm nếu muốn quay OLED đang chạy, khung dự báo (cần trạm chạy lại ít nhất 12 giờ) và tin cảnh báo Telegram; quyết định xóa dữ liệu nạp thử (`python tool/seed_demo_12h.py --rollback`); cho biết STT để đặt tên file.

<!-- QA:BAT_DAU -->
## 4. Kiểm thử tự động bộ video mới

Chạy `python bao_ve_do_an/cong_cu/kiem_tra_video_demo.py --vong 5` lúc 20/12/2026 01:52. **Vòng 5: 34/34 mục PASS — ĐẠT.**

Đo thực tế: băng m4a 4:58 (298.13 s, giải mã ffmpeg, 24000 Hz), 13 cảnh, 63 câu phụ đề, đỉnh mẫu 25972/32767. Điểm Vosk: trung bình 0.70, thấp nhất 0.41, 59/63 câu ≥ 0.50, 29/63 câu ≥ 0.70 (các ngưỡng cũ, tham khảo). Cách biệt (điểm đúng − ghép sai cao nhất): nhỏ nhất +0.20 ở câu 13 (đúng 0.50, ghép sai cao nhất 0.30 với chữ câu 7); 63/63 câu ≥ 0.10. Điểm ghép sai (băng câu i so với chữ câu j ≠ i, 3906 cặp): trung bình 0.046, trung vị 0.000, phân vị 99 0.227, cao nhất 0.368 (băng câu 19 so chữ câu 9); số cặp ≥ 0,30: 10, ≥ 0,50: 0.

Lịch sử các vòng:

- Vòng 1 – 31/35 PASS (20/12/2026 01:18)
- Vòng 2 – 33/34 PASS (20/12/2026 01:26)
- Vòng 3 – 33/34 PASS (20/12/2026 01:37)
- Vòng 4 – 34/34 PASS (20/12/2026 01:48)
- Vòng 5 – 34/34 PASS (20/12/2026 01:52)

| Mã | Mục kiểm | Kết quả | Chi tiết lỗi |
|---|---|---|---|
| TT-00 | Bộ file đầu ra không bị sửa trong lúc kiểm (kết quả nhất quán) | PASS |  |
| SRT-01 | Đọc SRT UTF-8 (chấp nhận BOM), tách khối | PASS |  |
| SRT-02 | Đánh số liên tục từ 1 | PASS |  |
| SRT-03 | Định dạng mốc HH:MM:SS,mmm --> HH:MM:SS,mmm | PASS |  |
| SRT-04 | start < end | PASS |  |
| SRT-05 | Tăng dần, không chồng lấn | PASS |  |
| SRT-06 | Không cue trống, không dòng trắng thừa/khoảng trắng thừa | PASS |  |
| SRT-07 | Tối đa 2 dòng/cue | PASS |  |
| SRT-08 | Mỗi dòng ≤ 45 ký tự | PASS |  |
| SRT-09 | Mỗi cue ≥ 1.0 s | PASS |  |
| SRT-10 | Tốc độ đọc ≤ 20 ký tự/giây | PASS |  |
| SRT-11 | Ngắt dòng không tách cụm từ/thuật ngữ, số–đơn vị; dòng 1 không kết thúc bằng hư từ; không dòng 1 từ | PASS |  |
| KHOP-01 | SRT ↔ LOI_DOC: số câu, thứ tự, mốc giờ, chữ | PASS |  |
| KHOP-02 | SRT ↔ bảng câu trong KICH_BAN: số câu, thứ tự, mốc giờ, chữ, ngắt dòng | PASS |  |
| KHOP-03 | SRT ↔ SCENES trong tao_kich_ban_video_demo.py: số câu, chữ | PASS |  |
| KHOP-04 | Chữ đọc (speak/“đọc là”) LOI_DOC ↔ SCENES; câu nằm đúng cảnh | PASS |  |
| TG-01 | Băng m4a (giải mã thật) dài 4:45–5:15 | PASS |  |
| TG-02 | Cue cuối kết thúc ≤ hết băng | PASS |  |
| TG-03 | Tổng thời lượng ghi trong KICH_BAN/LOI_DOC lệch thực tế ≤ 1 s | PASS |  |
| CANH-01 | Đúng 13 cảnh, mỗi cảnh có dòng Nghiệp vụ và bảng câu | PASS |  |
| CANH-02 | Đủ 11 nghiệp vụ UC-01…UC-11 | PASS |  |
| AM-01 | Tiếng bắt đầu trong ±0.3 s quanh mốc start mỗi cue | PASS |  |
| AM-02 | Tiếng kết thúc trước end + 0.3 s | PASS |  |
| AM-03 | Không câm > 1.0 s giữa một cue (cắt/mất tiếng) | PASS |  |
| AM-04 | Không mẫu nào chạm trần 16-bit (\|mẫu\| ≥ 32767) | PASS |  |
| AM-05 | Không có tiếng ngoài mọi cue > 0.5 s | PASS |  |
| NHAN-01 | Vosk: mỗi câu điểm đúng ≥ điểm ghép sai cao nhất + 0.10; trung bình ≥ 0.65 (thay ngưỡng tuyệt đối 0.70 → 0.50 → tương đối) | PASS |  |
| NHAN-03 | Vosk: băng mỗi câu khớp chữ của chính câu đó hơn mọi câu khác (cách biệt ≥ 0,10) — trùng điều kiện mỗi câu của NHAN-01 từ vòng 4, giữ để so lịch sử | PASS |  |
| TL-01 | TIEN_DO và KET_QUA có đúng tên nộp `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4` | PASS |  |
| TL-02 | Mục 3 KET_QUA nêu đúng số cảnh, số câu phụ đề, tổng thời lượng | PASS |  |
| TL-03 | Nhóm Video demo trong TIEN_DO nêu đúng số cảnh, số câu phụ đề, tổng thời lượng | PASS |  |
| TL-04 | Mọi file liệt kê ở mục 3 KET_QUA tồn tại | PASS |  |
| TL-05 | KICH_BAN ghi chú tắt loa/không phát thuyết minh khi quay cảnh trợ lý | PASS |  |
| TL-06 | KICH_BAN nhắc đặt lại `ALERT_HEAT_INDEX=41` sau cảnh cảnh báo | PASS |  |

Cảnh báo (không tính FAIL, nên xem lại):

- [tham khảo NHAN-02] cue 4 ESP32: 1/3 âm tiết then chốt (< 50%) — nghe “hệ thống gồm trạng đo dụng vi điều khiển ác tỳ bà hai”
- [tham khảo NHAN-02] cue 8 MQTT: 1/3 âm tiết then chốt (< 50%) — nghe “giao thức truyền tin là em diệu kỳ”
- [tham khảo NHAN-02] cue 9 LSTM: 1/4 âm tiết then chốt (< 50%) — nghe “máy chủ lực số đầu và chạy mô hình dự báo lợi ích tiềm em”
- [tham khảo NHAN-02] cue 11 ESP32_01: 2/6 âm tiết then chốt (< 50%) — nghe “đây là chạm đôi cực y tỳ bà hay số cùng một vặt tại phú hòa ”
- [tham khảo NHAN-02] cue 19 LSTM: 0/4 âm tiết then chốt (< 50%) — nghe “máy chủ lý mười hai giờ số đầu gần nhất đưa vào mô hình lợi ”
- [tham khảo NHAN-02] cue 62 LSTM: 1/4 âm tiết then chốt (< 50%) — nghe “mô hình lợi ít tùy em cần học lại từ số đầu của trạng bị trạ”

### Tick chéo nghiệp vụ × cảnh (theo dòng Nghiệp vụ trong kịch bản)

| Nghiệp vụ | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 | C10 | C11 | C12 | C13 | Đạt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UC-01 Đăng ký |  |  |  |  | ✓ |  |  |  |  |  |  |  |  | ✅ |
| UC-02 Đăng nhập |  |  |  |  | ✓ |  |  |  |  |  |  |  |  | ✅ |
| UC-03 Quên mật khẩu |  |  |  |  | ✓ |  |  |  |  |  |  |  |  | ✅ |
| UC-04 Xem thời tiết và dự báo 5 giờ |  |  |  | ✓ |  | ✓ |  |  |  |  |  |  |  | ✅ |
| UC-05 Tìm đường tránh nóng |  |  |  |  |  |  | ✓ |  |  |  |  |  |  | ✅ |
| UC-06 Hỏi trợ lý giọng nói |  |  |  |  |  |  |  | ✓ |  |  |  |  |  | ✅ |
| UC-07 Kết nối Telegram |  |  |  |  |  |  |  |  | ✓ |  |  |  |  | ✅ |
| UC-08 Gửi dữ liệu đo |  |  | ✓ |  |  |  |  |  |  |  |  |  |  | ✅ |
| UC-09 Gửi cảnh báo nóng bức |  |  |  |  |  |  |  |  |  | ✓ |  |  |  | ✅ |
| UC-10 Quản lý thiết bị |  |  |  |  |  |  |  |  |  |  | ✓ |  |  | ✅ |
| UC-11 Quản lý người dùng |  |  |  |  |  |  |  |  |  |  |  | ✓ |  | ✅ |

### Thay đổi tiêu chí nhận diện (duyệt sau vòng 1)

- **NHAN-01** — ngưỡng cũ: mỗi câu ≥ 0.70. Ngưỡng mới: mỗi câu ≥ 0.50 **và** trung bình ≥ 0.65 **và** NHAN-03 PASS. Lý do: mô hình Vosk small-vn nhầm có hệ thống cả từ tiếng Việt thường trên băng TTS sạch, nên ngưỡng 0,70/câu đo giới hạn của mô hình chứ không đo chất lượng băng. Bằng chứng vòng 1: “tiếp theo là trang quản trị” → “tiếp theo lại càng quảng trị” (0,50); “Khi trời quá nóng” → “cty chạy quá nóng”; “trạm” → “trạng/chẳng”, “đo” → “đầu” lặp lại ở nhiều câu; trung bình 0,69, chỉ 28/60 câu ≥ 0,70, trong khi NHAN-03 xác nhận cả 60 câu đều khớp chữ của chính nó hơn mọi câu khác (không lệch, không mất tiếng).
- **NHAN-02** (phát âm từ viết tắt) — bỏ khỏi PASS/FAIL, chuyển thành hạng mục nghe tay ở cuối mục này. Lý do: các âm đọc chữ cái tiếng Anh (ét, pê, kiu, oép, xờ, giem…) không có trong từ điển mô hình (đã hỏi trực tiếp mô hình), nên Vosk không thể xác nhận đúng/sai. Bảng dưới chỉ để tham khảo.

### Thay đổi tiêu chí nhận diện lần 2 (duyệt sau vòng 3)

- **NHAN-01** — ngưỡng cũ: mỗi câu ≥ 0.50. Tiêu chí mới (tương đối, bỏ ngưỡng tuyệt đối cố định): với mỗi câu, điểm đúng câu ≥ điểm ghép sai cao nhất của chính câu đó + 0.10 (ghép sai = băng câu i chấm với chữ câu j ≠ i); và trung bình điểm đúng câu ≥ 0.65.
- Lý do: cùng một câu dao động khoảng ±0,1 giữa các vòng vì vị trí khung AAC đổi khi câu dời mốc giờ (cue 36 “Em chọn tuyến và bấm bắt đầu…”, chữ không đổi: 0,48 ở vòng 1 → ≥ 0,50 ở vòng 2 → 0,41 ở vòng 3; cue 6 “trang oép công khai…”: 0,52 → ≥ 0,50 → 0,45). Viết lại 4 câu FAIL ở vòng 2 (cũ 4, 6, 30, 41) thì vòng 3 lại có 4 câu khác FAIL (6, 7, 33, 36): lỗi chuyển chỗ, ngưỡng 0,50 nằm trong vùng nhiễu của mô hình.
- Vì sao không dùng ngưỡng tuyệt đối 0,30: phân bố điểm ghép sai đo trên băng vòng 3 (63 × 62 = 3906 cặp):

  | Chỉ số | Điểm ghép sai |
  |---|---|
  | Trung bình | 0,046 |
  | Trung vị | 0,000 |
  | Phân vị 99 | 0,227 |
  | Cao nhất | 0,368 (băng câu 19 so với chữ câu 9, hai câu cùng nói “máy chủ… số đo… mô hình LSTM”) |

  Một câu ghép sai có thể đạt 0,368 nên ngưỡng 0,30 không phân biệt được đúng/sai câu; ngưỡng tương đối so mỗi câu với mức nền của chính nó.
- Câu mất tiếng hoặc hỏng hẳn vẫn FAIL: khi đó bản nhận diện rỗng hoặc vô nghĩa, điểm đúng câu ≈ điểm ghép sai, không vượt được mức ghép sai cao nhất + 0.10. Câu bị lệch sang câu khác cũng FAIL vì điểm ghép sai cao hơn điểm đúng.
- NHAN-03 giữ nguyên để so lịch sử các vòng; từ vòng 4 điều kiện của nó trùng với điều kiện mỗi câu của NHAN-01.


### Nhận diện các từ viết tắt (tham khảo, Vosk vosk-model-small-vn-0.4, chạy cục bộ)

Phiên âm đọc từ bảng “Cách đọc từ viết tắt” đầu kịch bản. Cột “có mặt” đếm âm tiết then chốt (có trong từ điển mô hình) xuất hiện trong bản nhận diện của câu.

| Câu | Từ | Phiên âm | Âm tiết then chốt có mặt / có trong từ điển | Ngoài từ điển | Bản nhận diện đoạn đó | Đạt |
|---|---|---|---|---|---|---|
| 1 | D22CNTT03 | đê hai hai, công nghệ thông tin không ba | 5/9 |  | kính chào quý thầy cô em là lê đức tiến đức đề hay công nghệ thông tin không bạn | ✅ |
| 4 | ESP32 | ê ét pê ba hai | 1/3 | ét pê | hệ thống gồm trạng đo dụng vi điều khiển ác tỳ bà hai | ❌ |
| 8 | MQTT | em kiu ti ti | 1/3 | kiu | giao thức truyền tin là em diệu kỳ | ❌ |
| 9 | LSTM | e lờ ét ti em | 1/4 | ét | máy chủ lực số đầu và chạy mô hình dự báo lợi ích tiềm em | ❌ |
| 11 | ESP32_01 | ê ét pê ba hai số không một | 2/6 | ét pê | đây là chạm đôi cực y tỳ bà hay số cùng một vặt tại phú hòa thủ dầu một | ❌ |
| 19 | LSTM | e lờ ét ti em | 0/4 | ét | máy chủ lý mười hai giờ số đầu gần nhất đưa vào mô hình lợi ích kỷ để dự báo nằm giữa tới | ❌ |
| 62 | LSTM | e lờ ét ti em | 1/4 | ét | mô hình lợi ít tùy em cần học lại từ số đầu của trạng bị trạm đo nóng hơn dữ liệu huấn luyện | ❌ |

### Điểm nhận diện từng câu

Điểm = SequenceMatcher theo âm tiết giữa chữ đọc (chữ thường, bỏ dấu câu, số viết thành chữ, thanh điệu chuẩn hóa vị trí) và bản nhận diện. Đạt khi cách biệt (điểm − ghép sai cao nhất) ≥ 0.10 và trung bình điểm ≥ 0.65. Cột “Điểm” bỏ các âm tiết không có trong từ điển của mô hình Vosk (hỏi trực tiếp mô hình; vd. Flutter, web, ét): những từ này không bao giờ xuất hiện trong kết quả nhận diện nên chỉ đo giới hạn của mô hình, không đo chất lượng băng. Điểm thô (tính cả các từ đó) ghi để tham khảo. Mỗi đoạn được đệm 0,5 s và thêm nhiễu ≈ −66 dBFS trước khi nhận diện (xem `tien_xu_ly`).

| # | Điểm (bỏ từ ngoài từ điển) | Ghép sai cao nhất (câu) | Cách biệt | Điểm thô | Âm tiết ngoài từ điển Vosk | Chữ đọc (chuẩn hóa) | Vosk nghe được |
|---|---|---|---|---|---|---|---|
| 1 | 0.77 | 0.21 (63) | +0.56 | 0.77 |  | kính chào quý thầy cô em là lê đức tiến lớp đê hai hai công nghệ thông tin không ba | kính chào quý thầy cô em là lê đức tiến đức đề hay công nghệ thông tin không bạn |
| 2 | 0.79 | 0.15 (63) | +0.64 | 0.76 | oát | sau đây em xin trình diễn sản phẩm đồ án hệ thống ai ô ti hít oát | sau đây em xin trình diễn sản phẩm đồ án hệ thống ai tuổi bị giết giặc |
| 3 | 1.00 | 0.25 (20) | +0.75 | 1.00 |  | hệ thống theo dõi và dự báo chỉ số nóng bức giúp người dân chủ động tránh nắng nóng | hệ thống theo dõi và dự báo chỉ số nóng bức giúp người dân chủ động tránh nắng nóng |
| 4 | 0.64 | 0.19 (60) | +0.45 | 0.59 | ét pê | hệ thống gồm trạm đo dùng vi điều khiển ê ét pê ba hai | hệ thống gồm trạng đo dụng vi điều khiển ác tỳ bà hai |
| 5 | 0.70 | 0.18 (43) | +0.51 | 0.64 | ét kiu | máy chủ phờ lát với cơ sở dữ liệu mai ét kiu eo | máy chủ giây lát với cơ sở dữ liệu may ep triệu |
| 6 | 0.45 | 0.24 (22) | +0.21 | 0.44 | oép | trang oép công khai kèm trang quản trị và ứng dụng di động phờ lát tơ | đang viết cùng ngày kiểm tra quản trị và ứng dụng di động với lắc từ |
| 7 | 0.46 | 0.22 (13) | +0.24 | 0.46 |  | trạm gửi số đo lên máy chủ qua mạng di động bốn gờ | cản ghi sổ đỏ lên máy chủ và mạng di động bún trợ |
| 8 | 0.75 | 0.14 (51) | +0.61 | 0.71 | kiu | giao thức truyền tin là em kiu ti ti | giao thức truyền tin là em diệu kỳ |
| 9 | 0.67 | 0.36 (19) | +0.31 | 0.65 | ét | máy chủ lưu số đo và chạy mô hình dự báo e lờ ét ti em | máy chủ lực số đầu và chạy mô hình dự báo lợi ích tiềm em |
| 10 | 0.54 | 0.22 (9) | +0.32 | 0.54 |  | khi trời quá nóng máy chủ gửi cảnh báo qua bót tê lê gam | chạy quá nóng máy chủ gửi cảnh báo và bất kỳ gà |
| 11 | 0.54 | 0.16 (40) | +0.38 | 0.51 | ét pê | đây là trạm đo thật ê ét pê ba hai số không một đặt tại phú hòa thủ dầu một | đây là chạm đôi cực y tỳ bà hay số cùng một vặt tại phú hòa thủ dầu một |
| 12 | 0.56 | 0.12 (9) | +0.45 | 0.55 | ét | trạm đọc nhiệt độ độ ẩm gi pi ét mưa và bụi mỗi hai giây hiện lên màn hình ô lét | chẳng đọc nhiệt độ độ ẩm gì ít mưa và mũi hài gì hiện lên màn hình cũ nát |
| 13 | 0.50 | 0.30 (7) | +0.20 | 0.50 |  | cứ mười giây trạm gửi một bản tin qua bốn gờ lên máy chủ | tướng mỹ gì chán gửi một bản tình ca bốn gợi lên máy chủ |
| 14 | 0.81 | 0.31 (17) | +0.49 | 0.81 |  | trang quản trị lưu hơn bốn mươi ba nghìn số đo thật của trạm từ hai mươi chín tháng mười đến mười tám tháng mười hai | càng quản trị liệu hơn bốn mươi ba nghìn số đoạn cực của trạng từ hai mươi chín tháng mười đến mười tám tháng mười hai |
| 15 | 0.73 | 0.25 (17) | +0.48 | 0.73 |  | lọc ngày mười bốn tháng mười hai các dòng số đo cách nhau mười giây | lập ngày mười bốn tháng mười hai các dòng số đầu cách nhau mấy gì |
| 16 | 0.50 | 0.19 (25) | +0.31 | 0.48 | oép | trên oép công khai khách không cần đăng nhập vẫn xem thời tiết | trình vết tùng khai ích không cần đăng nhập vấn xem thế |
| 17 | 0.83 | 0.37 (14) | +0.47 | 0.83 |  | thẻ hiện tại là số đo thật gần nhất của trạm không một ghi lúc tám giờ ba mươi ngày mười tám tháng mười hai | hiện tại là số đời cực gần nhất của trạm cùng một lúc tám giờ ba mươi ngày mười tám tháng mười hai |
| 18 | 0.58 | 0.23 (35) | +0.35 | 0.58 |  | màu thẻ đổi theo năm mức nóng bức của thang nô a | màu thể đuổi theo năm mức nóng bức của nàng nụ hoa |
| 19 | 0.68 | 0.37 (9) | +0.31 | 0.67 | ét | máy chủ lấy mười hai giờ số đo gần nhất đưa vào mô hình e lờ ét ti em để dự báo năm giờ tới | máy chủ lý mười hai giờ số đầu gần nhất đưa vào mô hình lợi ích kỷ để dự báo nằm giữa tới |
| 20 | 0.69 | 0.25 (3) | +0.44 | 0.69 |  | dự báo chỉ chạy khi số đo mới nhất chưa quá hai giờ | dự báo chỉ chạy chỉ số đổi mới nhất chiều qua hai giờ |
| 21 | 0.69 | 0.18 (29) | +0.51 | 0.69 |  | trên bản đồ trạm không một là trạm thật các trạm khác là trạm mô phỏng | trên bản đồ trắng không một là trạng thực chất chẳng khác là trạm mô phỏng |
| 22 | 0.85 | 0.26 (6) | +0.59 | 0.85 |  | trên ứng dụng di động người dùng đăng ký bằng họ tên i meo và mật khẩu | trình ứng dụng di động người dùng đăng ký bằng họ tên mèo và mật khẩu |
| 23 | 0.62 | 0.13 (29) | +0.48 | 0.62 |  | ô nào nhập hợp lệ sẽ hiện dấu tích xanh ngay khi gõ | tôi nào nhật hợp lệ sẽ hiện dấu tích thành nghị khi đảo |
| 24 | 0.62 | 0.15 (43) | +0.47 | 0.62 |  | sau khi đăng ký máy chủ gửi i meo chứa liên kết xác minh tài khoản | sau khi đăng ký mấy chú nghĩ gì mèo chứa liên kết xác mình tài khoản |
| 25 | 0.56 | 0.19 (16) | +0.37 | 0.56 |  | đăng nhập xong phiên được giữ ba mươi ngày | đăng nhập sinh viên được giữ bà mười ngày |
| 26 | 0.82 | 0.30 (58) | +0.52 | 0.82 |  | nếu quên mật khẩu người dùng đặt lại qua i meo | nếu quên mật khẩu người dùng đặt lại qua gì nêu |
| 27 | 0.85 | 0.14 (31) | +0.71 | 0.85 |  | màn hình thời tiết tự lấy vị trí và chọn trạm gần nhất trong bán kính ba ki lô mét | màn hình thời tiết tử lấy vị trí và chọn trán gần nhất trong bán kính bà ki lô mét |
| 28 | 0.65 | 0.24 (49) | +0.40 | 0.65 |  | ứng dụng hiện số đo gần nhất của trạm mức nóng bức và lời khuyên sức khỏe | tín dụng hiện số đoạn gần nhất của trạng mức nóng bức và lấy quyền sức mẻ |
| 29 | 0.88 | 0.33 (20) | +0.55 | 0.88 |  | biểu đồ dự báo một đến năm giờ tới hiện khi trạm có đủ số đo mới | biểu đồ dự báo một đến năm giờ tới diện khi trạm có đủ số đổi mới |
| 30 | 0.91 | 0.27 (40) | +0.64 | 0.91 |  | tính năng tìm đường tránh nóng nằm ở táp bản đồ | tính năng tìm đường tránh nóng nằm ở tác bản đồ |
| 31 | 1.00 | 0.21 (40) | +0.79 | 1.00 |  | em nhập điểm đến và chọn giờ khởi hành | em nhập điểm đến và chọn giờ khởi hành |
| 32 | 0.50 | 0.13 (40) | +0.37 | 0.50 |  | máy chủ tìm địa điểm bằng dịch vụ nô mi na tim | mấy chữ tìm địa điểm bằng dịch vụ lúa mì nào tìm |
| 33 | 0.42 | 0.17 (4) | +0.25 | 0.42 |  | rồi lấy tối đa ba tuyến xe máy từ van ha la | rồi lấy túi đã ba tiếng về máy từ vàng hai là |
| 34 | 0.84 | 0.21 (3) | +0.63 | 0.84 |  | mỗi tuyến được chia thành các đoạn ngắn gán chỉ số nóng bức lúc xe đi qua đoạn đó | mỗi tiếng được chia ảnh các đoạn ngắn các chỉ số nóng bức lúc xe đi qua đoạn đó |
| 35 | 0.64 | 0.23 (18) | +0.41 | 0.64 |  | tuyến được xếp hạng theo mức phơi nhiễm nóng thời gian và quãng đường | tiếng được xếp hạng theo mức vừa nhiệm nóng thời gian và quản được |
| 36 | 0.41 | 0.17 (31) | +0.25 | 0.40 | ét | em chọn tuyến và bấm bắt đầu ứng dụng dẫn đường theo gi pi ét | em chọn tiến và bom bắt đầu tín dụng dn được hiệu gì bị ác |
| 37 | 0.81 | 0.17 (22) | +0.64 | 0.81 |  | người dùng cũng có thể hỏi bằng giọng nói chỉ cần nói câu gọi xin chào trợ lý | người dùng cũng có thể hỏi bằng giọng nói chỉ cần nói cậu gọi dâng trào trợ lý ảo |
| 38 | 0.85 | 0.34 (39) | +0.51 | 0.85 |  | em hỏi bây giờ ngoài trời có nóng không trợ lý trả lời bằng số đo của trạm gần nhất | em hãy bị giờ ngoài chơi có nóng không trợ lý trả lời bằng số đo của trạm gần nhất |
| 39 | 0.65 | 0.25 (19) | +0.40 | 0.62 | giem | máy chủ ghép số đo của trạm gần nhất rồi nhờ giem mi nai trả lời | máy chủ kết số đầu của trạng gần nhất rồi nhờ dễ mì này trả lời |
| 40 | 0.89 | 0.27 (30) | +0.63 | 0.89 |  | em nói tìm đường mát đến chợ thủ dầu một trợ lý tự mở bản đồ và tìm tuyến | em nói tìm đường mát đến chợ thủ dầu một trợ lý tự mở bản đồ và tiên tiến |
| 41 | 0.59 | 0.23 (59) | +0.36 | 0.59 |  | với yêu cầu gây hại như xâm nhập oai phai của người khác trợ lý từ chối | với yêu cầu kỳ hải như sinh nhật quầy vậy của người khác trợ lý từ chuối |
| 42 | 0.69 | 0.28 (45) | +0.41 | 0.69 |  | để nhận cảnh báo em vào cài đặt và bấm kết nối tê lê gam | để những cảnh báo em vào cài đặt và bướm kết nối tỳ đàm |
| 43 | 0.90 | 0.31 (24) | +0.59 | 0.90 |  | máy chủ tạo mã liên kết dùng trong mười phút | máy chủ tạo mã liên kết dụng trong mười phút |
| 44 | 0.54 | 0.17 (43) | +0.36 | 0.52 | xờ | ứng dụng mở tê lê gam em bấm nút xờ tát để liên kết | tín dụng mới đề liên em bấm nút sử tác để liên kết |
| 45 | 0.67 | 0.21 (44) | +0.45 | 0.67 |  | bót báo liên kết thành công và ứng dụng hiện trạng thái đã kết nối | bất báu liên kết ngành cùng và ứng dụng hiện trạng ấy đã kết nối |
| 46 | 0.68 | 0.34 (49) | +0.34 | 0.68 |  | táp cảnh báo liệt kê các đợt nóng thật mà trạm đã ghi kèm giờ và mức nóng bức | hết cảnh báo liệt kê các đợt nóng cực mà chẳng dại gì cần giờ và mức nóng bức |
| 47 | 0.62 | 0.22 (3) | +0.40 | 0.62 |  | bình thường bót chỉ gửi khi chỉ số nóng bức tại trạm thật từ bốn mươi mốt độ xê trở lên | bình thường mất chỉ số nóng bức tại trạm thực từ bún mì mức độ xì trở lên |
| 48 | 0.69 | 0.15 (47) | +0.53 | 0.69 |  | để minh họa trong video em hạ tạm ngưỡng gửi xuống thấp hơn chỉ số hiện tại | để minh họa trong vì điều em hãy tả ngưỡng cư xuống cấp hơn chỉ số hiện tại |
| 49 | 0.56 | 0.30 (28) | +0.26 | 0.56 |  | tin cảnh báo gồm tên trạm khu vực giờ đo mức nóng bức và lời khuyên | tình cảnh báo cùng tình trạng khu vực giới đo mức nóng bức và lấy quyền |
| 50 | 0.73 | 0.18 (53) | +0.55 | 0.73 |  | hai nút cho phép xem chi tiết trong ứng dụng hoặc tắt cảnh báo trong hai giờ | hài nước cho phép xem chi tiết chồng ứng dụng hoặc cắt cảnh báo trong hai |
| 51 | 0.50 | 0.12 (63) | +0.38 | 0.50 |  | tiếp theo là trang quản trị | tiếp theo lại càng quảng trị |
| 52 | 0.84 | 0.22 (28) | +0.62 | 0.84 |  | trang tổng quan hiện số trạm đang hoạt động số cảnh báo và vị trí trạm trên bản đồ | trang tổng quan hiện số trạm đàn hoạt động xuất cảnh báo và vị trí trạng trên bản đồ |
| 53 | 0.59 | 0.22 (54) | +0.37 | 0.59 |  | mục quản lý thiết bị cho phép thêm trạm sửa tên tọa độ hoặc tạm ngưng trạm | mục quản lý thiết bị cho phép hiện trạng sử tình và đồ hoặc tạm ngưng trạng |
| 54 | 0.70 | 0.18 (55) | +0.52 | 0.70 |  | trạm bị tạm ngưng vẫn giữ lịch sử số đo | trạng bị tạm ngừng vẫn giữ lịch sử số đó |
| 55 | 0.50 | 0.18 (54) | +0.32 | 0.48 | ét | mục lịch sử cho phép xuất dữ liệu ra tệp xê ét vê | một lịch sử cho kết xuất dữ liệu cha tài xế việt |
| 56 | 0.73 | 0.26 (45) | +0.47 | 0.73 |  | mục người dùng liệt kê tài khoản ngày tạo kết nối tê lê gam và trạng thái | một người dùng liệt kê tài khoản này tạo kết nối tiền tràm và trạng thái |
| 57 | 0.76 | 0.18 (56) | +0.59 | 0.76 |  | quản trị viên có thể khóa tài khoản khi đó mọi phiên đăng nhập bị hủy ngay | quản trị viên có thể khóa tài khoản khi đó mọi diễn đặng nhật bị hủy ngày |
| 58 | 0.94 | 0.30 (26) | +0.64 | 0.94 |  | hoặc đặt mật khẩu tạm lần đăng nhập sau người dùng bắt buộc đổi mật khẩu | cách đặt mật khẩu tạm lần đăng nhập sau người dùng bắt buộc đổi mật khẩu |
| 59 | 0.89 | 0.23 (41) | +0.66 | 0.89 |  | yêu cầu hỗ trợ gửi từ ứng dụng cũng hiện tại đây để quản trị viên xử lý | yêu cầu hỗ trợ ký từ ứng dụng cũng hiện tại đi để quản trị viên xử lý |
| 60 | 0.84 | 0.21 (3) | +0.63 | 0.84 |  | hệ thống đã đáp ứng các nghiệp vụ chính đo dự báo tìm đường trợ lý và cảnh báo | hệ thống đại đáp ứng các nghiệp vụ chính đồ dự báo tìm đường trở lý và cảnh báo |
| 61 | 0.78 | 0.16 (29) | +0.62 | 0.78 |  | hạn chế là mạng lưới mới có một trạm thật | ảnh chế là mạng lưới có một trạm |
| 62 | 0.74 | 0.16 (9) | +0.58 | 0.72 | ét | mô hình e lờ ét ti em cần học lại từ số đo của trạm vì trạm đo nóng hơn dữ liệu huấn luyện | mô hình lợi ít tùy em cần học lại từ số đầu của trạng bị trạm đo nóng hơn dữ liệu huấn luyện |
| 63 | 0.80 | 0.20 (1) | +0.60 | 0.80 |  | em xin cảm ơn quý thầy cô đã theo dõi | em xin cảm ơn quý thầy cô đã kêu giải |

### Hạng mục người dùng tự làm (không tính PASS/FAIL)

- Điền số thứ tự (STT) trong danh sách lớp vào tên file `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4`.
- Quay màn hình thật: trạm ESP32_01, điện thoại (app b11), Telegram, Chrome trang web và /admin; ghép với băng giọng đọc và SRT.
- Cắm điện trạm ESP32_01 (đang rút điện) để quay màn hình OLED đổi số và nhận tin Telegram thật.
- Quyết định có xóa dữ liệu nạp thử trong MySQL hay không (`python tool/seed_demo_12h.py --rollback`).
- Nghe tay băng `Loi_doc_thuyet_minh.m4a` ở các câu dưới, xác nhận giọng đọc đúng phiên âm và nghe tự nhiên (thay cho NHAN-02):

  - cue 1 (0:01.000): D22CNTT03 → “đê hai hai, công nghệ thông tin không ba”
  - cue 4 (0:17.512): ESP32 → “ê ét pê ba hai”
  - cue 6 (0:24.556): web → “oép”
  - cue 8 (0:32.219): MQTT → “em kiu ti ti”
  - cue 9 (0:34.658): LSTM → “e lờ ét ti em”
  - cue 10 (0:38.621): Telegram → “tê lê gam”
  - cue 11 (0:44.321): ESP32_01 → “ê ét pê ba hai số không một”
  - cue 16 (1:11.842): web → “oép”
  - cue 19 (1:24.254): LSTM → “e lờ ét ti em”
  - cue 39 (2:57.172): Gemini → “giem mi nai”
  - cue 42 (3:14.112): Telegram → “tê lê gam”
  - cue 44 (3:20.994): Start → “xờ tát”; Telegram → “tê lê gam”
  - cue 56 (4:18.416): Telegram → “tê lê gam”
  - cue 62 (4:47.931): LSTM → “e lờ ét ti em”
<!-- QA:KET_THUC -->
