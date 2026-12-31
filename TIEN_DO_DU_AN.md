# Tiến độ dự án HeatWatch

Cập nhật: 01/01/2027. Bảng tổng hợp tích xanh/đỏ: [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) (báo cáo cũ 05/12 đã lưu trữ ở [docs_archive/BAO_CAO_TINH_TRANG.md](docs_archive/BAO_CAO_TINH_TRANG.md)). Dựa trên mã nguồn hiện tại và cấu hình `backend/.env` trên máy phát triển.

## ✅ Đã làm được

### Đưa toàn bộ lên GitHub, khóa riêng database (31/12/2026)
- [x] Kiểm tra trước khi đẩy: backend 460/460, Flutter 324 đạt (2 bỏ qua), `flutter analyze` sạch; không thấy mật khẩu Gmail, token Telegram, khóa Gemini trong mã nguồn hay lịch sử git.
- [x] `tool/sao_luu_mat.ps1`: gom MySQL `iot_db`, `backend/.env`, `backend/instance` (trừ APK) và CSV huấn luyện thành một file 7z mã hóa AES-256 `sao_luu/heatwatch_du_lieu_mat.7z`; mật khẩu tự gõ, không lưu ở đâu. Đã thử bằng mật khẩu tạm.
- [x] Repo GitHub để **công khai** theo ý người dùng (31/12): ai cũng tải code được, chỉ database khóa bằng mật khẩu.
- [x] Đã tạo `sao_luu/heatwatch_du_lieu_mat.7z` (31/12, người dùng tự đặt mật khẩu) và đẩy lên nhánh `tro-ly-giong-noi`.
- [x] Collaborators trên GitHub: 0 người, chỉ chủ repo sửa được.
- [x] Gộp vào `main`; bỏ phiếu BM05 khỏi lịch sử hai nhánh; đã gửi phiếu nhờ GitHub Support xóa bản lưu ở commit cũ.
- [ ] Chờ GitHub Support trả lời qua email, rồi kiểm tra đường dẫn commit cũ đã báo 404.
- [x] (01/01/2027) File khóa đầu tiên không mở được: Terminal UTF-8 làm PowerShell chèn BOM ẩn vào mật khẩu. Đã sửa `tool/sao_luu_mat.ps1` (thêm bước gõ tay mở thử) và tạo lại file, người dùng đã mở thử đạt.
- [x] Trước khi cài lại Win: chép khóa ký app, BM05, APK b16, tài liệu ngoài repo ra USB `HeatWatch_SAO_LUU_2026-12-31` (cách khôi phục trong `DOC_TRUOC.txt`).

### Video demo nộp trường (kiểm tra 19–20/12/2026)
Yêu cầu: tên `STT_Họ Và Tên_Lớp_Video Demo.mp4`, khoảng 5 phút trình diễn sản phẩm. Bản hiện có `bao_ve_do_an/HeatWatch_Demo_Bao_Ve.mp4` (dựng bằng `tool/make_demo_video.py`) **chưa đạt**; chi tiết trong [bao_ve_do_an/video_demo/KET_QUA_KIEM_TRA_VIDEO.md](bao_ve_do_an/video_demo/KET_QUA_KIEM_TRA_VIDEO.md):
- [x] Kiểm tra theo 11 use case, phụ đề và giọng đọc (20/12). Video thật dài 1:50 (đầu file ghi sai nên có công cụ đọc ra 1:27); mới có rõ UC-04 trên web và một phần UC-10; SRT thiếu 2 cảnh admin, lệch tới khoảng 23 giây; phụ đề không trùng lời đọc.
- [x] Bộ kịch bản mới khoảng 5 phút, đủ 11 use case: `bao_ve_do_an/video_demo/` (kịch bản, SRT, lời đọc, băng giọng đọc), tạo bằng `bao_ve_do_an/cong_cu/tao_kich_ban_video_demo.py` (phụ đề = lời đọc, mốc giờ đo từ giọng đọc thật).
- [x] Hoàn thiện bộ kịch bản (20/12): 13 cảnh, 63 câu phụ đề, tổng 4:58; phụ đề tối đa 2 dòng × 45 ký tự; tách chữ hiển thị và chữ đọc, phiên âm từ viết tắt (D22CNTT03, ESP32_01, LSTM, MQTT, GPS, CSV…; bảng ở đầu `KICH_BAN_VIDEO_DEMO.md`); lời đọc chỉ dùng số đo thật đã lưu của ESP32_01 (43.450 số đo, 29/10–18/12/2026), không nói số đo trực tiếp, không khẳng định dự báo LSTM đúng trên trạm thật; ghi chú quay: tắt loa ở cảnh trợ lý, đặt lại `ALERT_HEAT_INDEX=41` sau cảnh cảnh báo; tên file nộp `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4` (SRT cùng tên gốc). Tham khảo hạn chế: `video_demo/du_bao_tram_that.png`/`.json`.
- [x] Kiểm thử tự động bằng `bao_ve_do_an/cong_cu/kiem_tra_video_demo.py` (SRT, khớp phụ đề–lời đọc–kịch bản, thời lượng, 13 cảnh × 11 UC, âm thanh, nhận diện giọng Vosk, đồng bộ tài liệu): 34/34 PASS sau 5 vòng (20/12). Tiêu chí nhận diện đã đổi 2 lần vì Vosk bản nhỏ nghe sai cả tiếng Việt thường; lý do ghi trong KET_QUA mục 4.
- [ ] Nghe tay 14 câu có phiên âm từ viết tắt (cue 1, 4, 6, 8, 9, 10, 11, 16, 19, 39, 42, 44, 56, 62): Vosk không kiểm được phát âm chữ cái tiếng Anh.
- [ ] Quay lại theo kịch bản mới (trạm thật, điện thoại, Telegram, /admin) rồi ghép với băng giọng đọc và SRT.
- [ ] Màn hình app trong video cũ (1:10–1:38) chỉ có màn trắng/vòng xoay đang tải.
- [ ] Số liệu trong video là thời tiết Open-Meteo do `tool/seed_demo_12h.py` nạp vào MySQL dưới tên ESP32_01 và 8 trạm phụ (ghi cứng `gps_valid=1`, 14 vệ tinh), nhưng lời đọc nói "số đo trực tiếp từ trạm ESP32_01", "9/9 trạm đang kết nối", "GPS 14 vệ tinh". Trạm thật ngừng gửi từ 17/12. Cần quay lại với trạm thật, hoặc ghi rõ trong video là dữ liệu Open-Meteo nạp để minh họa.
- [ ] Dữ liệu nạp vẫn còn trong MySQL (`tool/.demo_seed_marker.json`, id > 209279): người dùng quyết định chạy `python tool/seed_demo_12h.py --rollback`. Lưu ý script đã xóa số đo cũ của 9 trạm trong 12 giờ đó trước khi nạp; rollback không khôi phục được phần này.
- [ ] Đổi tên file theo mẫu, ví dụ `<STT>_Lê Đức Tiến_D22CNTT03_Video Demo.mp4`: cần số thứ tự (STT) trong danh sách lớp.

### Định vị chính xác, bắt buộc cập nhật, ảnh đại diện, mã xác minh email (25/12/2026, chưa commit)
- [x] Vị trí điện thoại bị lệch: app và web lấy tọa độ đầu tiên (Wi-Fi/trạm sóng) rồi dừng. Nay nghe thêm tối đa 12–15 giây, lấy tọa độ sai số nhỏ nhất (≤ 15 m thì trả ngay); Android xin đổi quyền "gần đúng" sang "chính xác"; vị trí quá 1 phút thì định vị lại khi tìm đường/xem thời tiết; báo rõ khi GPS yếu.
- [x] Bỏ nút "Kiểm tra cập nhật online". Mở app có bản mới thì chỉ hiện màn hình cập nhật, không bỏ qua được (`UpdateGate` trong `lib/widgets/update_dialog.dart`); mất mạng thì vẫn vào app; đang dẫn đường thì chưa chặn.
- [x] Ảnh đại diện: chọn trong máy, chụp hoặc xóa ở thẻ Tài khoản (`/api/account/avatar`, bảng `user_avatars` tự tạo khi khởi động Flask; ảnh chỉ trả cho chính chủ).
- [x] Xác minh email bằng mã 6 số (`/api/account/email-code`, `/api/account/verify-email-code`): hiệu lực 10 phút, sai 5 lần thì hủy, gửi lại sau 30 giây, tối đa 10 mã/giờ. Đăng nhập Gmail gửi thư đã thử đạt.
- [x] Telegram đã liên kết có dấu tích xanh như email.
- [x] Khởi động lại Flask (25/12 23:49, bằng `CHAY_SERVER.bat`, tự bật MySQL đạt): API ảnh đại diện và mã xác minh đã có.
- [x] **Build APK b12** (26/12): `build/app/outputs/flutter-apk/app-release.apk`, 122 MB, `1.0.6+12`. Đã khôi phục Android SDK từ Thùng rác; mở thử trên Android 16 giả lập: vào màn đăng nhập, gọi được máy chủ qua ngrok, không văng.
- [ ] **b12 ký bằng khóa mới** (`~/.android/debug.keystore` tạo 25/12; không tìm thấy khóa cũ của b11): điện thoại đang có b11 phải gỡ app cũ rồi cài b12, không cập nhật đè được. Sao lưu tệp khóa này ra nơi khác, mất nữa thì lại phải gỡ cài lại.
- [ ] `BUILD_APK.bat` lỗi "parent is null" (dự án nằm ngay gốc ổ ảo). Cách build được: `subst X:` vào thư mục cha, vào `X:\he_thong_nong_buc\android`, chạy `.\gradlew.bat assembleRelease -Pdart-defines=<base64 của API_BASE_URL=...>`; số bản lấy từ `android/local.properties`.
- [ ] Test Flutter trên Chrome (`test/location_web.dart`) chưa chạy được: test rỗng cũng báo "Connection closed before test suite loaded", lỗi ở bộ công cụ Flutter với Chrome 160, không phải ở code định vị.
- [x] Phát hành b12 lên máy chủ (26/12), không bật cờ bắt buộc vì b11 không cài đè được; ghi chú cập nhật đã hướng dẫn gỡ app cũ. Từ b12 trở đi mới bắt buộc cập nhật.
- [x] **Thử b12 trong app thật trên Android 16 giả lập** (26/12, máy chủ và MySQL tạm): định vị (quyền gần đúng → chính xác, GPS lệch 80 m → 6 m), ảnh đại diện (chọn, còn sau khi mở lại, xóa), mã email (sai, mã cũ, gửi lại sau 30 giây, đúng), tích Telegram, màn bắt buộc cập nhật và cài đè đều đạt.
- [x] Sửa 2 lỗi thấy khi thử, có test: từ chối micro làm app lặp xin quyền và tải lại dữ liệu mỗi 2 giây (`live_mic_native.dart`, `wake_word_service.dart`); tải bản cập nhật bị ngắt thì hỏng, nay tự nối lại phần còn thiếu (`app_updater_io.dart`).
- [x] Phát hành **b13** (26/12), cài đè được b12. Test: app 303, máy chủ đạt hết.
- [x] Nút **Đăng ký bằng Google** ở trang đăng ký, câu báo lỗi Google dễ hiểu (26/12); test app 307 đạt.
- [x] Phát hành **b14** (26/12): cài đè được b13 trên Android giả lập, có nút Đăng ký bằng Google. Chưa thử đăng nhập Google trên điện thoại thật.
- [x] (26/12) Sửa lỗi app không vào được máy chủ: ngrok miễn phí hết băng thông tháng (ERR_NGROK_725). Chuyển link công khai sang **Tailscale Funnel** (gói miễn phí) `https://heatwatch.tail74c864.ts.net`; đổi trong app, web tĩnh, các tệp .bat; app bỏ link ngrok đã lưu; phát hành **b15**. Thử qua lối công khai: web, admin, API, trợ lý, WebSocket giọng nói, tải APK; cài đè b14 trên Android giả lập và gọi được máy chủ. Test: 309 app, 460 backend.
- [x] (26/12) **b16: hai đường vào máy chủ** (`lib/services/server_routes.dart`): Tailscale chính, ngrok dự phòng; đường đang dùng bị đứt, treo hoặc bị ngrok chặn thì app tự chuyển, 5 phút thử về đường chính một lần. Yêu cầu gửi dữ liệu (đăng ký, gửi mã) không tự gửi lại khi chưa chắc máy chủ đã nhận. 323 test app đạt; đã ngắt từng đường trên Android giả lập (hai đường giả qua `ROUTE_MAIN`/`ROUTE_BACKUP`). Ngrok thật đang khóa (ERR_NGROK_725) nên chưa thử chuyển sang ngrok thật.
- [ ] Khởi động lại Flask để máy chủ trả link tải APK qua Tailscale cho máy còn vào qua ngrok (`download_url` trong `backend/app_updates.py`).
- [x] Thử app bản web trên Chrome (26/12, máy chủ thử): đăng nhập, xác minh email, Thời tiết, Bản đồ, Cảnh báo, Cài đặt, trợ lý gõ chữ đều chạy. Sửa: bản web không build được do gói Vosk (`tool/va_vosk_web.ps1`), số phiên bản web sai, công tắc câu gọi hiện "tắt" lúc chờ GPS. Test app 308 đạt.
- [x] **Bản web không cần đăng nhập** (26/12, người dùng quyết định): mở là vào thẳng, không tự hỏi Telegram, ẩn nút Google (thư viện web không trả `idToken`). Đăng nhập email trong Cài đặt chỉ để nhận Telegram. App Android vẫn phải đăng nhập.
- [ ] `test/location_web.dart` chưa chạy được trên Chrome 160 (công cụ Flutter báo "Connection closed before test suite loaded").
- [ ] Thử trên điện thoại thật: định vị ngoài trời, chụp ảnh, nhận thư mã qua Gmail thật.

### Điện thoại ở xa không vào được máy chủ (17/12/2026)
- [x] Nguyên nhân: APK b7 chỉ có địa chỉ Wi-Fi nhà `192.168.1.24`, không có link ngrok dự phòng; Cài đặt không có nút đổi máy chủ (`onOpenServerSettings` truyền vào nhưng không dùng).
- [x] Cài đặt › Hệ thống & Phiên bản có dòng **Kết nối máy chủ** (hiện địa chỉ đang dùng, bấm để đổi); có test.
- [x] Bỏ lại dòng Kết nối máy chủ theo ý người dùng (app luôn dùng ngrok); phát hành b10.
- [x] Bản phát hành (b9) luôn vào máy chủ qua link ngrok, không thử Wi-Fi nhà; địa chỉ cũ đã lưu mà không vào được thì bỏ qua; thông báo nền cũng bỏ địa chỉ mạng nhà. `BUILD_APK.bat` chỉ dùng link ngrok.
- [x] Tải số liệu lỗi giữa chừng thì app tự dò lại máy chủ.
- [x] Flask tự bật ngrok chạy ngầm khi khởi động (`backend/ngrok_tunnel.py`, tắt bằng `NGROK_AUTOSTART=0`); `CHAY_SERVER.bat` không mở cửa sổ ngrok riêng nữa.
- [x] (26/12) Cài b16 lên điện thoại: người dùng xác nhận đã vào được máy chủ từ xa. Máy khác còn b12–b14 tải tay ở https://heatwatch.tail74c864.ts.net/api/app/download (b11 trở xuống phải gỡ trước).
- [x] Trạm ESP32_01 từng ngừng gửi số liệu từ 07:04 ngày 17/12; 25/12 lúc 22:13 đã thấy trực tuyến và gửi số đo lại (GPS chưa bắt được vệ tinh).
- [x] (25/12) Bật máy chủ cho điện thoại ở xa: Flask + ngrok + MySQL Laragon 3307; web và trang đăng nhập `/admin` mở được qua link ngrok. `CHAY_SERVER.bat` nay tự bật MySQL Laragon (cổng 3307) nếu chưa chạy, chờ sẵn sàng rồi mới bật Flask; không bật được thì báo lỗi và dừng.
- [x] Flask và ngrok tắt lúc 21:52 ngày 17/12 (điện thoại rơi về bộ luật): đã bật lại bằng tiến trình độc lập.
- [x] Trợ lý: "Alo", "Ê trợ lý", "Bạn có đó không?" là lời gọi, không còn hỏi "tìm đường đến Alo"; chuyện phiếm ("Bạn ăn cơm chưa?") bộ luật có câu đáp sẵn khi Gemini lỗi mạng, gọi Gemini thử lại một lần khi mạng chập chờn. Có test, câu mẫu, ghi trong NGHIEP_VU_TRO_LY.md.

### Trợ lý trả lời câu đời thường, chỉ từ chối câu gây hại (17/12/2026)
- [x] Nguyên nhân bot chặn cứng: `backend/voice_assistant.py` có danh sách `_OFF_TOPIC` (kiến thức chung, kể chuyện, nấu ăn…) chặn câu **trước khi gọi Gemini** (`_interpret`, chỗ gọi `_off_topic`); lời dặn `SYSTEM_PROMPT` bảo Gemini từ chối mọi câu ngoài thời tiết; câu mẫu `assistant_examples.py` dạy câu "nằm ngoài phạm vi"/"Mình chưa hiểu câu này, mình chỉ giúp về thời tiết…"; bộ luật đoán nhầm câu hỏi là tên nơi ("virus cúm lây thế nào") nên hỏi lại mà không gửi Gemini; Gemini báo 503 (quá tải) là dùng bộ luật ngay.
- [x] Sửa: chỉ chặn trước nhóm gây hại (`_harmful`: hack, lừa đảo, vượt bảo mật, vũ khí, chất cấm; tự hại thì động viên, khuyên gọi 115; câu hỏi phòng tránh không bị chặn); lời dặn 3 mức + ý định (get_weather, find_cool_route, get_current_location, open_alerts, casual_chat, unsafe_request) + chính sách an toàn; câu mẫu hội thoại mới (đói, đi chơi, kể chuyện vui, nóng mệt, hack); câu dạng câu hỏi luôn tới Gemini; Gemini 500/503 thì gửi lại một lần; bộ luật dự phòng thêm câu đói/khát/mệt vì nóng/đồ uống giải nhiệt và nói "chưa trả lời được lúc này" thay vì từ chối; soát số đo bịa chỉ khi câu nói về thời tiết; sửa chữ "thối tiết" Gemini gõ nhầm.
- [x] Test: backend 450/450 (thêm `HeatWatchTestCases` cho TC-C01–05, TC-S01–05, TC-X01–04; `GeminiRetryTests`). Thử thật qua ngrok 23:31: 17/17 câu đúng (C và S do Gemini trả lời tự nhiên, X bị từ chối ngay ~0,2 giây). Đã khởi động lại Flask (tiến trình do Claude bật).
- [x] Phần trợ lý nằm trên máy chủ, không cần cài lại app.

### Câu gọi "Xin chào trợ lý" chỉ nhận lần đầu (17/12/2026)
- [x] Nguyên nhân: lượt nghe câu gọi trên Android gửi micro qua WebSocket tới máy chủ mà không có ping hay giới hạn giờ; mạng 4G đổi trạm làm kết nối chết không báo đóng → vòng nghe chờ mãi, `start()` thấy "đang chạy" nên không nghe lại. Thêm: hết phiên nghe bị tính là lỗi, chờ lâu dần tới 60 giây; app chỉ nhận câu bắt đầu đúng "xin chào trợ lý"; ở chỗ ồn máy chủ đợi tới 20 giây.
- [x] `lib/services/wake_word_service.dart`: bộ nghe dùng chung cho cả app, theo vòng đời app (ẩn thì dừng, mở lại thì nghe), hai chế độ chờ câu gọi / nghe lệnh, nghe lại sau 400 ms, bỏ câu gọi lặp trong 1,5 giây. Vòng nghe: ping WebSocket 5 giây, lượt treo quá 2 phút thì nghe lại, hết phiên dài không tính lỗi, nghỉ khi lỗi 2/5/10/15 giây.
- [x] Máy chủ (`backend/live_transcription.py`): nhận câu gọi ở giữa câu và "Chào trợ lý", viết lại thành "Xin chào trợ lý …"; ồn liên tục thì báo sau 2 giây. Đo qua ngrok: nhận ra câu gọi khoảng 0,9 giây sau khi nói xong.
- [x] Test: backend 441/441, Flutter 292 đạt (2 bỏ qua); phát hành b11.
- [ ] Thử thật trên điện thoại b11: gọi nhiều lần ở các tab, sau khi tắt trợ lý, sau khi khóa/mở màn hình.

### Kiểm tra toàn bộ luồng và sửa lỗi (17/12/2026)
- [x] Chạy lại toàn bộ test: backend 432/432 đạt, Flutter 285 đạt (2 bỏ qua), `flutter analyze` sạch.
- [x] Gọi thử 32 route GET của Flask, thời tiết, tìm địa chỉ (Nominatim), tìm đường (Valhalla, 2 tuyến), trợ lý 5 câu; mở trang công khai và app bản web trên trình duyệt: không lỗi console; đăng nhập sai báo đúng câu.
- [x] Sửa lỗi: app có hộp thoại "Cần hỗ trợ" nhưng không có nút mở → thêm nút trong Cài đặt › Hệ thống & Phiên bản (`settings_panel.dart`), tách hộp thoại thành widget riêng để không lỗi "controller đã hủy" khi đóng; thêm `test/settings_support_test.dart`.
- [x] Sửa `backend/support.py`: tài khoản đăng ký bằng email (không có số điện thoại) gửi yêu cầu hỗ trợ thì hiện email đã che thay vì để trống. **Cần khởi động lại Flask** để chạy bản sửa.
- [x] Sửa `backend/test_support.py` (gọi `credential_tag()` ngoài app context); bỏ 3 cảnh báo analyzer (`api_service.dart`, `_togglePeriod` không dùng).
- [x] `.gitignore`: bỏ qua file khóa `~$*` của Office, mô hình Vosk `assets/models/*.zip` (tải bằng `CHUAN_BI_VOSK.bat`), `_vosk_src/`.
- [ ] Màn hình bên trong app (sau đăng nhập) và trang quản trị chưa thử lại hôm nay: cần tài khoản của người dùng.
- [x] Câu báo cần đăng nhập (`/api/notify/channels`…) bỏ chữ Zalo.
- [x] Trang quản trị › Người dùng: cột "Tài khoản" hiện họ tên và email đã che (tài khoản email trước đây chỉ hiện "—"), nút "Xem số" chỉ còn ở tài khoản cũ có số điện thoại, bỏ cột Zalo; API `/api/admin/users` trả thêm `full_name`, `email_masked` (test mới trong `test_accounts`). Mở lại trang quản trị bằng Ctrl+F5 (`dashboard.js` lên `ui-v40`).

### Báo cáo Word theo mẫu của trường (16/12/2026)

- [x] Dựng lại báo cáo y theo mẫu `Mau_cua_truong_cung_cap.docx` (Times New Roman 14, lề trái 3,5 cm, giãn dòng như mẫu, bìa khung đôi + logo, số trang La Mã cho phần đầu, Mục lục/Danh mục bảng tự động): bìa ngoài, bìa trong, Phiếu nhận xét GVHD (BCTN-04-2022) và Phiếu theo dõi tiến độ (BCTN-03-2022) dựng sẵn theo mẫu, 1 trang chờ dán scan Quyết định giao đề tài, Lời cam đoan, Lời cảm ơn, Tóm tắt, Mục lục, Danh mục viết tắt/bảng/hình, **Chương 1** (mục 1.1 chỉ ghi tên đề tài). File: `bao_ve_do_an/Bao_Cao_Tot_Nghiep_Theo_Mau_Truong.docx` (+ `.pdf`); script: `bao_ve_do_an/cong_cu/tao_bao_cao_theo_mau.py` và `cap_nhat_muc_luc_word.ps1`. File Word cũ `Bao_Cao_Tot_Nghiep_HeatWatch.docx` giữ nguyên.
- [x] Người dùng duyệt phần bìa → Chương 1 (16/12/2026).
- [x] **Chương 2. Công nghệ sử dụng** (10 mục: ESP32/Arduino IDE, linh kiện trạm đo, A7680C + MQTT, Python/Flask, MySQL, TensorFlow/LSTM, Flutter, OSM/Nominatim/Valhalla, Gemini + giọng nói, Telegram Bot), Bảng 2.1–2.2, Hình 2.1–2.15 (mỗi mục có hình logo “Giới thiệu …” như mẫu: logo Gemini lấy từ file mẫu, các logo khác tải từ Wikimedia Commons vào `bao_ve_do_an/anh/logo/`; sơ đồ vẽ bằng `bao_ve_do_an/cong_cu/ve_hinh_chuong2.py`, ảnh ở `bao_ve_do_an/anh/chuong2/`); Danh mục hình tự cập nhật; thêm 8 thuật ngữ viết tắt; bỏ lặp dòng tiêu đề bảng khi bảng sang trang; sửa mục 1.3: đăng ký, đăng nhập bằng email như app hiện tại (không phải số điện thoại).
- [x] Người dùng duyệt Chương 2 (16/12). Mục 2.10 viết lại theo luồng Telegram thật (đăng nhập → mã liên kết 10 phút → Start; cảnh báo ≥ 41 °C, 30 phút/lần, nút Tạm tắt 2 giờ, /stop); bỏ Zalo.
- [x] Chương 3 Phân tích và thiết kế hệ thống (16/12): 3.1 yêu cầu (Bảng 3.1 phân quyền), 3.2 bốn sơ đồ use case, 3.3 đặc tả 11 use case (Bảng 3.2–3.12), 3.4 bốn sơ đồ hoạt động, 3.5 sáu sơ đồ tuần tự, 3.6 ERD + chi tiết 7 bảng CSDL (Bảng 3.13–3.20, đặt thẳng trong 3.6.2 thay vì phụ lục). Hình vẽ bằng `cong_cu/ve_hinh_chuong3.py`, lưu ở `anh/chuong3/`. Báo cáo 54 trang.
- [x] Người dùng duyệt Chương 3 (16/12/2026).
- [x] Chương 4 Cài đặt chương trình (16/12/2026): triển khai, 16 hình giao diện chụp thật (web, app, quản trị), Bảng 4.1 kiểm thử tự động (backend 421/421, Flutter 284 đạt + 2 bỏ qua), Bảng 4.2 16 testcase. Báo cáo 72 trang.
- [x] Sửa lỗi trang quản trị: thẻ “Cài đặt bot Telegram” và “Yêu cầu hỗ trợ” không chuyển trang (dashboard.js, admin.css); sửa test admin_login trong backend/test_notify_links.py.
- [x] Người dùng duyệt Chương 4 (16/12/2026).
- [x] Chương 5 Kết luận và kiến nghị (16/12/2026): 5.1.1 đã làm được, Bảng 5.1 đánh giá mức độ hoàn thành (9 mục tiêu, có minh chứng UC/Hình), 5.1.2 chưa làm được, 5.2 kiến nghị. Báo cáo 75 trang.
- [x] Người dùng duyệt Chương 5.
- [x] Tài liệu tham khảo: 19 nguồn kiểu IEEE sau Chương 5 (trang 60–62), trích dẫn [1]–[19] trong Chương 1–2; mọi nguồn đã mở kiểm tra ngày 16/12/2026. Sửa kèm: SHT31 ±0,2 °C (theo Sensirion), nút “Tắt cảnh báo 2 giờ” ở Chương 2–3.
- [ ] Người dùng duyệt phần Tài liệu tham khảo.
- [x] Bổ sung báo cáo theo slide `Thuyet_trinh_DATN_HeatWatch_LeDucTien.pptx` (16/12/2026, chỉ sửa báo cáo, giữ nguyên slide): đăng nhập Google (1.3, UC-02, 4.4.1); giờ khởi hành, chia đoạn ≤2 km/5 phút, công thức S = 0,60·E + 0,25·t + 0,15·d (UC-05); câu gọi “Xin chào trợ lý”, tự đóng sau 6 giây (UC-06, 4.4.4); nguồn 12 V hạ áp (4.2); 279.660 giờ tiền huấn luyện, 1.080 giờ tinh chỉnh (2.6); mục 4.7 Đánh giá mô hình (Bảng 4.3, 4.4); kiến nghị thêm gió, bức xạ mặt trời. Báo cáo 82 trang.
- [x] Thêm ảnh minh chứng vào slide theo góp ý của thầy (16/12/2026): bản mới `bao_ve_do_an/Thuyet_trinh_DATN_HeatWatch_LeDucTien_co_anh.pptx`, 20 slide (file gốc trong Downloads giữ nguyên), dựng bằng `cong_cu/chen_anh.py`. Slide 2 bảng chỉ số nóng bức Rothfusz (`cong_cu/ve_bang_hi.py`); slide 6 ảnh Lịch sử số đo trong /admin; thêm slide dự báo so với thực tế, slide trợ lý trả lời bằng số đo thật, slide giao diện app, slide trang quản trị; slide cảnh báo thêm ảnh vỏ trạm, nhật ký cảnh báo, liên kết Telegram. Đã sửa số cũ: kiểm thử máy chủ 421/421 (18 bộ), Flutter 284 đạt; “theo NOAA” → “dựa trên NOAA”.
- [ ] Slide “Kết quả đạt được” vẫn ghi “Gói cài Android 116,6 MB, đã cài và chạy trên điện thoại thật” chưa kiểm chứng (APK hiện ≈ 115,6 MiB; tiến độ ghi chưa cài lên điện thoại): người dùng xác nhận hoặc sửa.
- [ ] Chưa có ảnh chụp tin nhắn cảnh báo thật từ bot Telegram: người dùng chụp trên điện thoại để chèn vào slide cảnh báo và mục 2.10.
- [ ] Quyết định ngưỡng cảnh báo: hệ thống dùng Nguy hiểm từ 41 °C, Cực kỳ nguy hiểm từ 54 °C; NWS hiện hành là 103 °F (≈39,4 °C) và 125 °F (≈51,7 °C) (weather.gov/ama/heatindex). Giữ nguyên (báo cáo đã ghi rõ chênh lệch) hay đổi `backend/heat_levels.py`, app, test và báo cáo sang mốc NWS.
- [x] Trang quản trị › Người dùng đã sửa ngày 17/12/2026 (bỏ Zalo, hiện tài khoản email). Hình 4.13 trong báo cáo vẫn là ảnh cũ: người dùng chọn giữ nguyên báo cáo.
- [x] Chụp lại ảnh giao diện app/web cho Chương 4 (đã chụp mới ngày 16/12/2026 vào `bao_ve_do_an/anh/chuong4/`; ảnh cũ chụp ngày 09/12/2026, màn Thời tiết còn dòng cũ "Thời tiết hiện tại từ Open-Meteo" (backend nay chỉ dùng số đo trạm).
- [ ] Người dùng dán bản scan Quyết định giao đề tài (văn bản của Trường có số, dấu) vào trang chờ; điền ngày tuần ở Phiếu theo dõi tiến độ và ngày ký ở Lời cam đoan; xin GVHD ký 2 phiếu.

### Xác thực Email, màn hình Đăng nhập/Đăng ký riêng cho App & chỉ giữ Telegram (14/12/2026)

- [x] **Màn hình Đăng nhập (`LoginPage`) và Đăng ký (`RegisterPage`) riêng biệt chỉ cho app Flutter** (`lib/screens/auth_screens.dart`), giữ nguyên bản web Flask (`127.0.0.1:5000/` và `/admin`).
- [x] **Đăng ký (`RegisterPage`):** Họ tên, Email, Mật khẩu, Nhập lại mật khẩu, tick đồng ý điều khoản; kiểm tra hợp lệ ngay khi nhập (email, mật khẩu ≥ 8 ký tự, khớp mật khẩu), nút con mắt ẩn/hiện mật khẩu, dấu tích xanh lá (`✓`) khi điền đúng; gửi email xác minh qua Gmail SMTP (`SMTP_USER`/`SMTP_PASSWORD` trong `backend/.env`), lưu user với `uid` và luôn ép `role = "user"` ở server (`backend/accounts.py`); đăng ký xong tự chuyển sang màn Đăng nhập.
- [x] **Đăng nhập (`LoginPage`):** Email + Mật khẩu (có dấu tích xanh khi hợp lệ, nút con mắt), chống bấm đúp khi đang xử lý, **Quên mật khẩu?** gửi liên kết đặt lại mật khẩu về email (`/api/account/reset-page`), nút **Đăng nhập bằng Google** (chờ cấu hình `GOOGLE_CLIENT_ID` trong `backend/.env`).
- [x] **Xác minh email & giữ phiên bền vững:** tự làm mới trạng thái tài khoản khi quay lại app (`AppLifecycleState.resumed`) và có nút **Kiểm tra** / **Gửi lại** trong **Cài đặt → Tài khoản**; khi email đã xác minh hiển thị dấu tích xanh **Đã xác minh**. Lưu phiên vào `FlutterSecureStorage` + `SharedPreferences` (`lib/services/account_session.dart`) để tắt app / tải lại trang không mất đăng nhập, chỉ thoát khi bấm **Đăng xuất**.
- [x] **Chỉ giữ cảnh báo qua Telegram, dọn giao diện Cài đặt:** gỡ toàn bộ nhãn/cấu hình cảnh báo Zalo (`lib/l10n/app_strings.dart`, `backend/.env`), xóa mục **Cần hỗ trợ** và ẩn mục **Kết nối máy chủ / Địa chỉ máy chủ** khỏi người dùng (`lib/widgets/settings_panel.dart`).
- [x] **Kiểm thử:** Backend `test_accounts.py` đạt **45/45 PASS** (gồm `EmailAuthTests`); Flutter `check_flutter.ps1 -Task test` đạt **270/270 PASS** (2 bỏ qua, 0 fail); đã build web (`check_flutter.ps1 -Task web`) và kiểm thử luồng thật từ đầu đến cuối trên Chrome (`http://localhost:8080/`).
- [x] (26/12) **Đăng nhập Google trên điện thoại:** hết lỗi mã 10, nhật ký máy chủ ghi `POST /api/account/google` 200 lúc 16:19.
- [ ] Google Cloud, trang Audience: Publish app hoặc thêm Test users để người khác cũng đăng nhập Google được.
- [ ] **Thử trên điện thoại Android thật:** máy hiện chưa kết nối thiết bị qua `adb`; cần chép `app-release.apk` sang điện thoại để thử xác minh email từ Gmail thật, thông báo nền, dẫn đường GPS thật và micro giọng nói thật.

### Trợ lý nói chuyện tự nhiên với Gemini (13/12/2026, chưa commit)

- [x] Câu chào mở đầu theo giờ do app tự sinh (không gọi API): "Chào buổi tối! Mình là trợ lý AI HeatWatch. Hôm nay bạn cần mình giúp gì nào?".
- [x] Lời dặn Gemini thêm luật giọng nói: xưng mình/bạn, 1–2 câu, chào không kể tính năng, không chào lại, cảm ơn/tạm biệt, không emoji/markdown, không bịa số, câu ngoài chủ đề kéo về thời tiết/sức khỏe. Bộ luật dự phòng nói cùng giọng.
- [x] 9 cặp hội thoại mẫu trong mảng riêng `CHAT_EXAMPLES` (`backend/assistant_examples.py`), gửi thành các lượt chat trước câu thật.
- [x] Phiên chat: app tạo mã phiên một lần cho mỗi cuộc trò chuyện, máy chủ giữ 10 lượt gần nhất và gửi lại cho Gemini (nhớ ngữ cảnh). `temperature` 0.8 (`GEMINI_TEMPERATURE`).
- [x] Hỏi thời tiết/nóng/mưa/bụi: máy chủ ghép số đo trạm gần nhất (thật trước, bụi kèm "chưa hiệu chuẩn") vào câu gửi Gemini.
- [x] Test: backend 433 đạt (thêm 16 test trong `backend/test_gemini_assistant.py`); Flutter đạt, analyze sạch. Thử thật bằng khóa Gemini: 9 câu liên tiếp trong một phiên.
- [ ] Phiên chat nằm trong bộ nhớ máy chủ: khởi động lại Flask thì mất (phiên mới tự lấy lại lịch sử app gửi kèm).
- [ ] Thử bằng giọng nói thật trên điện thoại (build lại APK).

### Tài khoản người dùng cho Telegram/Zalo (12/12/2026, commit `b6986f1`)

- [x] Không đăng nhập vẫn dùng mọi thứ; **chỉ nhận cảnh báo qua Telegram/Zalo cần tài khoản**. Đăng ký bằng số điện thoại (chuẩn hóa 0xxxxxxxxx / +84 / 84, có dấu cách, chấm) + mật khẩu ≥ 8 ký tự (hash werkzeug). Đăng nhập, đăng xuất, đổi mật khẩu, xóa tài khoản (xóa luôn kết nối). Token Bearer 30 ngày, lưu `flutter_secure_storage`; đổi mật khẩu / xóa / admin đặt lại thì mọi phiên cũ hết hiệu lực. (`backend/accounts.py`, `lib/services/account_session.dart`, `lib/widgets/account_sheet.dart`)
- [x] Bảng mới `user_accounts`, `user_sessions`, `user_notify_links` tự tạo khi khởi động. Bảng cũ `app_users`, `app_sessions` để nguyên (người dùng chọn "tạo bảng mới").
- [x] Kết nối Telegram/Zalo gắn với tài khoản (MySQL), không gắn với máy; một tài khoản kết nối được cả hai kênh. Mọi `/api/notify/*` bắt buộc token. **Kết nối cũ theo mã máy bị tắt: 2 kết nối (1 Telegram, 1 Zalo, cùng 1 máy)** trong `backend/instance/notify_subscribers.json`; tệp vẫn giữ, không còn đọc.
- [x] Chống dò: sai 10 lần theo số hoặc IP thì chặn 15 phút; đăng ký 5 lần/giờ mỗi IP; lỗi đăng nhập và câu "quên mật khẩu" không lộ số đã đăng ký; số điện thoại không ghi log, không có trong API công khai.
- [x] Quên mật khẩu: bot gửi mã 6 số qua kênh đã kết nối (10 phút, sai 5 lần hủy, 3 lần xin/15 phút mỗi số); chưa kết nối thì liên hệ admin. `/admin` → **Người dùng**: số đã che + **Xem số**, ngày tạo, đã kết nối Telegram/Zalo chưa, **Đặt lại mật khẩu** (mật khẩu tạm hiện một lần, lần đăng nhập đầu bắt đổi), **Khóa/Mở khóa**.
- [x] App: thẻ **Tài khoản** trong Cài đặt; thẻ Zalo/Telegram và hộp hỏi lúc mở app mời đăng nhập/đăng ký trước rồi quay lại bước kết nối. Tiếng Việt/Anh (lỗi máy chủ dịch theo mã), sáng/tối. Trợ lý: "bật cảnh báo Zalo" khi chưa đăng nhập nói cần đăng nhập và mở Cài đặt.
- [x] Test: backend 399 đạt (thêm `backend/test_accounts.py`); Flutter 271 đạt, 2 bỏ qua (thêm `test/account_test.dart`, sửa `test/notify_test.dart`, thêm `test/flutter_test_config.dart` giả lập bộ nhớ an toàn); `flutter analyze` sạch. Đã thử trên Chrome (app bản web + `/admin` qua Flask tạm cổng 5001), tài khoản thử đã xóa.
- [ ] Mã đặt lại mật khẩu và bộ đếm chống dò nằm trong bộ nhớ: khởi động lại Flask thì mất (chấp nhận được cho đồ án; triển khai thật nên chuyển vào MySQL/Redis).
- [ ] Thử trên điện thoại Android thật: đăng ký, kết nối Telegram/Zalo, quên mật khẩu bằng mã từ bot thật (bot chưa gửi mã đặt lại lần nào ngoài test).
- [ ] Bảng cũ `app_users`, `app_sessions` (cột `birth_year`) vẫn còn: người dùng quyết định có xóa không.

### Trung thực dữ liệu — giai đoạn 1 hoàn thiện (10/12/2026)
- [x] Trạm ảo `ESP32_11..18` luôn hiện là **"Trạm mô phỏng NN"** (máy chủ `station_names.py`, web `dashboard.js`, app `stationLabel`); tên riêng thêm "(mô phỏng)". Mã thiết bị và dữ liệu MySQL giữ nguyên.
- [x] Huy hiệu "MÔ PHỎNG" ở danh sách trạm, chi tiết trạm, popup; ghim rỗng/nét đứt, vùng nhiệt nhạt trên bản đồ web và app; chú thích bản đồ. Trợ lý đọc "trạm mô phỏng 12" và Claude nhận cờ `mo_phong`.
- [x] Dự báo: API gắn `simulated`; web và app ghi rõ khi dự báo chạy trên số liệu mô phỏng. `/api/sensor/forecast` không kèm `device_id` chọn trạm thật gửi gần nhất; tab Thời tiết mặc định chọn trạm thật.
- [x] Bụi chưa hiệu chuẩn: `DUST_CALIBRATED=0` (mặc định) thì ghi "Bụi (ước tính) · chưa hiệu chuẩn", không xếp loại chất lượng không khí, không đưa vào khuyến nghị, không gửi cảnh báo Telegram/Zalo theo bụi.
- [x] README ghi đúng: dữ liệu fine-tune `phu_hoa_tdm_45d.csv` là Open-Meteo + dao động mô phỏng, chỉ số MAE/R² chưa kiểm chứng trên cảm biến thật; thêm bảng "Dữ liệu thật và dữ liệu mô phỏng".
- [x] Test: backend 299 đạt (thêm 5), Flutter 246 đạt, 2 bỏ qua (thêm 4); `flutter analyze` sạch.
- [x] (25/12) Khởi động lại Flask để chạy code mới; mở web bằng Ctrl+F5 (tệp tĩnh đã lên `ui-v31`).
- [ ] Build lại APK để điện thoại có nhãn trạm mô phỏng và bụi chưa hiệu chuẩn.
- [x] Giai đoạn 2: `backend/ml/real_data.py` đếm chuỗi giờ liên tục (giống cách gom giờ của dự báo, không nội suy); `backend/ml/evaluate_real_station.py` chấm LSTM trên số đo thật so với persistence, chưa đủ 17 giờ liên tục thì chỉ báo "chưa đủ"; API `/api/model/real-data-status` và thẻ "Dữ liệu trạm thật" ở mục Dự báo trang admin; 16 test mới (`backend.test_real_data`).
- [x] Tài liệu bàn giao chung `PROJECT_HANDOFF.md` (Claude + Neon kiểm tra chéo); báo cáo cũ chuyển vào `docs_archive/`; script đánh giá nạp `backend/.env` (10/12/2026).
- [ ] Khi thẻ "Dữ liệu trạm thật" báo đủ 152 cửa sổ: chạy `python backend/ml/evaluate_real_station.py --device ESP32_01 --output backend/ml/reports/real_eval_v1.json` (và thêm `--model`/`--scaler` của v2 để so), rồi đưa kết quả thật vào README và slide.
- [ ] **(20/12) Đo nhanh LSTM trên số đo thật ESP32_01** (`bao_ve_do_an/cong_cu/du_bao_tram_that_video.py`, không gồm dữ liệu nạp thử): 47 cửa sổ 12+5 giờ, MAE **9,54 °C**, kém cách giữ nguyên giá trị cuối (**1,91 °C**). Chỉ số nóng bức theo giờ của trạm trung bình 41,8 °C, cao nhất 48,9 °C, trong khi bộ chuẩn hóa của mô hình chỉ học khoảng 16–40 °C. Cần: kiểm tra trạm có bị nóng do vỏ/nắng chiếu không, rồi huấn luyện lại hoặc tinh chỉnh bằng số đo trạm; xem lại các câu trong báo cáo/slide nói về độ chính xác dự báo (chưa sửa báo cáo).
- [ ] **Bật ESP32_01 chạy liên tục** (≥ 12 giờ để dự báo trạm thật, ≥ 7 ngày để đánh giá mô hình). Ngày 10/12: mới 41 giờ dữ liệu, chuỗi liên tục dài nhất 6 giờ.

### Nhóm 1 — sửa lỗi chương trình (10–11/12/2026, chưa commit)
- [x] A1 Trợ lý hiểu "sáng/trưa/chiều/tối/đêm" sau giờ: "lúc 7 giờ sáng" lúc 14:00 không còn ra 19:00 mà hỏi lại giờ (quá 5 giờ tới); thêm "7h sáng", "3 giờ rưỡi chiều", "7 giờ kém 15 tối", gõ không dấu, "at 7 am" (`backend/voice_assistant.py`, test `backend/test_voice_corpus.py`).
- [x] A2 "tìm đường đến chợ Lớn ngày mai / sáng mai" (không có giờ): báo chỉ dự báo 5 giờ tới, hỏi giờ đi, giữ nơi đến.
- [x] A3 Chuông chỉ đếm trạm **thật** đang nóng (mức ≥ Rất thận trọng), không còn hiện số bản tin cũ.
- [x] A4 `/api/alerts` và tab Cảnh báo (app, web) mặc định bỏ trạm mô phỏng (`include_simulated=1` nếu cần) và gộp bản tin liên tiếp của một trạm thành một đợt (bắt đầu, kết thúc, chỉ số cao nhất).
- [x] A5 Nhãn mô hình ghi đúng: tinh chỉnh trên dữ liệu mô phỏng, MAE đo trên dữ liệu mô phỏng.
- [x] A6 Dọn: `.env.example` (`FORECAST_IMPUTATION=0`, bỏ `OPEN_METEO_*`), xóa `backend/static/rain_routes.js`, bỏ tham số `fresh` và tên `openMeteoTimeout` trong app.

### Nhóm 2 — nghiệp vụ (11/12/2026, chưa commit)
- [x] **Tìm đường tránh nóng** (đổi tên từ "tránh mưa"): xếp hạng tuyến chỉ theo chỉ số nóng bức, bỏ trọng số mưa 40 %. Cảm biến mưa chỉ dùng để thông báo: trạm **thật** trong 2 km quanh tuyến đang báo mưa thì hiện và đọc "Trạm 01 gần tuyến đang ghi nhận có mưa (đo lúc HH:MM)"; trạm mô phỏng không dùng. Tuyến chưa xếp hạng thì app nói rõ lý do và tỉ lệ thời gian đi có số liệu (`backend/rain_routes.py`, `backend/route_heat.py`, `lib/widgets/rain_route_panel.dart`).
- [x] Không còn chữ "dự báo mưa", "khả năng mưa" ở app, web, trợ lý: LSTM chỉ dự báo chỉ số nóng bức. Ô "Khả năng mưa" ở tab Thời tiết (luôn "—") thay bằng **"Mưa tại trạm"** (Có mưa / Không mưa); thẻ Môi trường không còn "Xác suất %" hay "Trời khô ráo" đoán, không có số đo mưa thì ghi "Chưa có số đo".
- [x] **Trạm mô phỏng dừng khi trạm thật tắt** (không có số đo mới trong 2 phút); bỏ hẳn Open-Meteo và hằng số 31 °C / 70 % trong `backend/virtual_devices.py`.
- [x] Trạm mô phỏng không còn bị coi là số đo thật: `/api/weather`, `/api/environment` ưu tiên trạm thật và gắn `simulated`; trợ lý và app đọc "theo trạm mô phỏng"; nguồn nhiệt trên tuyến có loại "simulated" với nhãn riêng; "trạm nào nóng/mát nhất" ưu tiên trạm thật, trạm mô phỏng thì nói rõ.
- [x] Thời tiết một nơi không có trạm (vd. Đà Lạt): trợ lý nói "Chưa có trạm đo gần Đà Lạt.", không hứa "5 giờ tới". Bán kính thống nhất 3 km ở app (`weather_panel.dart`) và máy chủ (`weather.py`).
- [x] **Thang NOAA / National Weather Service** thống nhất ở máy chủ, web, app, trợ lý, Telegram/Zalo, firmware: dưới 27 °C An toàn; 27–32 Thận trọng; 32–41 Rất thận trọng; 41–54 Nguy hiểm; từ 54 Cực kỳ nguy hiểm. Một chỗ duy nhất: `backend/heat_levels.py` (web nhận qua `window.HEATWATCH_SCALE`, app `kHeatLevelThresholds` có test đối chiếu). Tab Cảnh báo, chuông, thông báo nền tính từ 32 °C; **Telegram/Zalo gửi từ 41 °C**, đổi được bằng `ALERT_HEAT_INDEX` trong `backend/.env` (vd. hạ xuống khi demo).
- [x] Tin Telegram/Zalo vẫn gửi mọi người đã kết nối, nay ghi rõ tên trạm, khu vực (tọa độ + Google Maps), giờ đo và nguồn thang.
- [x] Web: cảnh báo trực tiếp (SSE) bỏ qua trạm mô phỏng, trừ khi đang xem đúng trạm đó.
- [x] Firmware: `getWarning` trong `firmware/heatwatch_a7680/heatwatch_a7680.ino` đổi sang thang NOAA (chữ không dấu). Đã biên dịch thử 11/12 bằng `arduino-cli` đi kèm Arduino IDE (bo `esp32:esp32:esp32`, lõi ESP32 3.3.11): 27 % bộ nhớ chương trình, 7 % RAM. **Chưa nạp.**
- [x] Test viết trước rồi mới sửa. Kết quả: backend 342 đạt (giai đoạn 1: 299), Flutter 259 đạt / 2 bỏ qua (giai đoạn 1: 246), `flutter analyze` sạch. Có thêm `backend/test_heat_levels.py`, `test/heat_scale_test.dart`. Commit `3f5fceb`, đã push.
- [x] **Nạp firmware mới lên ESP32_01** (11/12 09:37, `arduino-cli` của Arduino IDE, bo `esp32:esp32:esp32` – cổng COM12, chip CP210x, đúng bo IDE đã dùng trước đó; ghi xong, kiểm tra hash đạt). Sau khi nạp, trạm gửi lại đều 10 giây/lần qua 4G, có GPS, không còn UV. Chữ trên OLED chưa có ai nhìn tận mắt.
- [x] Khởi động lại Flask (11/12, chạy nền từ phiên của Claude).
- [x] **Build APK release** 11/12 09:42: `build/app/outputs/flutter-apk/app-release.apk` (57,5 MB). `flutter build apk` qua `tool/check_flutter.ps1 release-apk` lỗi Gradle "Cannot invoke File.exists() because parent is null"; build được bằng cách gán ổ ảo cho thư mục cha `Do_an_IoT` rồi chạy `android\gradlew.bat assembleRelease` trong `<ổ>:\he_thong_nong_buc\android`.
- [ ] **Cài APK lên điện thoại:** máy tính không thấy điện thoại qua `adb` (chưa cắm USB / chưa bật gỡ lỗi USB). Người dùng chép `app-release.apk` sang điện thoại để cài, hoặc cắm cáp và bật gỡ lỗi USB rồi nhờ Claude cài.
- [ ] Sửa `tool/check_flutter.ps1 release-apk` cho khỏi lỗi "parent is null" (chưa tìm ra nguyên nhân gốc).

### Sau Nhóm 1+2 (11/12/2026)
- [x] T26a Tìm đường **ưu tiên trạm thật**: đoạn đường có cả trạm thật và trạm mô phỏng trong 2 km thì dùng trạm thật (số đo rồi LSTM), kể cả khi trạm mô phỏng gần hơn; chỉ dùng trạm mô phỏng khi không có trạm thật. Sửa kèm: dự báo LSTM chạy trên trạm mô phỏng trước đây ghi nguồn `lstm`, nay ghi `simulated` (`backend/route_heat.py`; 4 test mới trong `backend/test_rain_routes.py`).
- [x] T26b Web **đủ 5 màu** cho 5 mức NOAA, cùng mã màu với app: màu nằm trong thang ở `backend/heat_levels.py` (`COLORS`, có test đối chiếu với `levelColor` của app), template sinh `.lvl-<mã>{--heat:…}`, `backend/static/heat_levels.css` tô ghim, huy hiệu, thẻ chỉ số, ô dự báo, cảnh báo, danh sách trạm; vùng nhiệt bản đồ và đường ngưỡng biểu đồ cũng theo màu thang.
- [x] L7 Nhãn "Đỉnh điểm" tô theo mức của giờ đỉnh (an toàn thì xanh), không còn luôn vàng.
- [x] T25 Xóa `tool/check_rain_routes_ui.py` (kiểm tra khung tìm đường trên web đã bỏ).
- [x] Firmware biên dịch thử được (xem trên).
- [x] Test: backend 349 đạt, Flutter 259 đạt / 2 bỏ qua, `flutter analyze` sạch.
- [x] **Xem web trên Chrome thật** (11/12, Playwright điều khiển Chrome, sáng và tối; ảnh chụp và số đo màu thực tế): ghim, huy hiệu, cảnh báo, ô dự báo, nhãn "Đỉnh điểm" (55 °C → đỏ sẫm `#9F1239`; toàn an toàn → xanh `#0D9488`) đúng màu thang. Cảnh báo trực tiếp: bản tin thử của trạm mô phỏng 12 bị ẩn khi không chọn trạm đó, hiện khi chọn; bản tin trạm 01 vẫn hiện. Dự báo và SSE thử chỉ thay trong trình duyệt (`page.route`), **không ghi gì vào MySQL**.
- [x] Lần xem này tìm thêm 2 lỗi, đã sửa (test viết trước): chú thích bản đồ còn thang cũ "Mát mẻ / Nóng bức / Rất nóng" → nay 5 mức sinh từ thang; viền ô giờ đỉnh luôn vàng → theo mức. Đính chính: trang công khai `/` **có** dùng `public.html` (được `index.html` nhúng), không phải tệp bỏ.
- [ ] Ở vị trí mặc định (trung tâm TP.HCM) không có trạm trong 3 km nên trang ghi "Chưa tải được thông tin thời tiết. Đang hiển thị số đo gần nhất." — đúng hành vi nhưng câu chữ nên nói rõ "chưa có trạm đo gần vị trí này".
- [ ] `backend/.env` trên máy vẫn đặt `FORECAST_IMPUTATION=1` (code mặc định 0): người dùng tự đổi nếu muốn tắt nội suy.

### Kiểm tra toàn bộ trên Chrome: web công khai, admin, app bản web (11/12/2026, chưa commit)
- [x] **Lỗi 500 ở `/api/weather` và `/api/environment`** khi chạy `python backend/app.py`: `backend/weather.py` thiếu `is_virtual` ở nhánh nhập dự phòng (`except ImportError`), nên ô thời tiết web/app không tải được. Test chạy dạng gói nên không thấy. Thêm test quét mọi module backend: hai nhánh nhập phải cùng tên (`backend/test_weather.py`, `ScriptModeImportTests`).
- [x] **Bản đồ app (bản web) nền đen khi mới mở tab**: ô ảnh mức phóng đúng đã tải nhưng không được vẽ tới khi chạm bản đồ, do bản đồ nhảy từ mức 5 lên 16 ngay trong `onMapReady`. Sửa: căn khung ở khung hình sau (`lib/widgets/station_map.dart`). Không viết được test widget (test không vẽ ảnh thật); kiểm chứng bằng Chrome trước/sau.
- [x] **Chuông và "Điểm đang cảnh báo" trên web đếm cả trạm mô phỏng** (9) trong khi danh sách cảnh báo chỉ có trạm thật → nay chỉ đếm trạm thật, khớp app (A3).
- [x] **Trạm mô phỏng trông như có phần cứng thật**: web ghi "GPS ATGM336H · 20 vệ tinh", "6/6 phần cứng ổn", thời gian chạy và RAM giả lập; app ghi "GPS ATGM336H". Nay ghi "Vị trí mô phỏng", "Không có phần cứng (mô phỏng)"; hộp Chi tiết không hiện gói chẩn đoán giả lập. Chỉ sửa hiển thị, không đổi dữ liệu ghi MySQL (`backend/static/dashboard.js` `ui-v37`, `lib/models/sensor.dart`, `lib/l10n/app_strings.dart`; test trong `backend/test_station_names.py`, `test/sensor_test.dart`).
- [x] Admin kiểm tra bằng một Flask tạm cổng 5001 (tài khoản tạm chỉ trong tiến trình, tắt MQTT, trạm mô phỏng và bot Telegram/Zalo; không sửa `.env`), chỉ xem 5 mục, không thêm/sửa/xóa thiết bị. Đã tắt sau khi xong.
- [x] Test: backend 355 đạt, Flutter 260 đạt / 2 bỏ qua, `flutter analyze` sạch.
- [ ] Thẻ chỉ số LSTM trên trang admin vẫn mang nhãn "Dữ liệu CSV" và "851 mẫu train" (lấy từ `metrics.json` của lần huấn luyện); câu chú thích bên dưới đã nói rõ chưa đo trên trạm thật. Có thể đổi nhãn thành "Dữ liệu mô phỏng" nếu muốn.

### Thiết bị ESP32 (`firmware/`)
- [x] Đo nhiệt độ, độ ẩm bằng SHT31; tính chỉ số nóng bức (HI) ngay trên mạch.
- [x] Màn OLED hiển thị số đo và trạng thái GPS.
- [x] Gửi dữ liệu qua 4G A7680C bằng MQTT (lệnh AT), chu kỳ 10 giây, không cần WiFi.
- [x] Lấy vị trí bằng GPS ATGM336H; vẫn tương thích vị trí ước lượng qua mạng 4G (LBS).
- [x] Đọc cảm biến UV, mưa, bụi; gửi kèm trạng thái từng linh kiện (khối `hw`).
- [x] Thiết kế hộp in 3D (`firmware/enclosure/`).
- [x] Sơ đồ chân tổng thể có ảnh linh kiện thật, nền tối (thư mục `firmware/so_do_chan/`: `so_do_chan_tong_the.svg` / `.png`, dựng lại bằng `ve_so_do_chan.py`), 06/12/2026.
- [ ] **Chưa có mạch hạ áp 12V → 5V** (LM2596/MP1584) trong danh sách linh kiện: không được đưa 12V vào VIN của ESP32. Tạm cấp ESP32 bằng USB-C 5V, hoặc mua thêm mạch hạ áp.

### Máy chủ Flask + MySQL (`backend/`)
- [x] Nhận MQTT, lưu MySQL, tự tạo bảng và tự thêm cột còn thiếu.
- [x] API: thiết bị, số đo mới nhất, lịch sử, cảnh báo, kiểm tra máy chủ.
- [x] Đẩy cảnh báo trực tiếp xuống web và app (Server-Sent Events).
- [x] Dự báo 5 giờ bằng LSTM: MAE 1,90 °C, RMSE 2,52 °C, R² 0,61 (30/11/2026). *Đính chính 10/12: CSV fine-tune là Open-Meteo + dao động mô phỏng, không phải số đo thật; chỉ số chưa kiểm chứng trên cảm biến thật.*
- [x] Script tự huấn luyện lại mô hình định kỳ (`ml/auto_finetune.py`).
- [x] ~~Thời tiết, UV, bụi PM2.5 từ Open-Meteo~~ Nay thời tiết, mưa, bụi lấy từ trạm đo (UV đã bỏ 09/12, Open-Meteo đã gỡ khỏi thời gian chạy); cảnh báo sức khỏe chung cho mọi người.
- [x] Tìm đường xe máy **tránh nóng**: tuyến lấy từ Valhalla; nhiệt lấy từ trạm thật, rồi LSTM, rồi trạm mô phỏng (ghi rõ); xếp hạng chỉ theo chỉ số nóng bức (11/12: bỏ Open-Meteo và trọng số mưa).
- [x] Đăng nhập quản trị: có CSRF, chặn sau 10 lần sai, phiên 8 giờ.
- [x] Tự nạp `backend/.env` khi khởi động (`backend/env_file.py`).
- [x] 108 test backend đều qua.

### Website (`/` và `/admin`)
- [x] Trang công khai: bản đồ vệ tinh (giữ nhãn Hoàng Sa, Trường Sa), danh sách trạm, chi tiết trạm, tình trạng phần cứng.
- [x] Lịch sử có lọc, biểu đồ, xuất CSV.
- [x] Dự báo 5 giờ kèm chỉ số đánh giá mô hình.
- [x] Danh sách cảnh báo cập nhật trực tiếp.
- [x] Trang quản trị: thêm, sửa, tạm ngưng, bật lại thiết bị.

### App Flutter (`lib/`)
- [x] 4 tab: Thời tiết, Bản đồ, Cảnh báo, Cài đặt. Tự làm mới mỗi 15 giây và nhận cảnh báo trực tiếp.
- [x] Chi tiết trạm: lịch sử 24 giờ / 7 ngày, dự báo.
- [x] Định vị người dùng, tìm địa chỉ, lưu địa điểm gần đây.
- [x] Tìm đường tránh nóng, tô màu từng đoạn; báo mưa từ trạm thật gần tuyến.
- [x] Thẻ "Môi trường & Cảnh báo sức khỏe".
- [x] Giao diện sáng/tối, tiếng Việt/tiếng Anh, đổi địa chỉ máy chủ ngay trong app.
- [x] Dịch tiếng Anh phủ kín màn Đăng nhập/Đăng ký/Quên mật khẩu và các hộp thoại còn sót (Cần hỗ trợ, cập nhật app, liên kết Telegram, trạng thái tài khoản); thêm nút gạt VI/EN ngay màn đăng nhập để chọn tiếng Anh trước khi vào Cài đặt. Test `test/account_test.dart` ("login screen language toggle"), 29/12/2026.
- [x] APK release: `build/app/outputs/flutter-apk/app-release.apk`, build lúc 19:46 ngày 03/12/2026. Bản này chưa có các sửa đổi app của buổi tối.
- [x] Bản web release chạy nhanh (`.\tool\check_flutter.ps1 web`, mở ở `localhost:8080`): hiện dữ liệu sau ~0,5 giây, có màn chờ nền tối, CanvasKit đóng gói kèm; bản đồ nền tối khi chờ ảnh vệ tinh, không hủy ô ảnh giữa chừng, 06/12/2026.
- [x] Trợ lý giọng nói: nút mic nghe tiếng Việt, app tự tìm đường tránh nóng (trước 11/12 gọi là "tránh mưa"), xem thời tiết một nơi, mở tab, định vị; đọc câu trả lời. Backend `/api/assistant` dùng Claude khi có khóa, không thì dùng bộ hiểu lệnh tiếng Việt có sẵn (`backend/voice_assistant.py`), 06/12/2026.
- [x] Kiểm thử trợ lý với hơn 170 câu nói mẫu (`backend/test_voice_corpus.py`): có/không dấu, chữ hoa, đuôi câu "nhé/giúp mình/mà né mưa nha", giờ giấc, phương tiện, điểm đi "từ X"/"đang ở X", địa danh trùng từ thời tiết (Đà Nẵng, Hà Nội), câu hỏi trạm đo, ừ/dạ/thôi khỏi, tiếng Anh; dữ liệu gửi sai cho `/api/assistant` (không phải JSON, `text` không phải chữ, 300/301 ký tự, emoji, chữ tổ hợp NFD, ngữ cảnh rác); app chạy đúng từng loại lệnh và đọc lỗi khi không tìm thấy địa chỉ hoặc vị trí, 06/12/2026.
- [x] Dẫn đường từng bước (turn-by-turn): máy chủ trả các bước rẽ tiếng Việt từ Valhalla (`backend/navigation_text.py`); app bám GPS mỗi 3 giây (`lib/services/navigation.dart`), báo trước chỗ rẽ 300 m và 60 m, báo mưa/nóng phía trước, báo đến nơi; thanh dẫn đường có nút "Tìm đường khác" và "Dừng", 06/12/2026.
- [x] Đi sai đường: lệch khỏi tuyến quá 40 m (2 lần liên tiếp) thì tự tìm đường mới từ chỗ đang đứng; đi ngược hướng thì nhắc quay đầu, lùi quá 300 m thì tìm đường mới; GPS yếu thì không báo lệch nhầm, 06/12/2026.
- [x] Trò chuyện nhiều lượt với trợ lý: hỏi lại điểm đến, sau khi tìm đường hỏi "Bạn muốn bắt đầu dẫn đường không?"; trong lúc đi hỏi được "còn bao xa", "rẽ đâu tiếp", "phía trước có mưa không", "mình đi đúng đường chưa", "tìm đường khác", "dừng dẫn đường". Khung trò chuyện giữ lịch sử, tự nghe tiếp khi trợ lý đang chờ câu trả lời, 06/12/2026.
- [x] Kiểm thử dẫn đường và hội thoại: khoảng 75 câu hội thoại trong `backend/test_navigation.py`, 19 test phiên dẫn đường (`test/navigation_test.dart`), các kịch bản app từ lúc nói đến khi đến nơi, lệch tuyến, GPS yếu, đi ngược, dừng, màn hình hẹp 320 px (`test/voice_assistant_test.dart`); đã thử trên web với GPS giả, 06/12/2026.
- [ ] Thử dẫn đường bằng GPS thật trên điện thoại khi đi xe (đi lệch, quay đầu, đến nơi, tắt màn hình giữa đường).
- [x] Dẫn đường chạy nền trên Android: tắt màn hình hoặc chuyển app khác vẫn nhận GPS 2 giây/lần, vẫn đọc chỗ rẽ, vẫn tự tìm đường mới khi đi lệch; thông báo "Đang dẫn đường đến …" hiện chỗ rẽ tiếp theo và quãng đường còn lại (`NavigationService.kt`, foreground service loại location). Chỉ cần quyền vị trí "khi dùng ứng dụng". Máy không hỗ trợ thì tự quay về hỏi GPS 3 giây/lần, 07/12/2026.
- [x] iOS: đã viết phần xin quyền vị trí, lấy vị trí, dẫn đường nền và mở Telegram/Zalo (`ios/Runner/AppDelegate.swift`, `Info.plist`: NSLocationWhenInUseUsageDescription, UIBackgroundModes location/audio); giọng đọc vẫn chạy khi tắt màn hình, 07/12/2026.
- [ ] Build và thử bản iOS trên iPhone (cần máy Mac có Xcode; mã Swift chưa được biên dịch lần nào).
- [x] Ảnh đại diện trợ lý AI thay nút mic: cô gái AI tóc đen mái bằng, đeo tai nghe có mic, vẽ bằng code (`lib/widgets/assistant_avatar.dart`); giọng đọc nữ tiếng Việt (tự chọn HoaiMy/Google Tiếng Việt/Linh/vi-vn-x-gft, bỏ giọng nam), cao giọng hơn một chút, 07/12/2026.
- [x] Bấm vào trợ lý là trợ lý tự chào trước ("Chào buổi sáng/trưa/chiều/tối! Mình là trợ lý AI HeatWatch…") rồi tự bật mic nghe; trả lời được bằng giọng nói hoặc gõ chữ (bấm mic hoặc bấm ô gõ thì trợ lý ngừng nói ngay); mọi câu trả lời vừa đọc thành tiếng vừa hiện chữ trong khung chat. Mở lại thì chào ngắn "Mình đây…", đang chờ câu trả lời thì nhắc lại câu hỏi, đang dẫn đường thì chào theo điểm đến. Đã test từng trường hợp (`test/voice_assistant_test.dart`, nhóm "assistant talks first") và thử trên web, 07/12/2026.
- [x] Trợ lý chỉ điều khiển trong app HeatWatch (8 thao tác: tìm đường, thời tiết, mở tab, định vị, trả lời, bắt đầu/dừng/tìm lại dẫn đường). Nhờ việc ngoài app (mở Zalo/YouTube, gọi điện, nhắn tin, báo thức, wifi, âm lượng, chụp ảnh, cài đặt điện thoại…) thì trợ lý từ chối: "Mình chỉ điều khiển được trong app HeatWatch…". Claude cũng bị dặn như vậy; thao tác lạ Claude trả về bị bỏ. Test 38 câu ngoài app và 9 câu gần giống nhưng trong app (`backend/test_voice_corpus.py`), 07/12/2026.
- [x] Nút đóng (X) ở góc khung trò chuyện với trợ lý: không muốn trò chuyện nữa thì bấm để đóng. Đóng (bấm X, vuốt xuống, chạm ra ngoài) là trợ lý ngừng nói, ngừng nghe ngay; câu trả lời về muộn bị bỏ, không tự làm lệnh. Lịch sử trò chuyện vẫn giữ cho lần mở sau. 6 test trong nhóm "close button" (`test/voice_assistant_test.dart`), 07/12/2026.
- [x] Trợ lý kiểu trợ lý điện thoại (giống Xiao Ai), thay khung chat: màn hình mờ tối, ảnh đại diện nhảy lên rồi nói, lời nói hiện thành phụ đề chữ to; dưới cùng nút X (tắt trợ lý) bên trái, nút "Hỏi HeatWatch" bên phải (đang nghe thì thành "Xong" để gửi ngay). Chỉ cần nói; nút bàn phím để gõ khi cần, máy không có micro thì ô gõ tự hiện. Micro bị chặn thì báo rõ, bấm "Hỏi HeatWatch" lại là thử lại được, 07/12/2026.
- [x] Câu gọi "Xin chào HeatWatch" (hoặc "chào HeatWatch", "HeatWatch ơi", "hey HeatWatch"…): đang mở app mà nói câu này thì trợ lý tự bật lên, chào "Mình đây! Bạn cần gì nào?" rồi nghe; nói liền câu hỏi ("Xin chào HeatWatch, thời tiết ở Huế") thì trả lời luôn. Chỉ nghe khi app đang mở trên màn hình; tắt/bật trong Cài đặt. Máy không có micro hoặc lỗi 3 lần liên tiếp thì thôi nghe (`lib/services/wake_word.dart`; test `test/wake_word_test.dart`, nhóm "wake word" và "Xiao Ai style" trong `test/voice_assistant_test.dart`), 07/12/2026.
- [x] Sửa lỗi bản web không nghe/không nói được: bộ nhớ đệm build cũ (`.dart_tool/flutter_build`) bỏ sót plugin web `speech_to_text` và `flutter_tts`. Đã xóa và build lại; `tool/check_flutter.ps1 -Task web` giờ tự kiểm tra và build lại nếu thiếu, 07/12/2026.
- [x] Trợ lý đáp đúng tiếng người dùng nói: tiếng Việt (kể cả gõ không dấu như "tram nao nong nhat") thì trả lời tiếng Việt có dấu, tiếng Anh ("hi", "which station is hottest") thì trả lời tiếng Anh; Claude cũng được dặn như vậy. Giọng đọc theo tiếng của câu trả lời: tiếng Việt ưu tiên giọng nữ, máy chỉ có giọng nam (Windows "Microsoft An") thì vẫn đọc tiếng Việt; tiếng Anh dùng giọng nữ (Zira/Aria/Samantha/Google US English). Trên web chờ Chrome nạp xong danh sách giọng (trước đây đọc nhầm bằng giọng tiếng Anh); máy không có giọng tiếng đó thì chỉ hiện chữ. Test `backend/test_voice_corpus.py` và nhóm "female Vietnamese voice", 07/12/2026.
- [x] Giọng đọc từ máy chủ cho Chrome (Chrome trên Windows chỉ có giọng tiếng Anh David/Zira): `/api/tts` (`backend/cloud_voice.py`, thư viện `edge-tts`) đọc câu trả lời bằng giọng nữ HoaiMy, app web tự phát khi trình duyệt không có giọng nữ đúng tiếng; câu chào tạo sẵn khi máy chủ khởi động; dịch vụ lỗi thì chỉ hiện chữ. Test `backend/test_cloud_voice.py`, 07/12/2026.
- [x] Giọng đọc không phụ thuộc dịch vụ ngoài: thêm Piper TTS miễn phí, chạy offline trên máy chủ (giọng `vi_VN-vais1000-medium`, đủ dấu thanh, đọc dưới 1 giây; tải bằng `python backend/download_voice.py`, ~63 MB, không đưa lên git). `/api/tts` thử HoaiMy online tối đa 6 giây, lỗi thì Piper đọc ngay và nghỉ HoaiMy 5 phút; `TTS_ENGINE=piper` để chỉ dùng Piper. Hai giọng Piper tiếng Việt khác bị mất dấu thanh nên không dùng. Máy không có card đồ họa NVIDIA nên không tự huấn luyện giọng được, 07/12/2026.
- [x] Trợ lý tự làm trọn việc tìm đường có giờ khởi hành, người dùng không phải bấm gì: hiểu "lúc 3 giờ chiều", "15h30", "7 giờ kém 15 tối", "30 phút nữa", "1 tiếng rưỡi nữa", "sau 2 tiếng", "bây giờ", "at 4 pm", "in 2 hours" (cả số viết bằng chữ, gõ không dấu; phân biệt "bây giờ"/"bảy giờ"). App tự chọn giờ khởi hành rồi tự tìm đường; đi sau thì tóm tắt tuyến theo dự báo lúc đó, không hỏi dẫn đường ngay. Giờ khởi hành giới hạn 5 giờ tới (LSTM dự báo 5 giờ): máy chủ `/api/rain-route` từ chối giờ quá 5 giờ (trước là 6 ngày), ô chọn giờ trong app chỉ cho chọn trong 5 giờ; nói giờ quá xa thì trợ lý hỏi lại giờ và nhớ nơi đến, lượt sau chỉ cần nói giờ. Claude nhận giờ hiện tại và trả `depart_minutes`. Test: 21 câu giờ khởi hành + 6 câu quá 5 giờ (`backend/test_voice_corpus.py`), giới hạn 5 giờ (`backend/test_rain_routes.py`), nhóm "departure time" (`test/voice_assistant_test.dart`), 07/12/2026.
- [ ] Micro vẫn nghe theo tiếng Việt (vi-VN): nói tiếng Anh bằng giọng nói có thể bị nhận sai; gõ chữ tiếng Anh thì đúng. Nếu cần, thêm nút chọn tiếng cho micro.
- [x] Thử luồng trên Chrome thật (cho phép GPS), 07/12/2026: đổi điểm đến, dừng dẫn đường, thời tiết Huế đọc to, trạm nóng/mát nhất, chỉ số hiện tại, phát nhạc (từ chối đúng), tiếng Anh đều đạt.
- [x] Sửa lỗi thấy trên Chrome 07/12: nút bàn phím xê dịch khi nút hỏi đổi thành "Xong" làm bấm hụt tắt trợ lý (nút hỏi rộng cố định, vùng nút không tắt khi bấm hụt); câu chào lặp khi mở lại; trạm mất tín hiệu bị tô vùng đỏ trên bản đồ (giờ tô xám); lỗi SpeechRecognition start() trên web (bắt lỗi, thử lại); tìm "Landmark 81" ra địa chỉ ở Mỹ (ưu tiên Việt Nam, xếp theo gần điểm `near`).
- [x] App gửi `near` (điểm đi) khi tìm địa chỉ điểm đến. Máy chủ tìm trong Việt Nam trước, chưa khớp đủ chữ thì hỏi thêm Photon, rồi xếp theo độ khớp và khoảng cách, 08/12/2026.
- [x] Trả lời theo tiếng người dùng vừa nói: lỗi tìm đường (`problemInEnglish`), lời dẫn đường và câu chào khi mở lại. Câu tiếng Anh đọc số có dấu chấm ("30.3°C"), 08/12/2026.
- [x] Thử lại trên Chrome sau khi khởi động lại Flask (3 lần, xem docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7): Landmark 81, tab Cảnh báo và Cài đặt, từ chối GPS. Khi bị chặn GPS, "định vị tôi" và dẫn đường giờ đọc to lỗi. Tất cả đạt, 08/12/2026.
- [x] Sửa lỗi tìm đường báo "Không kết nối được máy chủ" (mục 7, lần 4 của docs_archive/BAO_CAO_KIEM_THU_LUONG.md), 08/12/2026:
  - Open-Meteo không còn xếp hàng chung một khóa.
  - Hạn tổng 55 giây cho một lần tìm đường.
  - Gửi thêm yêu cầu song song khi mạng chập chờn.
  - Tuyến dài (Vũng Tàu) tìm lại không kèm giờ khởi hành.
  - Chọn đúng "Đồng Xoài".
  - App báo "Máy chủ phản hồi quá lâu" thay vì bảo kiểm tra Wi-Fi.
- [x] Sửa lỗi nói mà trợ lý không phản hồi: micro tự tắt sau 3 giây kể từ lúc bật dù người dùng chưa kịp nói. Giờ chờ tối đa 8 giây để người dùng bắt đầu nói, nghe được chữ thì im 3 giây là xong câu (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 5), 08/12/2026.
- [x] Trò chuyện liên tục: làm lệnh xong, trợ lý thu về khung nhỏ ở giữa dưới cùng (một dòng chữ và nút X) rồi nghe tiếp, người dùng không phải bấm lại. Câu hỏi tiếp ("bắt đầu dẫn đường không?") cũng hỏi ở khung nhỏ. Bấm X thì tắt trợ lý, câu gọi nghe lại (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 6), 08/12/2026.
- [x] Trợ lý hiểu câu hỏi thời tiết khi micro nghe thiếu hoặc sai chữ ("thời Thủ Dầu Một thế nào", "thời tiếc ở Huế") và câu hỏi ngắn "Đà Lạt ra sao". Tên nơi có chữ "Thới" không còn bị cắt (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 7), 08/12/2026.
- [x] *(Đã gỡ cùng Open-Meteo, commit `f576fd6`: thời tiết nay chỉ lấy từ trạm đo.)* ~~Nguồn thời tiết dự phòng MET Norway khi Open-Meteo không phản hồi trong 13 giây.~~ Hỏi trợ lý hoặc chọn nơi thì lấy số liệu mới đúng nơi đó (không dùng số đã lưu 10 phút); câu đọc nói rõ giờ của số liệu; tải mới lỗi thì báo lỗi, không đọc số cũ (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 8), 08/12/2026.
- [x] Bỏ cách gọi "mưa phùn" (mã drizzle của mô hình) cho Việt Nam: gọi là mưa rất nhỏ / mưa nhỏ. Lượng mưa dưới 0,1 mm thì gọi là nhiều mây. Cảm biến mưa của trạm ESP32 trong vòng 3 km được ưu tiên hơn mô hình (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 9), 08/12/2026.
- [x] Đã gỡ chế độ nghe câu gọi khi ẩn app/tắt màn hình (Vosk, dịch vụ nền Android) theo yêu cầu người dùng: chỉ cần nghe khi đang mở app. Bỏ thư viện Vosk nên APK không nặng thêm 29 MB; phần Android trở về như bản đã commit (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 10 và 11), 09/12/2026.
- [x] Câu gọi trong app không còn tự thôi nghe sau 3 lỗi: lỗi thì nghe lại sau 3 s, 10 s, 30 s, 60 s. Máy chưa cho micro hoặc không có bộ nhận giọng thì nút trợ lý có chấm đỏ, Cài đặt báo lý do và có nút "Thử lại", 09/12/2026.
- [x] Trợ lý tự tắt sau 12 giây im lặng: người dùng đã nói câu đầu tiên (câu gọi "Xin chào HeatWatch"/"hey HeatWatch" cũng tính) mà sau đó 12 giây không nói gì thì trợ lý tự tắt như bấm X, câu gọi nghe lại. Trả lời xong là trợ lý nghe tiếp luôn (khung lớn và khung nhỏ); nói trong 12 giây thì đếm lại từ đầu. Bấm nút mở mà chưa nói gì, hoặc đang gõ chữ, thì không tự tắt. Câu gọi nhận thêm cách máy hay viết "hey HeatWatch" (hey heat watch, hây hít oát, hê HeatWatch, hey heat watt…), câu thường như "hey Siri", "hít thở sâu" không bật trợ lý. Thử luồng trên Chrome (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 11), 09/12/2026.
- [ ] Thử micro và câu gọi trên Chrome/Edge thật (trình duyệt thử nghiệm của Claude chặn micro).
- [x] Không ghi mã mạch "ESP32_01" cho người dùng nữa: app, website, tin cảnh báo Telegram/Zalo và trợ lý đều gọi là "Trạm 01" (trạm ảo: nay là "Trạm mô phỏng 11…18", 10/12); chữ "ESP32" đổi thành "trạm"/"trạm đo". Trạm có tên riêng thì hiện tên riêng kèm số trạm. Hỏi trợ lý "trạm 15 bao nhiêu độ" cũng được. Mã thiết bị vẫn giữ nguyên trong cơ sở dữ liệu, MQTT và ô "Mã thiết bị" ở trang quản trị (`backend/station_names.py`, `stationLabel` trong `lib/models/sensor.dart`; docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 12), 09/12/2026.
- [x] Dò lỗi app trên Chrome và sửa 5 lỗi: thẻ Môi trường ghi "Có mưa" theo mô hình trong khi trạm gần đó thấy khô (giờ theo cảm biến của trạm); thẻ ghi "đo tại trạm ESP32_13" (giờ "Trạm 13"); tiếng Anh còn nhãn UV/bụi mịn và lời khuyên tiếng Việt; chuyển tab mở tab mới ở giữa/cuối trang theo vị trí cuộn của tab cũ; danh sách trạm ghi số không nói là chỉ số nóng bức nên lệch với nhiệt độ trên ghim bản đồ (`test/environment_card_test.dart`; docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 13), 09/12/2026.
- [x] Trợ lý từ chối câu hỏi ngoài luồng (kiến thức chung, chính trị, toán, kể chuyện, văn thơ, code, dịch, nấu ăn, giá vàng/tiền ảo/chứng khoán, thể thao, chuyện tình cảm; cả tiếng Anh và gõ không dấu): nói rõ "câu này nằm ngoài phạm vi của mình" và việc mình làm được. Bộ luật chặn trước khi gửi Claude, lời dặn Claude cũng cấm trả lời kể cả khi bị nài nỉ. Câu tìm đường/thời tiết có chữ trùng ("sân bóng đá Mỹ Đình", "thủ đô Hà Nội") vẫn chạy bình thường. Thêm trả lời "chỉ số nóng bức là gì" và "nóng quá/say nắng nên làm gì". Sửa kèm 2 lỗi tìm đường: "bóng"/"chính"/"anh" bị đọc thành giờ (4g, 9h, 1h) và "Mỹ Đình" bị cắt còn "Mỹ" (docs_archive/BAO_CAO_KIEM_THU_LUONG.md mục 7, lần 14), 09/12/2026.
- [x] Nguyên tắc cho trợ lý: không làm gì chỉ vì nghe thấy tên một nơi, chưa rõ ý thì hỏi lại. Chỉ nói tên nơi ("chợ Bến Thành") hoặc hỏi chung ("Đà Lạt thế nào") → hỏi "tìm đường hay xem thời tiết"; kể dự định ("mình đi/định đi chợ Bến Thành") → hỏi có muốn tìm đường không; "mai/tối nay mình đi Vũng Tàu" → hỏi thêm giờ đi, trả lời "có" mà chưa nói giờ thì hỏi giờ, không coi là đi ngay; cảm thán ("Đà Lạt lạnh lắm", "trời nóng quá") → hỏi có muốn xem thời tiết không; kể chuyện đã qua ("hôm qua mình đi chợ Bến Thành") → không làm gì. App nhớ nơi đang hỏi, lượt sau chỉ cần nói "tìm đường", "thời tiết", "có" hay "không". Có Claude thì câu chưa rõ ý được hỏi lại luôn, Claude đoán tìm đường/thời tiết mà câu không có chữ nào nói ý đó cũng bị bỏ; lời dặn Claude có thêm nguyên tắc này. Sửa kèm: "trạm xe buýt" bị hiểu là trạm đo (mở bản đồ) (docs_archive/BAO_CAO_KIEM_THU_LUONG.md lần 15), 09/12/2026.
- [x] Tài liệu nghiệp vụ trợ lý (NGHIEP_VU_TRO_LY.md): việc được làm, khi nào hỏi lại, khi nào từ chối, bộ luật và Claude chia việc, cách thêm quy tắc. 30 câu mẫu (backend/assistant_examples.py) đưa vào lời dặn Claude làm ví dụ; test_assistant_examples.py chạy lại từng câu qua bộ luật để hai bên không lệch. Lời dặn Claude được lưu cache (gọi lại rẻ, nhanh hơn). Sửa kèm: đang dẫn đường nói "đường này ngập rồi", "phía trước kẹt xe" thì tìm lại đường (trước đây hỏi "tìm đường đến đường này ngập rồi…"), 09/12/2026.
- [x] Hoàn thiện nghiệp vụ trợ lý: hỏi nơi xuất phát trước khi tìm đường ("Bạn xuất phát từ vị trí hiện tại phải không?" → "không, từ Thủ Dầu Một"); hiểu câu phủ định, đổi ý, đổi nơi đi/nơi đến giữa chừng, "đến đó/ở đấy" (app nhớ nơi vừa nhắc, quên sau 5 phút im lặng), câu nhờ hai việc, nơi đi trùng nơi đến; thời tiết xa hơn 5 giờ nói rõ giới hạn; nói đúng chỉ số UV/không khí; so sánh hai trạm, hỏi trạm còn hoạt động, báo số đo cũ hơn 30 phút; từ chối đặt xe/mua vé/chuyển tiền. Backend kiểm tra mọi đề xuất của Claude (dẫn đường khi chưa có tuyến, trạm/số đo bịa, JSON hỏng, lỗi SDK → dùng bộ luật). 75 câu mẫu chia 17 nhóm, thêm `backend/test_assistant_business.py` (docs_archive/BAO_CAO_KIEM_THU_LUONG.md lần 17), 09/12/2026.
- [x] Đổi câu gọi trợ lý từ "Xin chào HeatWatch"/"hey HeatWatch" sang **"Xin chào trợ lý AI" / "hey trợ lý AI"** (tiếng Anh: "hey AI assistant"); nhận cả cách máy nghe viết ra (trợ lí, A.I., ây ai, chợ lý…), "trợ lý AI ơi"; câu cũ có chữ HeatWatch không còn bật trợ lý (`lib/services/wake_word.dart`, `test/wake_word_test.dart`). Sửa chữ trong Cài đặt và slide 22, 24. Flutter 237 test đạt, 09/12/2026. Thử trên Chrome (bản web build mới, micro giả thay `webkitSpeechRecognition`): câu cũ "xin chào HeatWatch", "hey trợ lý" không bật; "xin chào trợ lý AI" bật và chào; hỏi tiếp "thời tiết ở Huế" trả lời đúng; "hey trợ lý AI mở bản đồ" mở bản đồ ngay; im 12 giây tự tắt rồi gọi lại "xin chào chợ lý A.I." vẫn bật; "hey AI assistant" bật (chào bằng tiếng Việt vì micro luôn nghe vi-VN, như trước).
- [x] Đã build lại APK 09/12 (`app-release.apk`, 54,3 MB) có câu gọi mới. Máy không còn Android Studio nên đã cài Microsoft OpenJDK 17 (winget; `JAVA_HOME` = `C:\Program Files\Microsoft\jdk-17.0.21.103-hotspot`).
- [x] Bỏ hẳn UV vì cảm biến GUVA-S12SD hỏng (09/12): firmware không đọc GPIO39, bản tin không còn UV; máy chủ không lưu, không trả UV (kể cả UV Open-Meteo và khối `uv` trong chẩn đoán cũ đã lưu), cảnh báo Telegram/Zalo chỉ còn nóng bức và bụi; web bỏ cột UV ở lịch sử/CSV và ô UV trong chi tiết thiết bị; app bỏ ô UV ở thẻ Môi trường và chi tiết trạm; trạm ảo không gửi UV; trợ lý nói "HeatWatch không đo chỉ số UV" khi được hỏi. Sơ đồ chân (SVG/PNG) và hộp in 3D (.scad) đã bỏ cảm biến UV; file STL vốn không có cửa sổ UV. Test: backend 306 đạt, Flutter 237 đạt.
- [ ] Cột `uv_index` cũ vẫn còn trong bảng `sensor_logs` của MySQL (code không đọc, không ghi nữa). Xóa cột là xóa dữ liệu: người dùng quyết định.
- [ ] Nạp firmware mới lên ESP32_01 (bỏ UV). Firmware cũ vẫn gửi UV nhưng máy chủ bỏ qua.
- [ ] Thử câu gọi "Xin chào trợ lý AI"/"hey trợ lý AI" và tự tắt sau 12 giây bằng giọng thật trên điện thoại Android thật (máy Android có thể kêu "bíp" mỗi lần bắt đầu nghe).
- [ ] Build lại APK và cài thử: máy phát triển hiện không còn JDK của Android Studio (`C:\Program Files\Android\Android Studio` không còn), nên `tool/check_flutter.ps1 -Task apk` báo lỗi JAVA_HOME. Cài lại Android Studio rồi build.
- [ ] Nghe thử giọng nữ trên điện thoại thật (trình duyệt thử nghiệm và Windows của máy này không có giọng tiếng Việt nên chưa nghe được).
- [ ] Thử nút mic bằng giọng nói thật trên Chrome và trên điện thoại Android (đã thử bằng ô gõ lệnh; trình duyệt thử nghiệm của Claude không có micro).
- [ ] Đặt `ANTHROPIC_API_KEY` trong `backend/.env` nếu muốn trợ lý hiểu câu nói tự do bằng AI (người dùng tự lấy khóa).
- [ ] Trợ lý gặp nhiều nơi trùng tên (ví dụ "chợ Lớn" ở nhiều tỉnh): lệnh giọng nói đang tự lấy nơi khớp nhất, gần điểm đi nhất. Muốn trợ lý hỏi lại "Bạn muốn nói chợ Lớn ở đâu?" thì cần thêm bước chọn nơi bằng giọng nói (NGHIEP_VU_TRO_LY.md mục 7).
- [ ] Khi có khóa Claude: thử lại 75 câu mẫu và hội thoại "Sân vận động Mỹ Đình → Tìm đường → Không, từ Thủ Dầu Một" qua Claude thật (đến nay chỉ thử bộ luật và Claude giả lập).
- [ ] Kiểm tra trên Chrome thật rằng ảnh vệ tinh hiện đủ khi mở tab Bản đồ (trình duyệt thử nghiệm của Claude bị giới hạn khung hình nên chưa xác nhận được).

### Đã làm ngày 03/12/2026
- [x] Cảnh báo UV áp dụng chung cho mọi người, không còn theo tuổi.
- [x] Xóa tuổi / năm sinh.
- [x] Xóa đăng nhập, đăng ký, quên mật khẩu (OTP Gmail) của người dùng app. Chỉ giữ đăng nhập quản trị `/admin`.
- [x] **8 trạm ảo `ESP32_11`..`ESP32_18` rải lộn xộn quanh trạm thật, cách 450 m – 1,2 km** (`backend/virtual_devices.py`):
  - Đi theo vị trí GPS của trạm thật. Khi trạm thật đang bật, nhiệt độ và độ ẩm bám theo trạm thật, lệch ±0,6 °C và ±2,5 %. ~~Khi trạm thật tắt thì lấy Open-Meteo tại vị trí từng trạm, cache 10 phút.~~ Từ 11/12: trạm thật tắt thì trạm mô phỏng dừng gửi. Mưa lấy của trạm thật. Gửi bản tin giống firmware, đủ khối phần cứng.
  - ~~Hiện trên app/web như trạm thật, kể cả cảnh báo trực tiếp.~~ Từ 10–11/12: luôn ghi "Trạm mô phỏng", không vào danh sách cảnh báo, chuông, cảnh báo trực tiếp. Không gửi Telegram/Zalo và không được dùng khi huấn luyện LSTM.
  - Chạy cùng Flask khi có `VIRTUAL_DEVICES=1` (đã bật trong `backend/.env`), hoặc chạy riêng bằng `python tool/virtual_devices.py`.
  - 8 trạm `VIRTUAL_01..08` đời đầu đã được ẩn, vẫn giữ lịch sử; `--purge` xóa hẳn.
  - 12 test trong `backend/test_virtual_devices.py`; tổng cộng 108 test backend đều qua.
  - [x] Kiểm thử nghiệm thu 03/12: 28 tình huống tự động (`backend/test_virtual_acceptance.py`) và 16 kiểm tra thật đều đạt, xem [docs_archive/KIEM_THU_THIET_BI_AO.md](docs_archive/KIEM_THU_THIET_BI_AO.md). Đã sửa 6 lỗi: trạm ảo nhảy khi có nhiều trạm thật; `.env` sai làm Flask không khởi động hoặc ghi MySQL liên tục; `VIRTUAL_AROUND` là trạm ảo; chạy trùng Flask và tool bị ghi trùng (giờ dùng khóa MySQL `GET_LOCK`); MySQL tắt thì log lặp lỗi. Tổng 136 test backend đều qua.
  - [x] Claude tự nghiệm thu 05/12 phần kiểm được qua API/tool: 9 trạm, khoảng cách 435 m – 1,2 km, nhiệt lệch ≤ 0,7 °C, tool không ghi trùng, trang quản trị mặc định chọn trạm thật.
  - [ ] Người dùng tự kiểm 3 mục còn lại ở mục 6 của `docs_archive/KIEM_THU_THIET_BI_AO.md`: xem bản đồ bằng mắt, tắt ESP32 thật 2–3 phút, Telegram/Zalo.
- [x] ~~**Website đã có tìm đường**~~ *(Đã bỏ: tìm đường chỉ còn trên app Flutter; `rain_routes.js` xóa 10/12.)* (khung "Tìm đường tránh nóng/mưa" dưới bản đồ, `public.html`). Đã thử với trạm ảo: ra 2 tuyến, 100 % đoạn đường dùng nhiệt từ ESP32, giao diện tối hiển thị đúng.
- [x] **Số đo UV, mưa, bụi của ESP32 đã được dùng thật:**
  - Lưu vào `sensor_logs` qua 3 cột mới `uv_index`, `rain_detected`, `dust_ug_m3`; MySQL tự thêm cột khi khởi động.
  - Linh kiện báo lỗi (`hw.*.ok = false`) thì không lưu số đo của nó.
  - Lịch sử web, trang quản trị và file CSV có thêm cột UV, Mưa, Bụi.
  - `/api/environment` ưu tiên UV và mưa của trạm ESP32 gần nhất: trạm trong bán kính 2 km, số đo không quá 10 phút. ~~Không có trạm thì dùng Open-Meteo~~ (đã gỡ: không có trạm thì không có số), kết quả trả về ghi rõ nguồn (`esp32`/`simulated`/`none`).
  - App: chi tiết trạm có ô UV / Mưa / Bụi tại trạm. Thẻ Thời tiết ghi "UV tại trạm", "Mưa tại trạm" khi dùng số đo ESP32.
- [x] Bật bù dữ liệu thiếu cho dự báo (`FORECAST_IMPUTATION=1` trong `backend/.env`).
- [x] Nhãn trạm trên bản đồ app chỉ còn mã thiết bị và nhiệt độ. Web công khai bỏ popup cảnh báo ở góc phải.
- [x] Vùng nhiệt trên bản đồ (web và app) không còn chồng lên nhau. Bán kính mỗi vùng tối đa 450 m nhưng không quá nửa khoảng cách tới trạm gần nhất, nên mỗi chỗ chỉ mang màu của trạm gần nó nhất. Điểm đang xem thời tiết (không phải trạm) chỉ vẽ vòng nét đứt, không tô màu đè lên.
- [x] Bỏ hẳn thanh/popup cảnh báo nổi ở cả app (SnackBar "△ Cảnh báo nóng · …  Xem") và web (trang công khai lẫn trang quản trị); cảnh báo chỉ hiện trong tab/mục Cảnh báo và số trên chuông. Tiếng bíp và thông báo trình duyệt trên web (chỉ khi người dùng bật) tối đa 10 phút một lần; mức cảnh báo tăng lên thì báo ngay.
- [x] Tab Cài đặt trong app bỏ tiêu đề "Cài đặt & Tài khoản" và dòng mô tả.
- [x] Trang quản trị, mục Lịch sử & CSV: có ô chọn thiết bị. Mặc định chọn thiết bị thật (không phải trạm ảo); `/api/devices` có thêm cờ `is_virtual`.
- [x] Khôi phục tìm kiếm trạm theo tên/mã và lọc (tất cả / online / cảnh báo) trong tab Bản đồ của app. Đây là yêu cầu của đề tài, bị mất khi bỏ tab Điểm đo.
- [x] Sửa tài liệu: `README.md` (mô hình huấn luyện bằng CSV thật, mô tả tìm đường trên web, các tab app), `firmware/README.md` (sơ đồ chân GPIO32/33 cùng UV, mưa, bụi), `HUONG_DAN_CHAY.md` (dùng `app-release.apk`, thêm phần trạm ảo).
- [x] Dọn code: bỏ `_stationList` thừa, bỏ chú thích cũ về ảnh đại diện trong `admin_auth.py`, bỏ phần SMTP/APP_ADMIN trong `.env.example`.
- [x] Tạo `CLAUDE.md`: mỗi phiên làm việc đọc file này trước rồi làm tiếp.

## ❌ Chưa làm được / chưa xong

### Chức năng
- [x] Cảm biến UV của `ESP32_01` không còn báo lỗi (`hw.uv.ok = true`, kiểm tra 05/12).
- [x] Tìm ra nguyên nhân UV 1,4: chân UV luôn 142 mV, dao động 0 = mức sàn ADC (đầu vào ≈ 0 V), cảm biến không nhận tia UV. Máy chủ giờ không lưu số này và dùng UV Open-Meteo (`uv_at_adc_floor` trong `app.py`, có test); firmware mới báo UV 0 kèm `hw.uv.floor = true` (đã biên dịch thử, 27 % bộ nhớ).
- [x] ~~**Cảm biến UV không nhận tia UV**~~ Cảm biến hỏng, đã bỏ UV khỏi toàn hệ thống (09/12, xem mục bên dưới).
- [ ] **Cảm biến bụi mới dùng thông số danh định, chưa hiệu chuẩn** (05/12: Vo 0,237 V nên luôn ra 0 µg/m³, Open-Meteo báo PM2.5 25,3). Cần đo song song với máy đo chuẩn rồi chỉnh hệ số trong firmware. Cách làm có trong `firmware/README.md`.
- [x] Khi mở app (sau hộp xin quyền vị trí), app hỏi "Nhận cảnh báo qua Zalo hoặc Telegram?" một lần. Chọn kênh thì app đưa mã 6 số; người dùng gửi mã cho bot (Telegram: bấm "Mở Telegram" rồi Bắt đầu) là kết nối xong. Tab Cài đặt có thẻ "Cảnh báo qua Zalo / Telegram" để kết nối, tắt, gửi tin thử. Máy chủ gửi cảnh báo nóng bức/UV/bụi tới mọi người đã kết nối (`backend/notify_links.py`, `lib/widgets/notify_consent.dart`), 07/12/2026.
- [x] **Tạo bot và điền mã bí mật** (09/12/2026: Telegram `@heatwatch_canhbao_bot` "HeatWatch Cảnh báo", Zalo "Bot HeatWatch"; mã đã điền vào `backend/.env`, thêm `ZALO_BOT_NAME=Bot HeatWatch` để app ghi đúng tên bot cần tìm; `ZALO_BOT_LINK` để trống vì chưa có đường dẫn mở chat riêng kiểm chứng được). Ghi chú cũ: bot Telegram bằng @BotFather → `TELEGRAM_BOT_TOKEN`; Zalo Bot ở https://bot.zaloplatforms.com → `ZALO_BOT_TOKEN`, thêm `ZALO_BOT_LINK` (đường dẫn mở chat với bot) nếu có. Điền vào `backend/.env` rồi khởi động lại Flask. Chưa có mã thì app không hỏi. Kiểm tra mã bằng `python tool/check_notify_bots.py` (gọi getMe, không in mã; thêm `--kenh telegram --gui <chat_id>` để gửi tin thử). 09/12: đã đối chiếu phần Zalo với tài liệu bot.zaloplatforms.com (getMe, getUpdates trả một object, lỗi 408, sendMessage ≤ 2000 ký tự): khớp; lưu ý getUpdates không chạy khi bot đã đặt webhook.
- [x] Thử kết nối thật trên máy tính 09/12: gửi mã 6 số cho cả 2 bot → bot trả lời "Đã kết nối HeatWatch"; `/api/notify/test` gửi tin thử tới Telegram và Zalo đều nhận được. Telegram và Zalo của chủ máy đang liên kết sẵn (gửi "dừng" để ngừng).
- [ ] Kết nối từ app trên điện thoại và chờ một cảnh báo thật (HI ≥ 41 °C theo thang NOAA, hoặc hạ `ALERT_HEAT_INDEX` khi demo; bụi chưa hiệu chuẩn nên không gửi cảnh báo bụi). Phần Zalo viết theo tài liệu API Zalo Bot (getUpdates trả từng tin, lỗi 408 = chưa có tin) nhưng chưa thử với bot thật.
- [ ] **Mô hình LSTM mới ở mức khá (R² 0,61).** Cần thêm dữ liệu đo thật rồi huấn luyện lại.
- [x] Đã đặt lịch Windows **HeatWatch Auto Finetune** (Chủ nhật 21:00, chạy bù khi máy bật lại) qua `tool/auto_finetune_task.cmd`; nhật ký `backend/ml/auto_finetune.log`. Thêm chốt: chỉ thay mô hình khi RMSE mới thấp hơn (đã thử: mô hình kém hơn bị bỏ, mô hình cũ giữ nguyên); thiếu dữ liệu thì bỏ qua êm.
- [ ] **ESP32 chưa có đoạn dữ liệu liên tục đủ 17 giờ** trong MySQL (4.657 bản ghi từ 29/10 nhưng bị gián đoạn), nên chưa huấn luyện lại bằng dữ liệu thật được. Cần để trạm chạy liên tục.
- [x] App Android có **Thông báo khi đóng app** (`lib/services/background_alerts.dart`, workmanager + flutter_local_notifications): 15 phút/lần, gộp cảnh báo trạm thật trong 20 phút, tối đa 1 lần/giờ trừ khi mức tăng; công tắc trong tab Cài đặt. Địa chỉ máy chủ giờ được lưu trên máy. 6 test mới.
- [ ] Người dùng thử thông báo nền trên điện thoại thật (cài APK mới, cho phép thông báo, đóng app, chờ ≤ 15 phút khi trạm thật nóng ≥ 32 °C).
- [ ] **Mới có 1 thiết bị thật (`ESP32_01`).** `DEVICE_ID` và `MQTT_CLIENT_ID` đang viết cứng trong firmware.
- [ ] **Chưa build iOS** (cần máy Mac có Xcode).

### Trợ lý AI và app: lỗi thấy khi thử luồng 07/12 (đã sửa cùng ngày)
Chi tiết trong [docs_archive/BAO_CAO_KIEM_THU_LUONG.md](docs_archive/BAO_CAO_KIEM_THU_LUONG.md). Thử 108 câu nói mới: trước sai 16, sau khi sửa đúng 108/108.
- [x] Câu nói giờ trước, nơi đến sau ("4 giờ chiều nay đi chợ Bến Thành", "hai tiếng nữa đi chợ Lớn"…), "2 rưỡi chiều" không có chữ "giờ".
- [x] Cách nói mới: "dẫn/đưa/chở mình đến …", "how do I get to …", "leave for …", "heading for …", "đổi sang đến …".
- [x] "is it hot in Da Nang" lấy đúng "Da Nang".
- [x] Hỏi trạm trả lời luôn: nóng nhất, mát nhất, chỉ số nóng bức hiện tại (trạm gần nhất, kèm mức an toàn/cảnh báo/nguy hiểm; app gửi thêm khoảng cách tới trạm).
- [x] "tuyến này dài bao nhiêu"; từ chối nghe nhạc ("phát nhạc", "play some music") đúng ngôn ngữ người nói.
- [x] Không lấy được GPS: trợ lý hỏi "Bạn đang ở đâu?", nhớ nơi đến và giờ đi, người dùng nói tên nơi là tìm đường tiếp (`awaiting = "origin"`).
- [x] Open-Meteo chậm: máy chủ thử lại một lần khi quá giờ (`HTTP_ATTEMPTS`), app chờ tới 30 giây. *(Open-Meteo đã gỡ; cơ chế thử lại vẫn dùng cho Valhalla/tìm địa chỉ.)*
- [x] Đổi nơi xem thời tiết thì bỏ ngay số liệu môi trường của nơi cũ.
- [x] Thẻ "HIỆN TẠI" chỉ dùng số trạm đang kết nối; trạm mất kết nối thì ~~dùng Open-Meteo~~ dùng số của máy chủ (trạm trong 3 km), chỉ còn số cũ thì ghi "Số đo cũ" kèm ngày giờ.
- [x] Lệnh "thời tiết ở …" đọc luôn nhiệt độ, độ ẩm, chỉ số nóng bức, mưa tại trạm (11/12: không còn "khả năng mưa") và lời khuyên.
- [x] Chừa chỗ dưới trang cho nút trợ lý nổi, không che thẻ tuyến đường.
- [ ] Thử lại các luồng trên trên Chrome thật (lúc sửa xong, tiện ích Claude in Chrome chưa kết nối). Thử cả micro và câu gọi "Xin chào trợ lý AI".

### Hồ sơ bảo vệ đồ án (`bao_ve_do_an/`)
- [x] Số liệu đánh giá tính lại trên đúng tập test Phú Hòa (`cong_cu/danh_gia_lai.py` → `ket_qua_danh_gia.json`), khớp bảng trong đề bài; biểu đồ matplotlib (`bieu_do/`), công thức (`cong_thuc/`), ảnh chụp thật Web/Admin/App (`anh/`).
- [x] `Bao_Cao_Bao_Ve_Do_An.pptx` 29 slide (có ghi chú lời nói từng slide), dựng bằng `cong_cu/tao_slide.js`; đã xuất PDF và ảnh từng slide (`xem_truoc_slide/`), kiểm tra tràn chữ bằng PowerPoint (`cong_cu/kiem_tra_tran_chu.ps1`: 0 lỗi), 09/12/2026.
- [x] Soát lại 29 slide với mã nguồn ngày 15/12/2026 và sửa thẳng trong PPTX (bản chỉnh tay lúc 06:35 không có trong `tao_slide.js`, nên **không chạy lại `tao_slide.js`** kẻo mất chỉnh sửa): số bản ghi MySQL (140.019 / ESP32_01 24.366, 94 giờ, dài nhất 35 giờ liên tục, 21/152 cửa sổ), số test (419 backend / 19 bộ, 274 Flutter + 2 bỏ qua, tổng 693), 82 câu mẫu trợ lý (đánh giá 12/12 có 78), ghi chú lời nói bỏ Zalo, tài khoản bằng email, MySQL 7 bảng. Kiểm tra tràn chữ 0 lỗi, đã xuất lại PDF và ảnh `xem_truoc_slide/`.
- [x] **Test đang hỏng (15/12):** backend 36/419 (chủ yếu `test_notify_links`, `test_accounts` luồng mã OTP Telegram, 3 test `ensure_schema` trong `test_app`, `test_support`; 2 test do `backend/.env` đặt `DUST_CALIBRATED=1`), Flutter 5/276 (`notify_test.dart` 4, `voice_assistant_test.dart` 1). Slide 26 chỉ ghi số test, chưa ghi "đạt": sửa xong test trước khi bảo vệ. → Đã hết (17/12/2026): backend 432/432 đạt (thêm `test_support`, `test_app_updates`, `test_live_transcription` vào lệnh test trong CLAUDE.md), Flutter 285 đạt, 2 bỏ qua.
- [ ] `backend/.env` đặt `DUST_CALIBRATED=1` trong khi slide 8, 9, 25, 28 nói cảm biến bụi chưa hiệu chuẩn, không gửi cảnh báo bụi: người dùng chọn đổi `.env` về 0 hay sửa slide.
- [ ] Slide 26/28 ghi "đã nạp firmware NOAA, cài APK lên máy Xiaomi" (chỉnh tay): người dùng xác nhận, vì các mục build/cài APK ở trên vẫn ghi chưa làm.
- [ ] `Loi_Thuyet_Trinh_Bao_Ve_Do_An.docx`: lời thuyết trình đủ 29 slide.
- [ ] `Cau_Hoi_Phan_Bien_Bao_Ve.docx`: ít nhất 45 câu hỏi phản biện kèm đáp án.
- [ ] `Phan_Tich_Ket_Qua_LSTM.md`: phân tích Pre-train / Fine-tune / Persistence theo từng mốc.

### Bảo mật và triển khai
- [x] Code đã hỗ trợ broker có tài khoản: `MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_TLS`, `MQTT_CA_CERTS` trong `backend/.env`; `MQTT_USER`, `MQTT_PASS` trong firmware.
- [ ] **Vẫn dùng broker công cộng không mật khẩu** (`broker.emqx.io`). Người dùng chọn broker riêng (vd. EMQX Cloud/HiveMQ Cloud hoặc Mosquitto trên máy chủ), điền tài khoản vào `.env` và firmware.
- [ ] **Chưa có HTTPS;** `SESSION_COOKIE_SECURE` chưa bật.
- [ ] **Chưa triển khai lên máy chủ thật;** đang chạy `python backend/app.py` trên máy cá nhân.

### Việc dang dở trên máy
- [x] Đã commit các thay đổi ngày 03/12/2026 (`f95674b`).
- [x] **Khởi động lại Flask** (cổng 5000, đã chạy lại 10:27 ngày 05/12; 8 trạm ảo đang gửi) để chạy code backend mới: cột UV/mưa/bụi, tìm đường trên web, bù dữ liệu dự báo, trạm ảo chạy cùng máy chủ.
- [x] Đã build lại APK 05/12 (`build/app/outputs/flutter-apk/app-release.apk`, 53,4 MB): có tìm kiếm trạm, ô UV/mưa/bụi tại trạm, chọn trạm ở tab Thời tiết, thẻ Kết nối máy chủ, thông báo khi đóng app. Đã đặt `kotlin.incremental=false` vì build qua ổ ảo bị lỗi Kotlin.
- [x] Đã build lại APK 07/12 (`app-release.apk`, 54,4 MB): có dẫn đường từng bước, dẫn đường chạy nền, hỏi nhận cảnh báo Zalo/Telegram.
- [ ] Cài APK mới lên điện thoại.
- [x] Sửa lỗi `flutter test` bị crash: cache `.dart_tool/hooks_runner/objective_c` còn ghi ổ `W:\` cũ. Đã chuyển cache ra chỗ khác; test chạy lại được qua `tool/check_flutter.ps1`.
- [x] ~~16/49 test Flutter đang hỏng từ trước~~ Đã sửa: 05/12 chạy 50 đạt, 2 bỏ qua; `flutter analyze` sạch. Ghi chú cũ: (bản commit `f95674b` cũng hỏng đúng 16 test này). Test được viết theo giao diện cũ nên tìm chữ, nút hoặc thứ tự gọi API không còn nữa. Cần sửa lại test theo giao diện hiện tại. Các file: `test/widget_test.dart`, `theme_l10n_test.dart`, `weather_widget_test.dart`.
- [ ] Bảng `app_users`, `app_sessions` và cột `birth_year` vẫn còn trong MySQL dù code không dùng nữa. Phải hỏi người dùng trước khi xóa.
- [ ] Biến `APP_ADMIN_*` trong `backend/.env` không còn dùng, có thể xóa (người dùng tự xóa). **Giữ `SMTP_*`**: từ 14/12 dùng để gửi email xác minh và đặt lại mật khẩu (`backend/accounts.py`).
- [x] Đã commit các thay đổi ngày 05/12/2026 (`643e1ed`).

### Trợ lý dùng Gemini (12/12/2026, chưa commit)
- [x] Trợ lý dùng **Gemini** (gói miễn phí) làm mô hình mặc định khi có `GEMINI_API_KEY`; Claude giữ làm lựa chọn; không khóa thì bộ luật. Cùng lời dặn, câu mẫu, schema và `_enforce`: nghiệp vụ, quyền hạn y nguyên; không gửi dữ liệu tài khoản. 11 test mới (`backend/test_gemini_assistant.py`).
- [x] `tool/eval_assistant.py` đo tỉ lệ đúng trên 284 câu; bộ luật riêng 284/284.
- [x] Đã điền đúng `GEMINI_API_KEY` vào `backend/.env` (sửa dòng bị dán nhầm 441 ký tự), chạy toàn bộ **410/410 test backend PASS** (có `piper-tts`, không gọi mạng thật) và chạy đánh giá thật `python tool/eval_assistant.py --model gemini-3.5-flash-lite`: **253/284 = 89,1 %** đúng (**78/78 = 100 %** trên toàn bộ câu mẫu nghiệp vụ; 31/33 giờ khởi hành; 6/6 quá 5 giờ; 136/165 câu tự do; 249 câu do Gemini trả lời, 35 câu do bộ luật, 8 lần 429 tự chờ thử lại, 0 lỗi khác).
- [x] Đã cập nhật lại toàn bộ 29 slide `bao_ve_do_an/Bao_Cao_Bao_Ve_Do_An.pptx` (+ PDF & ảnh xem trước) khớp với code mới (Gemini API, bỏ Open-Meteo/tránh mưa, thang 5 mức NOAA, tài khoản SĐT Telegram/Zalo, 410+272 test).
- [x] **Kiểm thử trực tiếp trên Chrome (`http://localhost:8080`) & vá triệt để 9 lỗi ẩn của trợ lý Gemini (12/12/2026):**
  - Chặn chuỗi mã hóa HTML entity rác từ Gemini (`&#...;` / `\ufffd`) và bổ sung quy tắc UTF-8 thuần; sửa từ chối nhầm lệnh Cài đặt (`"đổi sang giao diện sáng"`, `"đổi địa chỉ máy chủ"`), chống nhảy sang tiếng Anh khi gõ thiếu ký tự đầu tiếng Việt, xóa slot thừa khi nơi đi trùng nơi đến, bỏ qua gọi Gemini cho chuỗi chỉ ký hiệu/emoji (`"..."`, `"🔥🔥🔥"`). (`backend/voice_assistant.py`, `backend/assistant_examples.py`, 5 test mới trong `backend/test_gemini_assistant.py` → **415/415 test backend PASS**).
  - Khóa `maxLength: 300` ô nhập lệnh và gỡ câu lỗi khỏi `context.history`; dịch chuẩn thông báo thiếu trạm đo sang tiếng Anh (`problemInEnglish`); xóa `awaiting: "confirm_nav"` khi bấm `"Xóa tuyến"`; ưu tiên `/api/tts` cho cả tiếng Việt & tiếng Anh trên Web (hết lỗi `SpeechSynthesisErrorEvent` và hết lặp TTS khi mở banner lúc đang nói); bỏ chữ lặp `"Trạm Trạm 01"` và đồng bộ làm tròn phút ETA tuyến đường. (`lib/models/assistant.dart`, `lib/l10n/app_strings.dart`, `lib/widgets/voice_assistant.dart`, `lib/screens/dashboard_screen.dart`, `lib/services/voice_io.dart`, `lib/widgets/rain_route_panel.dart`, 5 test mới trong `test/voice_assistant_test.dart` → **277/277 test Flutter PASS**, `flutter analyze` sạch, build lại `build/web` và kiểm chứng lại trên Chrome đạt **9/9 PASS**).
- [ ] Build lại APK Android nếu muốn đưa các bản vá trợ lý mới nhất lên điện thoại; chạy thêm `--model gemini-3.8-flash` nếu muốn so sánh và chụp lại ảnh màn hình App/Web mới (thay các ảnh cũ 09/12 còn dòng Open-Meteo trong slide).

## Thứ tự ưu tiên đề xuất
0. (11/12) Xem lại thay đổi Nhóm 1 + Nhóm 2 rồi commit; khởi động lại Flask, Ctrl+F5; nạp firmware mới (thang NOAA); build lại APK.
1. Khởi động lại Flask để chạy code mới (bỏ UV mức sàn, hỗ trợ tài khoản MQTT).
2. Commit các thay đổi ngày 05/12 (trưa).
3. Cài APK mới lên điện thoại, cho phép thông báo, thử thông báo khi đóng app.
4. Nạp firmware mới (đã bỏ cảm biến UV) lên ESP32; khởi động lại Flask.
5. Tự kiểm 3 mục nghiệm thu trạm ảo còn lại; điền mã Telegram/Zalo (người dùng tự điền).
6. Để ESP32 chạy liên tục để có dữ liệu huấn luyện lại LSTM; hiệu chuẩn cảm biến bụi bằng máy đo chuẩn.
7. Bảo mật và triển khai: chọn broker MQTT riêng có mật khẩu, HTTPS, máy chủ thật.
8. Hồ sơ bảo vệ: viết lời thuyết trình (.docx), bộ câu hỏi phản biện (.docx), báo cáo phân tích LSTM (.md).
