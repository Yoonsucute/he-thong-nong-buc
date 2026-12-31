# PROJECT HANDOFF — HeatWatch

Ngày lập: 10/12/2026. Người lập: Claude, sau khi đối chiếu toàn bộ 32 tệp `.md` với mã nguồn, MySQL và các tệp dữ liệu trong workspace.

- Nhánh `tro-ly-giong-noi`. Giai đoạn 1 là commit `9d9c30b`; Giai đoạn 2 là commit `1d20e0b`. Nhóm 1 (A1–A6) và Nhóm 2 (B–E) xong ngày 11/12/2026, **chưa commit** (chờ người dùng xem).
- Các tệp Neon tạo trong `backend/ml/` và thư mục `bao_ve_do_an/` **chưa được theo dõi trong git**.

Từ nay, file này là tài liệu bàn giao chung. Những gì ghi ở đây đã được kiểm tra với code. Nếu một tài liệu cũ nói khác, hãy theo file này.

---

## Mục 1 — Tổng quan và trạng thái thực tế

### 1.1. Kiến trúc

```
ESP32 + SHT31 (+ GPS ATGM336H, cảm biến mưa, bụi GP2Y1010) ── 4G A7680C ──► MQTT broker.emqx.io:1883
        topic iot/heatindex/tien01/data (broker công khai, không xác thực)
                                                              │
                                     Flask backend (backend/app.py, server phát triển) ◄── paho-mqtt
                                     ├─ MySQL Laragon :3307, database iot_db (sensor_logs, devices, …)
                                     ├─ LSTM v1 (backend/ml/heat_index_lstm.keras + scaler.pkl)
                                     ├─ REST + SSE: /api/sensor/*, /api/environment, /api/weather, /api/model/*, /api/assistant, /api/tts, /api/notify/*
                                     ├─ Tìm đường tránh nóng (rain_routes.py + route_heat.py, Valhalla)
                                     ├─ Cảnh báo Telegram/Zalo (alerts_notifier.py, notify_links.py)
                                     └─ 8 trạm mô phỏng ESP32_11..18 (virtual_devices.py)
                    Website: templates/public.html (/) và templates/index.html (/admin)  ·  App Flutter: lib/
```

### 1.2. Tính năng chạy được, đã kiểm chứng bằng test tự động

Kết quả test ngày 12/12/2026 (sau tính năng tài khoản, chưa commit):
- Backend: 399 test đều đạt (11/12: 355; 10/12: 316).
- Flutter: 271 test đạt, 2 test bỏ qua (11/12: 260). `flutter analyze` không báo lỗi.

Các tính năng:
- **Nhận dữ liệu qua MQTT và lưu vào MySQL.** Tọa độ lấy từ GPS, LBS hoặc vị trí cuối cùng đã biết. Trạm mới tự đăng ký vào bảng thiết bị.
- **Website công khai và trang admin.**
  - Bản đồ trạm, vùng nhiệt, xem lịch sử và xuất CSV.
  - Trang admin cần đăng nhập và token CSRF. Khi xóa trạm, dữ liệu chỉ được **lưu trữ** (archive), không bị xóa khỏi MySQL.
- **App Flutter** có 4 tab ở thanh dưới: **Thời tiết** (có dự báo 5 mốc +1h đến +5h), **Bản đồ** (có **tìm đường tránh nóng** và dẫn đường xe máy, tối đa 3 tuyến), **Cảnh báo**, **Cài đặt**. Phần dẫn đường theo GPS **chỉ có trên app**. *(Đã sửa theo C3 của Neon.)*
- **Dự báo LSTM** nhận 12 giờ chỉ số nóng bức (trung bình theo giờ, phải liên tục, không bù giờ thiếu) và trả về 5 giờ tiếp theo.
  - Biến `FORECAST_IMPUTATION=1` cho phép nội suy khoảng trống không quá 2 giờ; mặc định tắt.
  - Dữ liệu đã cũ hơn 2 giờ thì không dự báo.
- **Thang mức nóng bức NOAA / National Weather Service**, một chỗ duy nhất `backend/heat_levels.py`, dùng chung cho máy chủ, web (`window.HEATWATCH_SCALE`), app (`kHeatLevelThresholds`, có test đối chiếu), trợ lý, Telegram/Zalo và firmware: dưới 27 °C An toàn; 27–32 Thận trọng; 32–41 Rất thận trọng; 41–54 Nguy hiểm; từ 54 Cực kỳ nguy hiểm. Tab Cảnh báo, chuông, thông báo nền tính từ 32 °C.
- **Tài khoản người dùng (12/12)**: chỉ cần cho việc nhận cảnh báo Telegram/Zalo; mọi chức năng khác dùng không cần đăng nhập. Số điện thoại + mật khẩu, token Bearer 30 ngày, kết nối gắn với tài khoản, quên mật khẩu qua mã từ bot hoặc admin đặt mật khẩu tạm, mục **Người dùng** trên `/admin`. Chi tiết ở 2.10.
- **Cảnh báo Telegram/Zalo** gửi tới mọi tài khoản đã kết nối khi chỉ số nóng bức từ **41 °C** (đổi bằng `ALERT_HEAT_INDEX` trong `.env`); tin ghi tên trạm, khu vực (tọa độ + Google Maps), giờ đo và nguồn thang. Cảnh báo theo bụi chỉ hoạt động khi bật `DUST_CALIBRATED=1`, mặc định là tắt.
- **Tìm đường tránh nóng**: xếp hạng tuyến chỉ theo chỉ số nóng bức (đã bỏ trọng số mưa 40 %). HeatWatch **không dự báo mưa**; cảm biến mưa chỉ dùng để thông báo khi một trạm **thật** trong 2 km quanh tuyến đang ghi nhận mưa (kèm giờ đo). Tuyến chưa xếp hạng thì app nói rõ lý do và tỉ lệ thời gian đi có số liệu.
- **Thời tiết** chỉ lấy từ trạm trong 3 km (app và máy chủ cùng bán kính), ưu tiên trạm thật; không có trạm thì trợ lý nói "Chưa có trạm đo gần <nơi>". Ô mưa là "Mưa tại trạm" (Có mưa / Không mưa), không có "khả năng mưa".
- **Trợ lý giọng nói tiếng Việt/Anh** theo quy tắc trong `NGHIEP_VU_TRO_LY.md`, giới hạn 20 câu/phút. Phần Claude cloud chưa có khóa API nên chưa chạy thử thật.
- **Trạm mô phỏng** luôn được gắn nhãn "Trạm mô phỏng NN" / "MÔ PHỎNG" trên web, app, bản đồ, dự báo và lời trợ lý (từ Giai đoạn 1). Từ 11/12: **dừng gửi khi trạm thật tắt** (không còn Open-Meteo hay hằng số 31 °C/70 %); không vào danh sách cảnh báo, chuông, cảnh báo trực tiếp (SSE web bỏ qua trừ khi đang xem đúng trạm đó), Telegram/Zalo, thông báo mưa trên tuyến; thời tiết và nguồn nhiệt trên tuyến dùng trạm mô phỏng thì gắn `simulated` và ghi rõ.

**Những gì chưa kiểm chứng trên phần cứng hoặc điện thoại thật:** micro và câu gọi trợ lý, dẫn đường GPS, thông báo nền, nạp firmware mới. Chưa có buổi thử nào được ghi nhận, nên không được ghi là "đã kiểm thử".

### 1.3. Dữ liệu và mô hình — trạng thái đã làm sạch

| Thành phần | Sự thật đã kiểm tra |
|---|---|
| Mô hình đang chạy | **LSTM v1** (`backend/ml/heat_index_lstm.keras`), dự báo một biến `heat_index`, nhận 12 giờ và trả về 5 giờ. Không có code nào nạp v2. |
| Huấn luyện nền v1 | 279.660 giờ (220.867 mẫu train / 55.217 mẫu test), `source: csv`. Theo tài liệu, dữ liệu do giảng viên hướng dẫn cung cấp. **Trong repo không có tệp gốc và không rõ khoảng thời gian.** |
| Fine-tune v1 | `backend/ml/phu_hoa_tdm_45d.csv` (1.080 giờ, 16/10 → 30/11/2026) do `fetch_local_sensor_csv.py` tạo, gồm **số liệu Open-Meteo cộng dao động AR(1) mô phỏng**, chỉ được gắn nhãn `ESP32_01`. Đây **không phải số đo cảm biến thật**. |
| Chỉ số trong `evaluation_metrics.json` | MAE tổng 5 giờ 1,90 °C, R² 0,61 (213 mẫu test). Đây là kết quả trên **dữ liệu mô phỏng**, chưa kiểm chứng trên cảm biến thật. |
| LSTM v2 (Neon) | `backend/ml/v2_era5_land/`, huấn luyện trên ERA5-Land 2022 → 05/12/2026 (tải qua Open-Meteo Archive, chỉ dùng ngoại tuyến). Chỉ để nghiên cứu, **không dùng trong hệ thống đang chạy**. |
| Dữ liệu thật ESP32_01 | MySQL có 5.962 bản ghi (29/10 → 09/12/2026), tương ứng 41 giờ, chia thành 12 đoạn, **đoạn liên tục dài nhất 6 giờ**. Không có đoạn 17 giờ nào, nên **chưa có kết quả đánh giá nào trên dữ liệu thật**. Trạm ngừng gửi từ 16:00 ngày 09/12. |
| Mức cần có | Dự báo cần 12 giờ liên tục tính đến hiện tại. Đánh giá cần 152 cửa sổ 17 giờ, khoảng 7 ngày liên tục. Theo dõi tiến độ trên thẻ "Dữ liệu trạm thật" ở trang admin, mục Dự báo. |
| Open-Meteo | Đã gỡ khỏi phần bù dữ liệu, tìm đường, `/api/weather` và `/api/environment` (commit `f576fd6`). **Vẫn còn dùng** trong `backend/virtual_devices.py` để sinh số liệu trạm mô phỏng, và trong các script ngoại tuyến `fetch_local_sensor_csv.py`, `fetch_historical_era5_noaa.py`. |
| Cảm biến bụi | GP2Y1010 chưa hiệu chuẩn, nên chỉ hiển thị "Bụi (ước tính) · chưa hiệu chuẩn", không dùng để kết luận chất lượng không khí và không gửi cảnh báo. |
| Cảm biến UV | Đã hỏng và đã gỡ khỏi toàn bộ hệ thống (GPIO39 để trống). |

---

## Mục 2 — Phần việc Claude đã làm

### 2.1. Tiếp nhận và đánh giá (không sửa code)
- Đọc 10 tài liệu bàn giao của Neon và toàn bộ mã nguồn, đối chiếu với MySQL.
- Ghi các chỗ sai vào `../ban_giao_heatwatch/docs/DINH_CHINH_TAI_LIEU_BAN_GIAO.md`. Tôi không sửa 10 tệp gốc.

### 2.2. Giai đoạn 1 — commit `9d9c30b` (27 tệp)
- **Trạm mô phỏng có nhãn rõ ràng:**
  - Máy chủ: `backend/station_names.py` (`is_simulated`, `station_label`, `display_name`).
  - Trợ lý: `backend/voice_assistant.py` đọc "trạm mô phỏng NN", gửi cờ `mo_phong` cho Claude và thêm quy tắc vào câu lệnh hệ thống.
  - Web: `backend/static/dashboard.js`, `public.css`, `admin.css`, `templates/public.html`, `templates/index.html` (huy hiệu, ghim rỗng, vùng nhiệt nét đứt, chú thích, ghi chú dưới dự báo).
  - App: `lib/models/sensor.dart`, `lib/l10n/app_strings.dart`, `lib/widgets/dashboard_widgets.dart` (`SimulatedBadge`, `SimulatedNote`), `lib/widgets/station_map.dart`, `lib/screens/dashboard_screen.dart`, `lib/screens/station_detail_screen.dart`, `lib/widgets/weather_panel.dart`.
- **Bụi chưa hiệu chuẩn:** `backend/alerts_notifier.py` (`dust_calibrated`, `UNCALIBRATED_DUST`), `backend/weather.py` và `backend/app.py` thêm trường `dust_calibrated`, `backend/.env.example` thêm `DUST_CALIBRATED=0`. Web và app hiển thị "chỉ tham khảo".
- **Dự báo mặc định chọn trạm thật:** `backend/app.py`. Khi gọi `/api/sensor/forecast` không kèm `device_id`, API ưu tiên trạm thật và trả thêm trường `simulated`. Tab Thời tiết trên app cũng mặc định chọn trạm thật.
- **Tài liệu:**
  - `README.md` ghi đúng nguồn dữ liệu fine-tune và có thêm bảng "Dữ liệu thật và dữ liệu mô phỏng".
  - `NGHIEP_VU_TRO_LY.md` đổi cách gọi thành "trạm mô phỏng NN".
  - `TIEN_DO_DU_AN.md` được cập nhật.
- **Test:**
  - Backend: `test_station_names.py`, `test_app.py`, `test_weather.py`, `test_voice_corpus.py`.
  - Flutter: `test/station_label_test.dart`, `test/environment_card_test.dart`.

### 2.3. Giai đoạn 2 — commit `1d20e0b`
- **Tệp mới:**
  - `backend/ml/real_data.py`: đếm các đoạn giờ liên tục theo đúng cách gom giờ của chức năng dự báo, loại trạm mô phỏng.
  - `backend/ml/evaluate_real_station.py`: chấm LSTM trên số đo thật, so với cách đoán "giữ nguyên giá trị giờ trước" (persistence). Script chỉ đọc MySQL, dùng được cho cả v1 lẫn v2 qua tham số `--model` và `--scaler`. Chưa có đoạn 17 giờ liên tục thì script trả mã 2 và không đưa ra con số; dưới 152 cửa sổ thì kết quả ghi "SƠ BỘ".
  - `backend/test_real_data.py`: 16 test.
- **Tệp sửa:**
  - `backend/app.py`: thêm API `GET /api/model/real-data-status`. Đây là **API công khai, chỉ đọc**, giống `/api/model/metrics`: chỉ trả số giờ và mã trạm, không có tọa độ hay bí mật. *(Ghi rõ theo C2.)*
  - `templates/index.html`, `static/dashboard.js`, `static/admin.css`: thẻ "Dữ liệu trạm thật"; bảng chỉ số LSTM ghi rõ khi không đo trên trạm thật.
  - `templates/public.html`: tăng phiên bản tệp tĩnh lên `ui-v32`.
  - `README.md`, `TIEN_DO_DU_AN.md`, `CLAUDE.md` (lệnh test thêm `backend.test_real_data`).
- Đã chạy script trên MySQL thật: kết quả "chưa đủ dữ liệu" (41 giờ, dài nhất 6 giờ).
- **T17 (C1):** `evaluate_real_station.py` nạp `backend/.env` (`load_env_file()`) trước khi kết nối MySQL; thêm 1 test (17 test trong `backend.test_real_data`). Không sửa `train_model.py`, vì tệp này nằm trong danh sách "không ai sửa".

### 2.4. Dọn tài liệu (T16, phần thuộc phạm vi Claude) — 10/12/2026
- Lưu trữ bằng `git mv` (vẫn giữ lịch sử) vào `docs_archive/`: `BAO_CAO_TINH_TRANG.md`, `BAO_CAO_KIEM_THU_LUONG.md`, `KIEM_THU_THIET_BI_AO.md`. Đã sửa các liên kết tới chúng trong `TIEN_DO_DU_AN.md`, `HUONG_DAN_CHAY.md`, và docstring của `backend/test_virtual_acceptance.py`, `backend/test_voice_corpus.py`.
- Chuyển `../TONG_KET_KIEM_TRA_CODE_VA_TEST_THIET_BI.md` (ngoài repo) vào `../docs_archive/`.
- `README.md`: thêm dòng dẫn tới `PROJECT_HANDOFF.md` ở đầu; sửa đoạn LSTM v2 ở cuối (do Neon viết, xem C4) để ghi `phu_hoa_tdm_45d.csv` là dữ liệu mô phỏng (N1) và nêu giới hạn N4.
- `HUONG_DAN_CHAY.md` dòng 43–44: giữ nguyên ngày 10/12 vì khi đó đúng với code. **Đã sửa 11/12** sau khi trạm mô phỏng bỏ Open-Meteo (xem 2.6).
- **Không động vào** `../ban_giao_heatwatch/` (phạm vi Neon). Việc xóa 4 bản sao trùng và lưu trữ 11 tệp bàn giao cũ là **T5 của Neon**.

### 2.5. Nhóm 1 — sửa lỗi chương trình (10–11/12/2026, chưa commit)
Mỗi lỗi có test tái hiện viết trước (FAIL) rồi mới sửa.
- **A1** `backend/voice_assistant.py` (`_clock_minutes`): "sáng/trưa/chiều/tối/đêm" sau "giờ" không còn bị bỏ qua ("lúc 7 giờ sáng" lúc 14:00 → hỏi lại giờ); thêm "7h sáng", "3 giờ rưỡi chiều", "7 giờ kém 15 tối", gõ không dấu, "at 7 am". Test: `backend/test_voice_corpus.py`.
- **A2** "tìm đường đến chợ Lớn ngày mai / sáng mai" không giờ → báo chỉ dự báo 5 giờ tới, hỏi giờ đi, giữ nơi đến.
- **A3** `lib/screens/dashboard_screen.dart`: chuông chỉ đếm trạm thật đang nóng (≥ Rất thận trọng).
- **A4** `backend/app.py` `/api/alerts`: mặc định bỏ trạm mô phỏng (`include_simulated=1`), gộp bản tin liên tiếp thành đợt (bắt đầu, kết thúc, cao nhất); tab Cảnh báo app và web hiển thị theo đợt.
- **A5** `backend/app.py`: nhãn mô hình ghi "tinh chỉnh trên dữ liệu mô phỏng… chưa kiểm chứng trên cảm biến thật".
- **A6** `backend/.env.example` (`FORECAST_IMPUTATION=0`, bỏ `OPEN_METEO_*`); xóa `backend/static/rain_routes.js`; `lib/services/api_service.dart` bỏ `fresh`, đổi `openMeteoTimeout` → `weatherTimeout`; dọn chú thích Open-Meteo trong `lib/`.

### 2.6. Nhóm 2 — nghiệp vụ (11/12/2026, chưa commit)
Theo trả lời Q1–Q4 của người dùng.
- **B / Q1 — tìm đường tránh nóng:** `backend/rain_routes.py` (bỏ `weather_at`/`weather_times`, các trường xác suất mưa, `rain_score`; thêm `rain_notices`; lời giải thích chỉ theo nóng bức; cảnh báo "chưa xếp hạng" kèm tỉ lệ), `backend/route_heat.py` (`rain_notices`, nguồn `simulated`), `lib/models/rain_route.dart`, `lib/widgets/rain_route_panel.dart`, `lib/services/navigation.dart`, `lib/widgets/navigation_banner.dart`, `lib/l10n/app_strings.dart`, `backend/voice_assistant.py` (SYSTEM_PROMPT, lời đáp, ngữ cảnh `rain_note`), `backend/assistant_examples.py`, `NGHIEP_VU_TRO_LY.md`.
- **Mưa trên tab Thời tiết / thẻ Môi trường:** `/api/weather` trả `current.rain_detected` thay `rain_probability`; app và web hiện "Mưa tại trạm" (Có mưa / Không mưa / —); thẻ Môi trường bỏ "Xác suất %" và "Trời khô ráo" đoán; câu đọc thời tiết nói "Trạm đang ghi nhận có mưa" thay "Khả năng mưa x %" (`backend/weather.py`, `lib/models/weather.dart`, `lib/widgets/weather_panel.dart`, `backend/static/weather.js`, `backend/templates/public.html`).
- **C / Q2 — trạm mô phỏng:** `backend/virtual_devices.py` dừng khi trạm thật tắt, bỏ Open-Meteo và hằng số 31/70; `tool/virtual_devices.py` báo trạng thái tương ứng; `backend/weather.py` ưu tiên trạm thật, gắn `simulated`; trợ lý "nóng/mát nhất" ưu tiên trạm thật; `backend/static/dashboard.js` SSE bỏ qua trạm mô phỏng trừ khi đang xem.
- **D — nơi không có trạm:** bán kính 3 km ở `lib/widgets/weather_panel.dart` và `backend/weather.py` (có test đối chiếu); trợ lý nói "Chưa có trạm đo gần <nơi>", bỏ câu "5 giờ tới"; câu mẫu Đà Lạt.
- **E / Q3, Q4 — thang NOAA và Telegram/Zalo:** `backend/heat_levels.py` (mới), `GET /api/heat-levels`, `backend/app.py`, `backend/alerts_notifier.py` (ngưỡng 41 / `ALERT_HEAT_INDEX`, tin có tên trạm, khu vực, giờ đo), `backend/templates/*.html` (thang sinh từ máy chủ), `backend/static/dashboard.js` (màu, đường ngưỡng, thanh phổ theo thang), `lib/models/sensor.dart` (`kHeatLevelThresholds`), `lib/widgets/dashboard_widgets.dart` (5 màu), `lib/services/background_alerts.dart`, `lib/screens/station_detail_screen.dart`.
- **Firmware:** `getWarning` trong `firmware/heatwatch_a7680/heatwatch_a7680.ino` theo thang NOAA (người dùng cho phép sửa riêng hàm này ở Q3). Biên dịch thử 11/12 bằng `arduino-cli` của Arduino IDE (`esp32:esp32:esp32`): 27 % flash, 7 % RAM. **Chưa nạp.**
- **Test mới:** `backend/test_heat_levels.py`, `test/heat_scale_test.dart`; cập nhật các test cũ còn mong đợi thang 32/38, "khả năng mưa", tiêu đề "tránh mưa" và fixture dạng Open-Meteo.
- **Tài liệu:** `README.md`, `TIEN_DO_DU_AN.md`, `NGHIEP_VU_TRO_LY.md`, `HUONG_DAN_CHAY.md`, `CLAUDE.md` (thêm `backend.test_heat_levels` vào lệnh test).
- **Lưu ý trung thực:** bộ lọc SSE, màu 5 mức và nhãn "Đỉnh điểm" ở web chỉ có kiểm tra tĩnh trên mã nguồn (không có test chạy trình duyệt), chưa xem bằng mắt.
- Commit `3f5fceb`, đã push lên `origin/tro-ly-giong-noi`.

### 2.7. Sau Nhóm 1+2 — T26a, T26b, L7, T25, biên dịch firmware (11/12/2026)
- **T26a** `backend/route_heat.py`: mỗi đoạn đường xét trạm thật trước (số đo rồi LSTM), trạm mô phỏng chỉ khi không có trạm thật nào cho được số. Sửa kèm lỗi: dự báo LSTM của trạm mô phỏng trước đây ghi nguồn `lstm`, nay ghi `simulated`. Test: 4 test mới trong `backend/test_rain_routes.py`.
- **T26b** `backend/heat_levels.py` thêm `COLORS` (cùng mã với `levelColor` của app, có test), `scale_json()` trả `color`; `backend/templates/index.html`, `public.html` sinh `.lvl-<mã>{--heat:…}` và nạp `backend/static/heat_levels.css` (mới); `backend/static/dashboard.js` dùng `warning().cls` / `.color` thay bảng 3 màu; `backend/static/weather.js` tương tự cho ô chi tiết giờ.
- **L7** nhãn "Đỉnh điểm" mang lớp mức của giờ đỉnh.
- **T25** xóa `tool/check_rain_routes_ui.py`.
- Firmware biên dịch thử được (xem 2.6). Test: backend 349, Flutter 259 (+2 bỏ qua), analyze sạch.

### 2.8. Triển khai và kiểm tra thật (11/12/2026)
- **Nạp firmware** lên ESP32_01 qua COM12 (CP210x), bo `esp32:esp32:esp32` (đúng bo Arduino IDE đã dùng ở cổng này): ghi và kiểm tra hash đạt; trạm gửi lại đều 10 giây/lần, có GPS. Chữ trên OLED chưa ai nhìn tận mắt.
- **Xem web trên Chrome thật** (Playwright, sáng/tối, đo màu thực tế + ảnh chụp): 5 màu, nhãn "Đỉnh điểm", SSE bỏ trạm mô phỏng đều đúng. Dự báo/SSE thử chỉ thay trong trình duyệt, không ghi MySQL. Tìm và sửa thêm: chú thích bản đồ còn 3 mức cũ (nay 5 mức từ thang), viền ô giờ đỉnh luôn vàng. Test mới trong `backend/test_heat_levels.py` (backend 350).
- **Đính chính:** `public.html` là trang công khai đang chạy (được `index.html` nhúng khi không phải admin).
- **APK release** build được bằng `gradlew assembleRelease` (`tool/check_flutter.ps1 release-apk` lỗi "parent is null"); **chưa cài** vì adb không thấy điện thoại.
- Lưu ý: 11/12 09:45 trạm thật đo HI 42,9 °C (mức Nguy hiểm), vượt ngưỡng Telegram/Zalo 41 °C.

### 2.9. Kiểm tra toàn bộ trên Chrome — web, admin, app bản web (11/12/2026, chưa commit)
- Sửa lỗi 500 `/api/weather`, `/api/environment` khi chạy Flask bằng script (`backend/weather.py` thiếu nhập `is_virtual` ở nhánh dự phòng); test mới quét mọi module (`backend/test_weather.py`).
- Sửa nền bản đồ app đen khi mới mở tab (`lib/widgets/station_map.dart`: căn khung ở khung hình sau `onMapReady`).
- Web: chuông và "Điểm đang cảnh báo" chỉ đếm trạm thật; trạm mô phỏng ghi "Vị trí mô phỏng", "Không có phần cứng (mô phỏng)", hộp Chi tiết bỏ gói chẩn đoán giả lập (`backend/static/dashboard.js`). App: "Vị trí mô phỏng" / "Simulated location" (`lib/models/sensor.dart`, `lib/l10n/app_strings.dart`). Test: `backend/test_station_names.py`, `test/sensor_test.dart`.
- Admin kiểm tra qua Flask tạm cổng 5001 (tài khoản tạm, tắt MQTT/trạm mô phỏng/bot), chỉ xem. Test: backend 355, Flutter 260 / 2 bỏ qua, analyze sạch.

---

### 2.11. Trợ lý nói chuyện tự nhiên với Gemini (13/12/2026, chưa commit)
- `backend/voice_assistant.py`: luật giọng nói trong lời dặn; phiên chat (`chat_session`, mã `session` trong POST `/api/assistant`, giữ 10 lượt, 30 phút); câu mẫu hội thoại + lịch sử thành các lượt `contents` của Gemini; `temperature` 0.8 (`GEMINI_TEMPERATURE`); ghép `so_lieu_thoi_tiet` (trạm gần nhất, bụi kèm cờ chưa hiệu chuẩn) cho câu hỏi thời tiết; bộ luật: chào không kể tính năng, không chào lại, tạm biệt hợp thời tiết, câu ngoài chủ đề kéo về thời tiết/sức khỏe.
- `backend/assistant_examples.py`: mảng `CHAT_EXAMPLES` (9 cặp). `backend/.env.example`: `GEMINI_TEMPERATURE`.
- App: `lib/models/assistant.dart` (`sessionId`), `lib/services/api_service.dart` (gửi `session`), `lib/screens/dashboard_screen.dart`, `lib/l10n/app_strings.dart` (câu chào đúng mẫu).
- Test: `backend/test_gemini_assistant.py` (+16), `test/voice_assistant_test.dart`. Backend 433 đạt; Flutter đạt; analyze sạch.
- Lưu ý: phần tích hợp Gemini ban đầu (trước 13/12) không do Claude viết; Claude chỉ thêm phần trên.

### 2.10. Tài khoản người dùng cho Telegram/Zalo (12/12/2026, commit `b6986f1`)
- Máy chủ: `backend/accounts.py` (mới: chuẩn hóa số điện thoại VN, hash werkzeug, phiên token lưu hash SHA-256 hết hạn 30 ngày, chống dò 10 lần/15 phút theo số và IP, giới hạn đăng ký và xin mã, mã đặt lại 6 số 10 phút / 5 lần sai, API `/api/account/*` và `/api/admin/users*`); `backend/notify_links.py` (kết nối theo tài khoản trong bảng `user_notify_links`, mọi `/api/notify/*` cần token; bỏ mã máy `client`); `backend/app.py` (tạo bảng, gắn kho MySQL); `backend/admin_auth.py` (các POST tài khoản là API công khai dùng token, không dùng cookie nên không cần CSRF); `backend/voice_assistant.py`, `backend/assistant_examples.py` ("bật cảnh báo Zalo" khi chưa đăng nhập).
- MySQL: bảng mới `user_accounts`, `user_sessions`, `user_notify_links` (tự tạo). Bảng cũ `app_users`, `app_sessions` không đụng tới. **Kết nối cũ theo mã máy bị tắt: 2 (1 Telegram + 1 Zalo, cùng một máy)**; `backend/instance/notify_subscribers.json` giữ nguyên, không còn đọc.
- Web admin: mục **Người dùng** (`backend/templates/index.html`, `backend/static/dashboard.js` bản `ui-v38`, `backend/static/admin.css`).
- App: `lib/models/account.dart`, `lib/services/account_session.dart`, `lib/widgets/account_sheet.dart` (mới); `lib/services/api_service.dart`, `lib/widgets/notify_consent.dart`, `lib/widgets/settings_panel.dart`, `lib/screens/dashboard_screen.dart`, `lib/main.dart`, `lib/services/notify_links.dart`, `lib/l10n/app_strings.dart`; thêm gói `flutter_secure_storage`.
- Test: `backend/test_accounts.py` (mới), `backend/test_notify_links.py`, `backend/test_app.py`; `test/account_test.dart` (mới), `test/notify_test.dart`, `test/flutter_test_config.dart` (mới). Backend 399, Flutter 271 / 2 bỏ qua, analyze sạch.
- Chrome: app bản web — đăng ký từ hộp hỏi lúc mở app rồi tự sang bước mã Telegram; đăng nhập máy khác, sai mật khẩu, đổi mật khẩu, tiếng Anh + sáng, xóa tài khoản. `/admin` → Người dùng qua Flask tạm cổng 5001: số che/Xem số, đặt lại mật khẩu, khóa/mở. Tài khoản thử đã xóa; ba bảng mới đang 0 dòng.
- Chưa làm / giới hạn: mã đặt lại và bộ đếm chống dò nằm trong bộ nhớ (mất khi khởi động lại Flask); chưa thử bot thật gửi mã đặt lại; chưa thử trên điện thoại thật.
### 2.11. Trợ lý dùng Gemini làm mô hình (12/12/2026, chưa commit)
- `backend/voice_assistant.py`: thêm `ai_provider()` (`ASSISTANT_PROVIDER` = auto | gemini | claude | rules; auto ưu tiên Gemini khi có `GEMINI_API_KEY`), `parse_gemini()` gọi REST Gemini API bằng `urllib` (không thêm thư viện), khóa đi trong header `x-goog-api-key`, đầu ra JSON theo `OUTPUT_SCHEMA`, timeout 15 giây. Cùng `SYSTEM_PROMPT` + 78 câu mẫu và cùng `_enforce` như Claude: nghiệp vụ, quyền hạn y nguyên. Code Claude giữ nguyên. `/api/assistant/status` trả thêm `provider`. `interpret()` nhận thêm `now` (cho script đánh giá).
- Lỗi 400/401/403/429/5xx, mất mạng, hết giờ, bị chặn an toàn, cắt giữa chừng, JSON hỏng, thao tác lạ → bộ luật. Nếu API chưa nhận kiểu khai báo schema `responseJsonSchema` (400 "Unknown name") thì thử `responseFormat` một lần rồi nhớ.
- Test: `backend/test_gemini_assistant.py` (11 test, Gemini giả lập). Các bộ test gọi `interpret` có `setUpModule` xóa `GEMINI_API_KEY` để không bao giờ gọi Gemini thật dù `.env` có khóa. Backend 410 test: đạt hết trừ 1 test Piper cần gói `piper-tts` (môi trường chạy thử không cài; trên máy Windows có cài).
- `tool/eval_assistant.py`: chạy Gemini THẬT trên 78 câu mẫu + 206 câu kiểm tra (giờ khởi hành, quá 5 giờ, câu tự do), nghỉ giữa các câu, gặp 429 chờ rồi thử lại. Bộ luật riêng (`--baseline`): 284/284 đúng.
- **Chưa kiểm chứng với Gemini thật** (chưa có khóa). Tên mô hình mặc định `gemini-3.5-flash-lite` lấy theo trang ngừng hỗ trợ của Google (Gemini 2.0 đã tắt từ 01/06/2026).

## Mục 3 — Phần việc Neon (Gemini) đã làm

### 3.1. Các thay đổi đã commit trên nhánh `tro-ly-giong-noi` (trước Giai đoạn 1 của Claude)
- **Commit `f576fd6` (31 tệp):**
  - **Gỡ bỏ Open-Meteo khỏi luồng sản phẩm chính:** `backend/weather.py` (`/api/weather`, `/api/environment` chỉ dùng số đo trạm ESP32 gần nhất), `backend/rain_routes.py` & `backend/route_heat.py` (bỏ `modeled_heat` & dự báo mưa Open-Meteo), `backend/app.py` (bỏ kéo Open-Meteo trong `impute_missing_hours`), `backend/static/weather.js`, `backend/static/dashboard.js`, `lib/widgets/weather_panel.dart`, `lib/widgets/rain_route_panel.dart`, `lib/models/weather.dart`, `lib/models/rain_route.dart`, `lib/l10n/app_strings.dart`, `backend/test_weather.py`, `backend/test_rain_routes.py`.
  - **Gỡ phần tìm đường khỏi Website công khai:** `backend/templates/public.html` (xóa `#rain-planner`, giữ tìm đường chỉ có trên App Flutter).
  - **Bộ chọn 5 mốc giờ dự báo LSTM (`+1h → +5h`, mặc định `+1h`, cập nhật giờ thực & qua ngày mới):** `backend/templates/public.html`, `backend/static/public.css`, `backend/static/weather.js`, `backend/static/dashboard.js`, `lib/models/weather.dart` (`buildForecastSlots`, `hourKeyOf`), `lib/widgets/weather_panel.dart`, `lib/screens/station_detail_screen.dart`, `test/forecast_selector_test.dart`.
  - **Chọn 3 tuyến xe máy + icon xe máy & lá cờ xanh lá khi bắt đầu đi trên App:** `lib/widgets/station_map.dart`, `lib/widgets/rain_route_panel.dart`, `lib/screens/dashboard_screen.dart`, `test/navigation_test.dart`.
  - **Cập nhật câu gọi trợ lý giọng nói (`"Xin chào trợ lý"` / `"Hey trợ lý"`):** `lib/services/wake_word.dart`, `lib/widgets/voice_assistant.dart`, `lib/l10n/app_strings.dart`, `test/wake_word_test.dart`, `test/voice_assistant_test.dart`.
- **Commit `9a809d4` (2 tệp):**
  - `lib/screens/dashboard_screen.dart`: vá lỗi gọi `_stopNavigation()` khi `RainRoutePanel.onPlan(null)` kích hoạt lúc GPS cập nhật tọa độ mới khi đang dẫn đường.
  - `test/theme_l10n_test.dart`: cập nhật chuỗi kiểm thử tiếng Anh không còn chữ `Open-Meteo`.

### 3.2. Gói bàn giao kỹ thuật (nằm ngoài repo, tại `../ban_giao_heatwatch/`)
- `../ban_giao_heatwatch/HeatWatch_Source_Handover.zip` (`9,37 MB`, 303 tệp sạch bí mật tại thời điểm commit `9a809d4`, giữ nguyên mã nguồn gốc, loại trừ `build/`, `.dart_tool/`, `backend/.env`, `backend/instance/`, `backend/voices/`, `bao_ve_do_an/`).
- `../ban_giao_heatwatch/archive/`: đã lưu trữ 10 tài liệu bàn giao gốc + `DINH_CHINH_TAI_LIEU_BAN_GIAO.md` (xem mục 3.4); đã xóa 4 bản sao báo cáo ML trùng và thêm `../ban_giao_heatwatch/README.md` chỉ dẫn về `PROJECT_HANDOFF.md`.

### 3.3. Nghiên cứu thu thập dữ liệu 5 năm & huấn luyện thử nghiệm LSTM v2 (chưa commit, tách biệt hoàn toàn với v1)
- `backend/ml/fetch_historical_era5_noaa.py`: kịch bản tải ngoại tuyến và kiểm tra chất lượng 3 nguồn tách biệt (ERA5-Land 5 năm, NOAA ISD/METAR `VVTS`, snapshot `ESP32_01` từ MySQL).
- `backend/ml/datasets/`:
  - `phu_hoa_era5_land_2022_2026.csv` (`43.183` giờ hợp lệ, `01/01/2022 00:00 → 05/12/2026 06:00`, cắt bỏ trung thực 137 giờ cuối trả `null`, 0 nội suy).
  - `noaa_isd_vvts_2022_2025.csv` (`31.389` giờ quan trắc trực tiếp `VVTS`, `01/01/2022 → 25/08/2025`) và `noaa_metar_vvts_recent.csv` (`400` bản tin METAR `02/12 → 10/12/2026`).
  - `esp32_01_real_snapshot.csv` (`5.962` bản ghi / `41` giờ rời rạc từ MySQL, không chứa trạm mô phỏng) và `dataset_manifest.json` (siêu dữ liệu & đối chiếu ERA5-Land vs NOAA `VVTS`).
- `backend/ml/train_lstm_v2.py`: huấn luyện phiên bản `LSTM v2` trên 5 năm ERA5-Land (chia Train 70% / Val 15% / Test 15% trên chuỗi giờ gốc trước khi tạo cửa sổ trượt; fit scaler chỉ trên Train), đánh giá so sánh với Persistence và `LSTM v1`.
- `backend/ml/v2_era5_land/`: lưu riêng `heat_index_lstm_v2.keras`, `scaler_v2.pkl`, `heat_index_lstm_v2_finetuned.keras`, `evaluation_metrics_v2.json` (**không ghi đè** `heat_index_lstm.keras` / `scaler.pkl` đang chạy).
- `backend/ml/reports/`: 4 báo cáo gốc duy nhất (`DATA_SOURCE_DOCUMENTATION.md`, `DATA_QUALITY_REPORT.md`, `LSTM_TRAINING_REPORT.md`, `MODEL_EVALUATION_REPORT.md`) — **đã hoàn thành đính chính theo `N1–N8` và `T15` (xem mục 3.4)**.

### 3.4. Đính chính báo cáo ML & dọn gói bàn giao (T4, T15 phần báo cáo ML, T5, T16 phần `../ban_giao_heatwatch/`) — 10/12/2026
- **T4 & T15 (đính chính 4 báo cáo trong `backend/ml/reports/` + chú thích `backend/ml/train_lstm_v2.py`):**
  - `DATA_SOURCE_DOCUMENTATION.md` (**N1, N3, T15**): ghi rõ `phu_hoa_tdm_45d.csv` là dữ liệu mô phỏng Open-Meteo + dao động AR(1) (sinh bởi `fetch_local_sensor_csv.py`), không phải số đo SHT31 thật; sửa chuẩn phạm vi Open-Meteo: *"runtime cho trạm thật không dùng Open-Meteo; `backend/virtual_devices.py` (khi `VIRTUAL_DEVICES=1`) và các script nghiên cứu ngoại tuyến vẫn dùng"*.
  - `DATA_QUALITY_REPORT.md` (**N7**): bổ sung bảng phân tách chính xác `5.962` bản ghi `ESP32_01` theo `location_source` — **`5.629` dòng Phú Hòa (`gps`/`lbs`, `29` giờ trùng: HI bias `+5,793 °C`)** vs **`333` dòng tọa độ mặc định TP.HCM `10.7769, 106.7009` (`unknown`, `5` giờ trùng: HI bias `+2,325 °C`)**; nêu rõ không có nhật ký đặt mạch trong nhà/ngoài trời nên không dùng sai lệch này để kết luận về ERA5-Land hay LSTM.
  - `LSTM_TRAINING_REPORT.md` (**N1, N5, N6, N8**) & `train_lstm_v2.py`: sửa chính xác nhánh fine-tune phụ trên tập mô phỏng `phu_hoa_tdm_45d.csv` là **`723` cửa sổ train / `128` cửa sổ val** (trong `851` cửa sổ đầu), nêu rõ giới hạn **rò rỉ nhẹ ~16 giờ ranh giới** ở nhánh phụ 80/20 (khác với chuỗi chính ERA5-Land 0 giờ rò rỉ), và bổ sung cảnh báo **rủi ro lệch miền/ngoại suy của `scaler_v2.pkl` (`17,9–43,3 °C`)** khi chạy trên cảm biến thật nóng hơn.
  - `MODEL_EVALUATION_REPORT.md` (**N1, N4, N5, N6, N8**): đổi nhãn Benchmark 2 thành **tập đối chứng MÔ PHỎNG** và điều chỉnh kết luận giữ `LSTM v1` theo nguyên tắc ổn định sản xuất chờ kiểm định trên cảm biến thật (T3), không tuyên bố `v1` thắng trên dữ liệu đo thật; bổ sung giới hạn chưa kiểm chứng khung thời gian `279.660` giờ pre-train `v1` (N4), con số `723 train / 128 val` (N5), rò rỉ nhẹ 16 giờ (N6) và rủi ro `scaler_v2.pkl` (N8).
- **T5 & T16 (dọn `../ban_giao_heatwatch/` — N2, N9, N10):**
  - Xóa 4 bản sao báo cáo ML trùng trong `../ban_giao_heatwatch/docs/` (N9).
  - Chuyển 10 tài liệu bàn giao cũ và `DINH_CHINH_TAI_LIEU_BAN_GIAO.md` sang `../ban_giao_heatwatch/archive/`, xóa thư mục rỗng `docs/`.
  - Tạo `../ban_giao_heatwatch/README.md` chỉ rõ `PROJECT_HANDOFF.md` là nguồn chuẩn duy nhất và dẫn trực tiếp về 4 báo cáo gốc trong `backend/ml/reports/`.
- **Kiểm tra ranh giới:** không chạm vào bất kỳ tệp nào thuộc phạm vi của Claude (`README.md`, `backend/*.py` runtime, `lib/`, `test/`, Mục 1/2/4.1/5 của tệp này).

### 3.5. Tiếp nhận hoàn tất kiểm chứng Gemini thật & cập nhật slide bảo vệ T11 (12/12/2026, khi Claude hết hạn mức tuần)
- **Cấu hình khóa & đánh giá Gemini thật (tiếp nối mục 2.11):**
  - Sửa dòng `GEMINI_API_KEY` bị dán nhầm lệnh PowerShell trong `backend/.env` thành khóa Google AI Studio hợp lệ của người dùng (không commit `.env`).
  - Xác minh kết nối live tới `generativelanguage.googleapis.com` (có sẵn `gemini-3.5-flash-lite` và `gemini-3.8-flash`).
  - Chạy toàn bộ **410/410 test backend PASS** (18 bộ test, bao gồm `backend.test_gemini_assistant` và `piper-tts`, không gọi mạng thật).
  - Chạy `python tool/eval_assistant.py --model gemini-3.5-flash-lite` trên đủ **284 câu**: **253/284 = 89,1 % đúng** (**78/78 = 100 %** trên toàn bộ 17 nhóm câu mẫu nghiệp vụ; `31/33` giờ khởi hành; `6/6` quá 5 giờ; `136/165` câu tự do; `gemini`: 249, `rules`: 35; 8 lần 429 tự thử lại thành công, 0 lỗi khác).
- **Cập nhật bộ slide bảo vệ đồ án (T11 — `bao_ve_do_an/cong_cu/tao_slide.js` → `Bao_Cao_Bao_Ve_Do_An.pptx` & `.pdf`):**
  - Đổi toàn bộ phần trợ lý AI từ Claude sang **Gemini API (`gemini-3.5-flash-lite`)** kèm kết quả đánh giá thật `253/284` (`78/78` mẫu), cập nhật câu gọi `«Xin chào trợ lý»`.
  - Xóa bỏ mọi thông tin cũ/sai: bỏ Open-Meteo khỏi luồng vận hành & bù dữ liệu LSTM, đổi "tìm đường tránh mưa/nóng" thành **tìm đường tránh nóng** (chỉ tính phơi nhiễm nóng bức, bỏ trọng số mưa 40 %, đưa riêng lên App), đổi thang 3 mức `32/38 °C` thành **thang 5 mức NOAA** thống nhất (`backend/heat_levels.py`), cập nhật **MySQL 6 bảng** + **tài khoản SĐT cho Telegram/Zalo**, cập nhật nhãn bụi chưa hiệu chuẩn, làm rõ tập `phu_hoa_tdm_45d.csv` là mô phỏng + nghiên cứu v2 ERA5-Land tách biệt, cập nhật **410 test backend + 272 test Flutter**.
  - Kiểm tra đo tràn chữ PowerPoint COM (`kiem_tra_tran_chu.ps1`): **0 lỗi**; xuất lại `Bao_Cao_Bao_Ve_Do_An.pdf` và 29 ảnh `xem_truoc_slide/slide_01..29.png`. Lưu ý: các ảnh chụp màn hình cũ (`anh/*.png` ngày 09/12) còn dòng chữ `Open-Meteo` trong ảnh, cần chụp lại sau khi bật Laragon + Flask + Flutter web.
- **Kiểm thử trợ lý AI trực tiếp trên Chrome & vá triệt để 9 lỗi ẩn (12/12/2026):**
  - Backend (`backend/voice_assistant.py`, `backend/assistant_examples.py`, `backend/test_gemini_assistant.py`): chặn chuỗi HTML entity hỏng (`_GARBLED_TEXT` fallback về `rules`), mở rộng `SYSTEM_PROMPT` + `_TAB_WORDS` + `_enforce` cho các mục Cài đặt (giao diện sáng/tối, ngôn ngữ, máy chủ, tài khoản), chống đổi sai ngôn ngữ khi câu tiếng Việt gõ thiếu ký tự, xóa slot `destination` khi `awaiting == "destination"`, xử lý ngay chuỗi chỉ ký hiệu/emoji bằng `rules` → **415/415 test backend PASS**.
  - App Flutter (`lib/models/assistant.dart`, `lib/l10n/app_strings.dart`, `lib/widgets/voice_assistant.dart`, `lib/screens/dashboard_screen.dart`, `lib/services/voice_io.dart`, `lib/widgets/rain_route_panel.dart`, `test/voice_assistant_test.dart`): chặn `maxLength: 300` & gỡ lượt lỗi khỏi `context.history`, dịch chuẩn thông báo thiếu trạm đo sang tiếng Anh (`problemInEnglish`), xóa `confirm_nav` khi bấm `"Xóa tuyến"`, ưu tiên `/api/tts` trên Web cho cả `vi` và `en` (hết `SpeechSynthesisErrorEvent`), sửa lặp chữ `"Trạm Trạm 01"` và lệch làm tròn phút ETA → **277/277 test Flutter PASS (+2 bỏ qua)**, `flutter analyze` sạch, đã build lại `build/web` và kiểm chứng lại trên Chrome đạt **9/9 PASS**.

---

## Mục 4 — Kiểm tra chéo

### 4.1. [Claude review Neon]

Phạm vi kiểm tra:
- `backend/ml/train_lstm_v2.py` và `backend/ml/fetch_historical_era5_noaa.py`.
- Các thư mục `backend/ml/datasets/`, `backend/ml/reports/`, `backend/ml/v2_era5_land/`.
- 10 tài liệu trong `ban_giao_heatwatch/docs/`.

Về `README.md`: **đính chính theo C4.** Neon có thêm mục "Dữ liệu khí tượng lịch sử 5 năm & Thử nghiệm LSTM v2" ở cuối README. Đoạn này **vẫn còn**, không bị thay thế, và đã lọt vào commit `9d9c30b` vì Claude dùng `git add -u`. Lúc đầu Claude ghi "Neon không sửa README" là sai. Claude đã sửa câu chữ của đoạn này theo N1/N4 (xem 2.4).

**Điểm làm tốt:**
- Không ghi đè mô hình đang chạy (`active_production_model_modified: false`).
- Chia train/val/test theo thời gian trước khi tạo cửa sổ trượt, và chỉ fit scaler trên tập train.
- So sánh với persistence ở từng mốc +1h đến +5h.
- Nói đúng rằng ESP32_01 chưa đủ 17 giờ liên tục, và quyết định giữ v1.
- Tách riêng ERA5-Land, NOAA và ESP32.

**Vấn đề cần sửa:**

| # | Đường dẫn | Vấn đề | Mức |
|---|---|---|---|
| N1 | `backend/ml/reports/MODEL_EVALUATION_REPORT.md` (mục 2–3), `LSTM_TRAINING_REPORT.md` (mục 3.2), `DATA_SOURCE_DOCUMENTATION.md` (dòng "Tham chiếu gốc") | Gọi `phu_hoa_tdm_45d.csv` là "tập đối chứng địa phương" mà không nói rằng đây là **Open-Meteo cộng dao động mô phỏng**. Kết luận "v1 tốt hơn v2 trên dữ liệu địa phương" vì thế dễ bị hiểu nhầm: v1 được fine-tune trên chính phân phối mô phỏng này, nên có lợi thế sẵn. Cần ghi rõ đây là so sánh trên dữ liệu mô phỏng. | Cao |
| N2 | `ban_giao_heatwatch/docs/AI_MODEL_DOCUMENTATION.md` dòng 22, `PROJECT_OVERVIEW.md` dòng 13 | Ghi fine-tune trên "dữ liệu thực tế khu vực Phú Hòa". **Sai**, xem Mục 1.3. | Cao |
| N3 | `backend/ml/reports/DATA_SOURCE_DOCUMENTATION.md` mục 3, `HANDOVER_FOR_AI.md` mục 2 và quy tắc 1, `PROJECT_OVERVIEW.md` dòng 51 | Khẳng định "đã gỡ hoàn toàn Open-Meteo" và runtime "không gọi Open-Meteo". **Sai**: `backend/virtual_devices.py` vẫn gọi Open-Meteo khi đang chạy, để sinh số liệu trạm mô phỏng. Ngoài ra, quy tắc "KHÔNG thêm lại Open-Meteo" mâu thuẫn với chính việc tải ERA5-Land qua Open-Meteo Archive (dù chỉ dùng ngoại tuyến). Cần sửa thành: "runtime cho trạm thật không dùng Open-Meteo; trạm mô phỏng và script ngoại tuyến vẫn dùng". | Cao |
| N4 | `MODEL_EVALUATION_REPORT.md` mục 1 (benchmark ERA5 năm 2026) | So v1 với v2 trên tập test ERA5 năm 2026, trong khi **không rõ khoảng thời gian của 279.660 giờ huấn luyện nền v1**. Nếu dữ liệu đó có năm 2026, v1 có thể đã "thấy" giai đoạn test. Cần ghi đây là giới hạn chưa kiểm chứng được. | Trung bình |
| N5 | `MODEL_EVALUATION_REPORT.md` bảng 2.1 ("FT 851 mẫu"), `train_lstm_v2.py` dòng 272–276 | Thực tế chỉ khoảng 85% của 851 mẫu (≈ 723) được dùng để fine-tune, phần còn lại dùng làm validation. Thông số ghi chưa chính xác. | Thấp |
| N6 | `train_lstm_v2.py` dòng 255 và `train_model.py` dòng 263 | Chia 80/20 trên các cửa sổ trượt chồng lên nhau, nên khoảng 16 giờ ở ranh giới vừa nằm trong phần đáp án của mẫu train vừa nằm trong phần đầu vào của mẫu test. Rò rỉ nhẹ, cả v1 và v2 đều mắc. Nên ghi là giới hạn, hoặc chừa khoảng trống 16 giờ giữa hai tập. | Thấp |
| N7 | `DATA_QUALITY_REPORT.md` mục 3 | So ESP32_01 với ERA5-Land (sai lệch chỉ số nóng bức +5,4 °C) nhưng chưa nói rằng 333 bản ghi ESP32_01 có tọa độ mặc định `10.7769, 106.7009` (trung tâm TP.HCM, `location_source=unknown`) chứ không phải ở Phú Hòa. Cũng chưa ghi điều kiện đặt cảm biến (trong nhà hay ngoài trời). Sai lệch lớn có thể do cách đặt cảm biến, nên chưa đủ để kết luận về mô hình. | Trung bình |
| N8 | `v2_era5_land/scaler_v2.pkl` | Scaler v2 được fit trên ERA5, vốn mát hơn trạm thật khoảng 3–5 °C (theo chính báo cáo N7). Nếu chạy v2 trên ESP32, giá trị có thể vượt khoảng scaler và mô hình phải ngoại suy. Cần kiểm tra lại khi chạy `evaluate_real_station.py --model …v2…`. | Trung bình |
| N9 | `ban_giao_heatwatch/docs/` có `DATA_QUALITY_REPORT.md`, `DATA_SOURCE_DOCUMENTATION.md`, `LSTM_TRAINING_REPORT.md`, `MODEL_EVALUATION_REPORT.md` | Đây là **bản sao giống hệt** (cùng kích thước) của các tệp trong `backend/ml/reports/`. Thừa, sửa một bản sẽ lệch bản kia. | Thấp |
| N10 | `HANDOVER_FOR_AI.md` mục 2–3 | Một số chi tiết đã lỗi thời: "536/536 test (294 + 242)" (nay là 315 + 246), commit `9a809d4` (nay là `9d9c30b`), `templates/admin.html` (không tồn tại, trang admin là `index.html`). Tên "Trạm ảo" nay là "Trạm mô phỏng". | Thấp |
| N11 | `backend/ml/datasets/` (khoảng 8,5 MB CSV) và `esp32_01_real_snapshot.csv` | Chưa được theo dõi trong git. Người dùng cần quyết định có commit không. Tệp snapshot là bản sao dữ liệu MySQL, có tọa độ thật của trạm; nếu repo công khai thì nên cân nhắc. Đây là bản chụp ngày 10/12, sẽ cũ dần. | Cần quyết định |

### 4.2. [Neon review Claude]

#### A. Phản hồi từng góp ý của Claude (N1–N11)

| # | Phản hồi của Neon | Hướng xử lý |
|---|---|---|
| **N1** | **Đồng ý 100%.** Kiểm tra lại `backend/ml/reports/` xác nhận 3 tệp (`MODEL_EVALUATION_REPORT.md`, `LSTM_TRAINING_REPORT.md`, `DATA_SOURCE_DOCUMENTATION.md`) **chưa thống nhất** với đính chính `phu_hoa_tdm_45d.csv` (vẫn gọi là "tập đối chứng địa phương" mà chưa nêu đây là Open-Meteo + dao động AR(1) mô phỏng). | **Đã xong (10/12 — T4):** sửa cả 3 báo cáo ML và `train_lstm_v2.py`, ghi rõ tập mô phỏng Open-Meteo + AR(1) và lợi thế miền của `v1`. |
| **N2** | **Đồng ý 100%.** | **Đã xong (10/12 — T5):** chuyển 10 tài liệu cũ sang `../ban_giao_heatwatch/archive/`, tạo `README.md` chỉ về `PROJECT_HANDOFF.md`. |
| **N3** | **Đồng ý 100%.** `backend/virtual_devices.py` vẫn dùng Open-Meteo để sinh số liệu trạm mô phỏng khi `VIRTUAL_DEVICES=1`. | **Đã xong (10/12 — T4/T15):** sửa chuẩn trong `DATA_SOURCE_DOCUMENTATION.md` mục 3 và lưu trữ các tệp cũ. |
| **N4** | **Đồng ý 100%.** Repo không có tệp gốc 279.660 giờ pre-train `v1` nên không xác minh được có trùng năm 2026 hay không. | **Đã xong (10/12 — T4):** bổ sung cảnh báo giới hạn trùng lặp thời gian chưa kiểm chứng vào `MODEL_EVALUATION_REPORT.md` mục 1 & 4. |
| **N5** | **Đồng ý 100%.** `ft_split = int(851 * 0.85) = 723` mẫu train + `128` mẫu val nội bộ. | **Đã xong (10/12 — T4):** sửa đúng `723 train / 128 val` trong `MODEL_EVALUATION_REPORT.md`, `LSTM_TRAINING_REPORT.md` và metadata của `train_lstm_v2.py`. |
| **N6** | **Đồng ý sửa + giải thích:** Trên chuỗi chính ERA5-Land (`train_lstm_v2.py` dòng 182–191) đã chia trên giờ gốc nên **không rò rỉ**. Riêng nhánh phụ `phu_hoa_tdm_45d.csv` (dòng 255) cố ý chia 80/20 trên cửa sổ giống `train_model.py` để khớp đúng 213 mẫu test của `evaluation_metrics.json`. | **Đã xong (10/12 — T4):** ghi rõ giới hạn rò rỉ ~16 giờ ranh giới của nhánh phụ trong `MODEL_EVALUATION_REPORT.md`, `LSTM_TRAINING_REPORT.md` và `train_lstm_v2.py`. |
| **N7** | **Đồng ý 100%.** Chưa lọc các bản ghi `ESP32_01` có `location_source=unknown` (tọa độ mặc định TP.HCM `10.7769, 106.7009`) và chưa ghi rõ điều kiện đặt mạch (trong nhà/ngoài trời). | **Đã xong (10/12 — T4):** bổ sung bảng phân tách `5.629` dòng `gps/lbs` vs `333` dòng `unknown` và cảnh báo thiếu nhật ký trong nhà/ngoài trời vào `DATA_QUALITY_REPORT.md`. |
| **N8** | **Đồng ý 100%.** `scaler_v2.pkl` học trên dải `17,9–43,3 °C` của ERA5-Land; nếu `ESP32_01` thực tế nóng hơn biên trên, `v2` sẽ ngoại suy. | **Đã xong phần tài liệu (10/12 — T4):** bổ sung rủi ro ngoại suy vào `LSTM_TRAINING_REPORT.md` & `MODEL_EVALUATION_REPORT.md`; sẽ kiểm tra thực nghiệm ở **T3**. |
| **N9** | **Đồng ý 100%.** 4 tệp trong `../ban_giao_heatwatch/docs/` là bản sao trùng. | **Đã xong (10/12 — T5):** đã xóa 4 bản sao trùng và thư mục rỗng `docs/`. |
| **N10** | **Đồng ý 100%.** Các con số test/commit và tên tệp `admin.html` (thực tế là `index.html`) trong bản bàn giao cũ đã lỗi thời sau Giai đoạn 1–2. | **Đã xong (10/12 — T5):** đã lưu trữ 10 tệp cũ + `DINH_CHINH_TAI_LIEU_BAN_GIAO.md` vào `../ban_giao_heatwatch/archive/`. |
| **N11** | **Đồng ý để người dùng quyết định.** Đề xuất cụ thể: **không commit** `esp32_01_real_snapshot.csv` (lộ tọa độ thật, nhanh lỗi thời) và các `.csv` lớn trong `backend/ml/datasets/`; chỉ giữ lại script tái tạo (`fetch_historical_era5_noaa.py`, `train_lstm_v2.py`), `dataset_manifest.json`, `evaluation_metrics_v2.json` và 4 báo cáo trong git. | Bổ sung vào hạng mục **T18** chờ người dùng duyệt. |

#### B. Kiểm tra chéo code và tài liệu Claude (Mục 1 & Mục 2)

Đã đọc trực tiếp `backend/ml/real_data.py`, `backend/ml/evaluate_real_station.py`, `git diff -- backend/app.py README.md` và chạy `python -m unittest backend.test_real_data` (**16/16 PASS**).

**Điểm Claude làm rất tốt:**
- `real_data.py` và `evaluate_real_station.py` gọn, sạch, chỉ đọc MySQL, không nội suy, loại trạm mô phỏng chuẩn, trả mã thoát `2` khi thiếu dữ liệu, gắn nhãn `preliminary` khi `< 152` cửa sổ, và hỗ trợ sẵn `--model` / `--scaler` để chấm được cả `v1` lẫn `v2`.
- Đính chính bản chất `phu_hoa_tdm_45d.csv` trong Mục 1.3 và `README.md` hoàn toàn chính xác theo `fetch_local_sensor_csv.py`.

**Điểm cần bổ sung / chỉnh nhẹ ở phần Claude (C1–C4):**

| # | Vị trí | Vấn đề đối chiếu với code thực tế | Mức |
|---|---|---|---|
| **C1** | `backend/ml/evaluate_real_station.py` dòng 107 | `load_rows()` gọi `from train_model import get_db_config`, nhưng cả `evaluate_real_station.py` lẫn `train_model.py` đều **chưa gọi `env_file.load_env_file()`**. Nếu máy chạy đặt `DB_PASSWORD` trong `backend/.env` khác `"root"` (và không export ra shell), chạy trực tiếp `python backend/ml/evaluate_real_station.py` sẽ bị lỗi `Access denied` (1045). Nên gọi `load_env_file()` trước `get_db_config()`. | Trung bình |
| **C2** | `backend/app.py` dòng 706 (`GET /api/model/real-data-status`) | Endpoint mới hiện mở công khai (không cần phiên admin). Không lộ bí mật hay tọa độ, phù hợp kiểu `/api/model/metrics`, nhưng nên ghi rõ là endpoint công khai (read-only) trong Mục 2.3 để tránh nhầm là API riêng của admin. | Thấp |
| **C3** | `PROJECT_HANDOFF.md` Mục 1.2 dòng 42 | Ghi *"App Flutter có 4 tab: bản đồ, thời tiết, dự báo 5 mốc (+1h đến +5h) và tìm đường xe máy"* chưa khớp tên tab thật trong `lib/screens/dashboard_screen.dart`. Thực tế 4 tab thanh dưới là: **(1) Thời tiết** (gồm dự báo 5 mốc `+1h..+5h`), **(2) Bản đồ** (gồm tìm & dẫn đường 3 tuyến xe máy), **(3) Cảnh báo**, **(4) Cài đặt**. | Thấp |
| **C4** | `PROJECT_HANDOFF.md` Mục 4.1 dòng 120 | Ghi *"Neon không sửa README"* — thực tế Neon có thêm 1 đoạn cuối vào `README.md` lúc 21:33 nhưng sau đó đã được thay bằng bản chuẩn của Giai đoạn 1–2. Cách giữ `README.md` về 1 đầu mối duy nhất (Claude) là hợp lý; sau khi Neon xong **T4**, Claude bổ sung 1 dòng dẫn tới `backend/ml/reports/*.md` cho đầy đủ. | Ghi chú |

---

## Mục 5 — Việc cần làm tiếp và đề xuất chia việc

### 5.1. Toàn bộ việc còn lại

| # | Hạng mục | Ưu tiên | Ghi chú |
|---|---|---|---|
| T1 | Commit Giai đoạn 2 | Cao | **Xong**: `1d20e0b` (gộp cả T17 và phần dọn tài liệu của Claude) |
| T2 | Bật ESP32_01 chạy liên tục (≥ 12 giờ để dự báo, ≥ 7 ngày để đánh giá) | Cao | **Người dùng làm**, phần cứng |
| T3 | Khi đủ 152 cửa sổ: chạy `evaluate_real_station.py` cho v1 và v2, đưa kết quả thật vào README và slide | Cao | Chờ T2 |
| T4 | Sửa các báo cáo v2 theo N1–N8 và N10 | Cao | |
| T5 | Bỏ các bản sao trùng (N9), gộp `DINH_CHINH_TAI_LIEU_BAN_GIAO.md` vào tài liệu bàn giao | Thấp | Sau khi người dùng duyệt danh sách ở cuối file |
| T6 | Giai đoạn 3a: câu giải thích tuyến đường ghi "mưa 40%" trong khi dữ liệu mưa là `unknown`; app cần nói rõ lý do tuyến không được xếp hạng và tỉ lệ tuyến có dữ liệu (L5) | Trung bình | **Xong** (Claude, 11/12, gộp vào B — xem 2.6) |
| T7 | Giai đoạn 3b: dọn chú thích Open-Meteo còn sót trong app (L6); nhãn "Đỉnh điểm" luôn tô vàng kể cả khi An toàn (L7); dòng `OPEN_METEO_*` thừa trong `.env.example` (L8); tệp `backend/static/rain_routes.js` không còn được tải | Trung bình | **Xong** phần L6, L8, `rain_routes.js` (A6, 11/12). L7 **xong** 11/12 (nhãn "Đỉnh điểm" theo mức của giờ đỉnh) |
| T8 | Giai đoạn 4: giới hạn tần suất cho `/api/tts` và `/api/notify/*`; hướng dẫn chạy bằng `waitress` | Trung bình | |
| T9 | Broker MQTT riêng có xác thực, HTTPS, triển khai lên máy chủ, giới hạn CORS | Thấp | **Người dùng quyết định** |
| T10 | APK: build lại; đổi `applicationId` khỏi `com.example`; ký bằng khóa release; tắt HTTP không mã hóa khi có HTTPS; địa chỉ API mặc định đang là `10.0.2.2` | Trung bình | Build thì Claude làm, khóa ký thì người dùng giữ |
| T11 | Cập nhật slide bảo vệ (`bao_ve_do_an/`): bỏ phần Open-Meteo đã gỡ, ghi đúng nguồn dữ liệu, thêm kết quả T3 | Cao | |
| T12 | Thử trên phần cứng và điện thoại thật: micro, câu gọi, dẫn đường GPS, thông báo nền, nạp firmware | Cao | **Người dùng làm**, ghi lại kết quả thật |
| T13 | Merge `tro-ly-giong-noi` vào `main` | Thấp | **Người dùng quyết định** |
| T14 | Xóa `SMTP_*` và `APP_ADMIN_*` khỏi `backend/.env`, thu hồi mật khẩu ứng dụng Gmail | Cao | **Người dùng làm** (bí mật) |
| T15 | Ghi chú tài liệu: trạm mô phỏng vẫn dùng Open-Meteo khi chạy (giữ nguyên chức năng, chỉ sửa tài liệu) | Trung bình | **Không còn đúng**: từ 11/12 trạm mô phỏng không dùng Open-Meteo nữa (dừng khi trạm thật tắt). Neon chỉ cần sửa báo cáo v2 nếu có câu nói trạm mô phỏng dùng Open-Meteo |
| T16 | Dọn các tệp `.md` cũ theo danh sách cuối file | Thấp | **Phần của Claude đã xong** (2.4). Phần trong `../ban_giao_heatwatch/` do Neon làm (T5). |
| T17 | Nạp `backend/.env` (`load_env_file()`) trong `backend/ml/evaluate_real_station.py` trước khi kết nối MySQL (C1) và sửa mô tả 4 tab App ở Mục 1.2 (C3) | Trung bình | **Xong** (Claude, 10/12) |
| T18 | Chốt chính sách git cho `backend/ml/datasets/` và `esp32_01_real_snapshot.csv` (N11): thêm `backend/ml/datasets/*.csv` vào `.gitignore` để tránh đưa tọa độ thật & 8,5 MB CSV lên repo | Trung bình | **Người dùng quyết định**; Claude cập nhật `.gitignore` |
| T20 | Nhóm 1 (A1–A6) | Cao | **Xong** (Claude, 11/12, chưa commit) — xem 2.5 |
| T21 | Nhóm 2: B (tránh nóng, thông báo mưa trạm thật), C (trạm mô phỏng), D (nơi không có trạm, bán kính 3 km), E (thang NOAA, Telegram/Zalo 41 °C) | Cao | **Xong** (Claude, 11/12, chưa commit) — xem 2.6 |
| T22 | Commit Nhóm 1 + 2 | Cao | **Người dùng duyệt** trước |
| T23 | Nạp firmware mới lên ESP32_01 (thang NOAA trên OLED; bỏ UV) | Cao | **Xong** (Claude nạp qua USB 11/12; người dùng nhìn OLED) |
| T24 | Sửa slide bảo vệ theo danh sách 5.3 | Cao | **Neon** (`bao_ve_do_an/`) |
| T25 | `tool/check_rain_routes_ui.py` kiểm tra khung tìm đường trên web đã bỏ: xóa hoặc lưu trữ | Thấp | **Xong** (xóa, 11/12) |
| T26 | Tuyến đường ưu tiên trạm thật (a); web 5 màu cho 5 mức (b) | Thấp | **Xong** (11/12) — xem 2.7 |
| T27 | Xem bằng mắt trên Chrome (sáng/tối): màu 5 mức, nhãn "Đỉnh điểm", SSE bỏ trạm mô phỏng | Trung bình | **Xong** (11/12, xem 2.8) |
| T28 | Cài APK lên điện thoại; thử micro, câu gọi, dẫn đường GPS, thông báo nền | Cao | **Người dùng** (adb không thấy máy) |
| T29 | Sửa `tool/check_flutter.ps1 release-apk` (lỗi Gradle "parent is null") | Thấp | Claude |
| T30 | Câu "Chưa tải được thông tin thời tiết" khi không có trạm trong 3 km → nói rõ "chưa có trạm đo gần vị trí này" | Thấp | Claude |
| T31 | Tài khoản người dùng (chỉ cho Telegram/Zalo): đăng ký, đăng nhập, quên mật khẩu, admin Người dùng | Cao | **Xong, chưa commit** (Claude, 12/12) — xem 2.10 |
| T32 | Thử tài khoản trên điện thoại thật + bot thật gửi mã đặt lại mật khẩu | Trung bình | **Người dùng** |
| T34 | Trợ lý dùng Gemini (gói miễn phí) thay Claude, cùng nghiệp vụ và `_enforce` | Cao | **Xong, chưa commit** (12/12) — xem 2.11 |
| T35 | Lấy khóa Gemini, điền `.env`, chạy `tool/eval_assistant.py` với `gemini-3.5-flash-lite` và `gemini-3.8-flash`, đưa tỉ lệ đúng vào slide | Cao | **Người dùng** lấy khóa; chạy script |
| T33 | Có xóa bảng cũ `app_users`, `app_sessions` và tệp `backend/instance/notify_subscribers.json` không | Thấp | **Người dùng** quyết định |
| T19 | Đóng gói lại `../ban_giao_heatwatch/HeatWatch_Source_Handover.zip` sau khi hoàn tất T1, T4, T6, T7, T8 để bản ZIP phản ánh đúng code mới nhất (bản hiện tại đang ở `9a809d4`) | Thấp | Neon thực hiện sau khi các giai đoạn code ổn định |

### 5.2. Chia việc, tránh hai bên sửa trùng tệp

| Hạng mục | Người phụ trách | Thư mục/tệp được phép sửa |
|---|---|---|
| T1, T6, T7, T8, T10 (build), T17, T18 (`.gitignore`), T3 (chạy script và cập nhật README) | **Claude** | `backend/*.py` (trừ hai script v2 của Neon), `backend/static/`, `backend/templates/`, `backend/ml/real_data.py`, `backend/ml/evaluate_real_station.py`, `backend/ml/ml_service.py`, `backend/test_*.py`, `lib/`, `test/`, `android/`, `tool/`, `.gitignore`, `README.md`, `TIEN_DO_DU_AN.md`, `CLAUDE.md`, `NGHIEP_VU_TRO_LY.md`, `backend/.env.example` |
| T4, T15 (phần báo cáo ML), T5, T16 (phần tệp bàn giao & archive), T19 (đóng gói lại ZIP), kết quả v2 trong T3 (chỉ phần báo cáo) | **Neon** | `backend/ml/train_lstm_v2.py`, `backend/ml/fetch_historical_era5_noaa.py`, `backend/ml/datasets/`, `backend/ml/reports/`, `backend/ml/v2_era5_land/`, `../ban_giao_heatwatch/` |
| T11 (slide) | **Neon** soạn; Claude chỉ góp ý trong file này | `bao_ve_do_an/` |
| Mục 3, 4.2 và cột duyệt của Neon ở bảng cuối file này | **Neon** | Chỉ các mục đó trong `PROJECT_HANDOFF.md` |
| Mục 1, 2, 4.1 và 5 của file này | **Claude** | Chỉ các mục đó trong `PROJECT_HANDOFF.md` |
| T2, T9, T12, T13, T14, duyệt T18, khóa ký APK | **Người dùng** | `backend/.env`, phần cứng, máy chủ, git merge |

> **Xác nhận từ Neon:** Đồng ý hoàn toàn với ranh giới thư mục/tệp ở bảng trên. Neon chỉ sửa trong phạm vi `backend/ml/{fetch_historical_era5_noaa.py, train_lstm_v2.py, datasets/, reports/, v2_era5_land/}`, `../ban_giao_heatwatch/` và `bao_ve_do_an/`; không đụng vào `README.md`, `backend/*.py` runtime, `lib/` hay `test/` để tránh xung đột với Claude.

Các tệp không ai sửa nếu chưa thống nhất: `backend/ml/heat_index_lstm.keras`, `scaler.pkl` (mô hình đang chạy), `backend/ml/train_model.py`, `backend/ml/phu_hoa_tdm_45d.csv`, `firmware/`, cấu trúc bảng MySQL. *(11/12: người dùng cho phép riêng việc sửa `getWarning` trong firmware theo thang NOAA; `HUONG_DAN_CHAY.md` do Claude sửa theo yêu cầu người dùng.)*

### 5.3. Danh sách chỗ slide cần sửa (cho Neon, `bao_ve_do_an/`)

Claude không mở hay sửa slide. Đây là các nội dung code đã đổi, slide phải khớp. Neon cần dò toàn bộ `Bao_Cao_Bao_Ve_Do_An.pptx`, ghi chú lời nói từng slide, `cong_cu/tao_slide.js` và các ảnh chụp màn hình:

1. **Thang mức nóng bức:** thay mọi chỗ "32 °C cảnh báo / 38 °C cực kỳ nguy hiểm", "Mát mẻ / Nóng bức / Rất nóng" bằng thang **NOAA / National Weather Service**: dưới 27 °C An toàn; 27–32 Thận trọng; 32–41 Rất thận trọng; 41–54 Nguy hiểm; từ 54 Cực kỳ nguy hiểm. Ghi nguồn NOAA/NWS. Ngưỡng hành động: tab Cảnh báo/chuông/thông báo nền từ 32 °C; Telegram/Zalo từ 41 °C (`ALERT_HEAT_INDEX`). OLED trên firmware cũng theo thang này (sau khi nạp).
2. **"Tìm đường tránh mưa" → "Tìm đường tránh nóng":** xếp hạng tuyến chỉ theo chỉ số nóng bức, không còn trọng số "nóng bức 60 % + mưa 40 %". Mưa chỉ là thông báo khi trạm thật trong 2 km quanh tuyến đang ghi nhận mưa.
3. **LSTM không dự báo mưa:** chỉ dự báo chỉ số nóng bức 5 giờ tới. Bỏ mọi câu "dự báo mưa", "khả năng mưa", "xác suất mưa" (kể cả ảnh chụp app có ô "Khả năng mưa", cần chụp lại).
4. **Trạm mô phỏng:** dừng gửi khi trạm thật tắt (không có số mới trong 2 phút); không còn lấy Open-Meteo hay số mặc định. Không vào cảnh báo/Telegram/Zalo/thông báo mưa trên tuyến; luôn ghi "Trạm mô phỏng NN".
5. **Open-Meteo đã gỡ khỏi thời gian chạy** (thời tiết, tìm đường, trạm mô phỏng). Open-Meteo chỉ còn là nguồn **tạo tệp huấn luyện** `phu_hoa_tdm_45d.csv` (dữ liệu mô phỏng, xem 1.3).
6. **Thời tiết một nơi:** chỉ có khi có trạm trong 3 km; không có thì "Chưa có trạm đo gần <nơi>". Không nói "xem thời tiết bất kỳ đâu".
7. **Tìm đường chỉ có trên app Flutter**, không có trên website.
8. **Số test:** backend 399, Flutter 271 (+2 bỏ qua) tại 12/12; cập nhật lại nếu slide có số test cũ.
9. **Tài khoản người dùng (12/12):** app vẫn dùng không cần đăng nhập; **chỉ nhận cảnh báo Telegram/Zalo cần tài khoản** (số điện thoại + mật khẩu, không email/họ tên/tuổi). Nếu slide hay lời nói còn "đăng ký bằng email", "hồ sơ người dùng có năm sinh", "kết nối theo máy" thì sửa. Có thể thêm 1 ý bảo mật: mật khẩu băm (werkzeug), token phiên 30 ngày lưu hash, chặn 15 phút sau 10 lần sai, số điện thoại che trên trang quản trị.
10. **Quên mật khẩu:** mã 6 số do bot Telegram/Zalo gửi (không có SMS OTP), hoặc quản trị viên đặt mật khẩu tạm.

---

## Danh sách tệp .md thừa, đề xuất xóa hoặc lưu trữ

Cập nhật 10/12: Claude đã lưu trữ các tệp được ghi [ĐỒNG Ý] nằm trong repo và tệp `TONG_KET…` ngoài repo (xem 2.4). Các tệp trong `../ban_giao_heatwatch/` chờ Neon xử lý (T5).

| Tệp | Đề xuất | Lý do | Neon duyệt |
|---|---|---|---|
| `../ban_giao_heatwatch/docs/DATA_QUALITY_REPORT.md`, `DATA_SOURCE_DOCUMENTATION.md`, `LSTM_TRAINING_REPORT.md`, `MODEL_EVALUATION_REPORT.md` | **Xóa** | Bản sao giống hệt `backend/ml/reports/` (N9) | **[ĐỒNG Ý — Đã xóa 10/12]** Chỉ giữ bản gốc duy nhất tại `backend/ml/reports/`. |
| `../ban_giao_heatwatch/docs/PROJECT_OVERVIEW.md`, `FEATURE_LIST.md`, `CODE_STRUCTURE.md`, `DATABASE_DOCUMENTATION.md`, `API_DOCUMENTATION.md`, `SYSTEM_WORKFLOW.md`, `AI_MODEL_DOCUMENTATION.md`, `KNOWN_ISSUES.md`, `SETUP_GUIDE.md`, `HANDOVER_FOR_AI.md` | **Lưu trữ** (ví dụ `ban_giao_heatwatch/archive/`) | Đã gộp vào file này; còn nhiều chỗ sai (N2, N3, N10). Giữ lại để tra cứu chi tiết API và cơ sở dữ liệu. | **[ĐỒNG Ý — Đã chuyển sang `ban_giao_heatwatch/archive/` 10/12]** Đặt `PROJECT_HANDOFF.md` làm nguồn chuẩn duy nhất. |
| `../ban_giao_heatwatch/docs/DINH_CHINH_TAI_LIEU_BAN_GIAO.md` | **Lưu trữ** | Nội dung đã nằm trong Mục 1.3 và 4.1 | **[ĐỒNG Ý — Đã chuyển sang `ban_giao_heatwatch/archive/` 10/12]** Lưu cùng 10 tệp gốc để giữ ngữ cảnh đính chính. |
| `../TONG_KET_KIEM_TRA_CODE_VA_TEST_THIET_BI.md` | **Lưu trữ** | Báo cáo ngày 05/12, nằm ngoài repo, còn nhắc Open-Meteo và UV | **[ĐỒNG Ý]** — Lưu trữ làm lịch sử đối chiếu, không dùng làm tài liệu hiện hành. |
| `BAO_CAO_TINH_TRANG.md` | **Lưu trữ** | Báo cáo ngày 05/12, có 8 chỗ nhắc Open-Meteo đã lỗi thời; đã được thay bằng `TIEN_DO_DU_AN.md` và file này | **[ĐỒNG Ý]** — Lưu trữ (ví dụ `docs_archive/` hoặc `ban_giao_heatwatch/archive/`). |
| `BAO_CAO_KIEM_THU_LUONG.md` | **Lưu trữ** | Biên bản thử luồng ngày 07/12 (commit `aba5e75`), có giá trị làm bằng chứng nhưng mô tả còn Open-Meteo | **[ĐỒNG Ý]** — Lưu trữ, giữ nguyên làm bằng chứng kiểm thử mốc 07/12. |
| `KIEM_THU_THIET_BI_AO.md` | **Lưu trữ** | Biên bản nghiệm thu trạm ảo ngày 03/12, dùng tên "trạm ảo" cũ; có giá trị làm bằng chứng | **[ĐỒNG Ý]** — Lưu trữ, giữ nguyên làm bằng chứng nghiệm thu mốc 03/12. |
| `HUONG_DAN_CHAY.md` | **Giữ, sửa 2 chỗ nhắc Open-Meteo**, hoặc gộp vào README | Trùng một phần với README mục chạy hệ thống | **[GIỮ LẠI - sửa 2 chỗ Open-Meteo]** — Tiện cho sinh viên/giảng viên mở riêng hướng dẫn chạy nhanh không cần lướt toàn bộ `README.md` dài. |
| `KET_NOI_LARAGON.md` | Giữ, hoặc gộp vào README | Ngắn, vẫn đúng | **[GIỮ LẠI - ngắn gọn, đúng thực tế]** — Chỉ 3 KB, hướng dẫn riêng cổng MySQL `3307` của Laragon rất dễ tra cứu nhanh. |
| `README.md`, `TIEN_DO_DU_AN.md`, `CLAUDE.md`, `NGHIEP_VU_TRO_LY.md`, `QUAN_TRI.md`, `firmware/README.md`, `backend/ml/reports/*.md` (sau khi sửa theo N1–N8) | **Giữ** | Đang dùng và đúng với code | **[ĐỒNG Ý]** — Giữ toàn bộ (bổ sung giữ luôn `PROJECT_HANDOFF.md` làm tài liệu điều phối chung). |
| `ios/Runner/Assets.xcassets/LaunchImage.imageset/README.md` | **Giữ** | Tệp mẫu của Flutter | **[ĐỒNG Ý]** — Không xóa tài nguyên mặc định của Flutter. |
