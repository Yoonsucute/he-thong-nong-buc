# MODEL EVALUATION REPORT — BÁO CÁO ĐÁNH GIÁ & SO SÁNH MÔ HÌNH LSTM

**Ngày đánh giá:** 10/12/2026 (`2026-12-10T21:31:09+07:00`, đính chính học thuật cùng ngày theo đối soát chéo)  
**Nguồn số liệu gốc:** `backend/ml/v2_era5_land/evaluation_metrics_v2.json`  
**Quyết định triển khai:** **GIỮ NGUYÊN mô hình đang chạy (`LSTM v1` — `heat_index_lstm.keras`), CHƯA thay thế bằng `LSTM v2`** để bảo đảm tính ổn định cho hệ thống cho tới khi thu thập đủ dữ liệu cảm biến thật `ESP32_01` (`≥ 152` cửa sổ 17 giờ liên tục ≈ 7 ngày) và đánh giá đối đầu trực tiếp bằng `backend/ml/evaluate_real_station.py`. *(Không kết luận `v1` đã thắng trên dữ liệu đo thực tế, vì Benchmark 2 dưới đây thực chất là dữ liệu mô phỏng Open-Meteo + AR(1)).*

---

## 1. Benchmark 1 — Trên tập Test ERA5-Land 2026 (`6.462` cửa sổ: `10/03/2026 → 05/12/2026`)

### 1.1. Kết quả tổng thể 5 giờ
| Mô hình | MAE (°C) | RMSE (°C) | $R^2$ | Tỷ lệ sai số ≤ 1,0°C | Tỷ lệ sai số ≤ 1,5°C | Tỷ lệ sai số ≤ 2,0°C |
|---|---:|---:|---:|---:|---:|---:|
| **Persistence** ($\hat{y}_{t+k} = y_t$) | 2,5963 | 3,5758 | 0,2957 | 35,39% | 45,66% | 53,68% |
| **LSTM v1 (đang chạy)** | 1,6489 | 2,3009 | 0,7084 | 44,44% | 60,02% | 71,37% |
| **LSTM v2 (5 năm ERA5-Land)** | **1,4873** | **2,0121** | **0,7770** | **46,86%** | **61,07%** | **72,41%** |

### 1.2. Chi tiết theo từng mốc dự báo `+1h → +5h` (ERA5-Land Test 2026)

| Mốc | Persistence MAE / RMSE / $R^2$ | LSTM v1 MAE / RMSE / $R^2$ | LSTM v2 (ERA5) MAE / RMSE / $R^2$ | Nhận xét trung thực |
|---|---|---|---|---|
| **`+1h`** | `0,9920` / `1,3832` / `0,8946` | **`0,8711` / `1,1787` / `0,9235`** | `0,9808` / `1,3250` / `0,9033` | v2 nhỉnh hơn Persistence nhưng **kém v1 ở `+1h`** (`0,98` vs `0,87 °C`) |
| **`+2h`** | `1,8568` / `2,4795` / `0,6614` | `1,3576` / `1,7824` / `0,8250` | **`1,3134` / `1,7146` / `0,8381`** | **v2 tốt nhất**, vượt xa Persistence |
| **`+3h`** | `2,6618` / `3,4493` / `0,3447` | `1,7520` / `2,3015` / `0,7083` | **`1,5540` / `2,0402` / `0,7707`** | **v2 tốt nhất** (`R² = 0,7707` vs Persistence `0,3447`) |
| **`+4h`** | `3,4012` / `4,3035` / `-0,0200` | `2,0463` / `2,7303` / `0,5894` | **`1,7457` / `2,3088` / `0,7064`** | **v2 tốt nhất**; Persistence suy giảm thành $R^2$ âm |
| **`+5h`** | `4,0699` / `5,0452` / `-0,4019` | `2,2173` / `3,0252` / `0,4959` | **`1,8428` / `2,4608` / `0,6665`** | **v2 tốt nhất**, giảm MAE `54,7%` so với Persistence |

> **Lưu ý giới hạn chưa kiểm chứng về trùng lặp thời gian của `LSTM v1` trên Benchmark 1:** Kho mã nguồn hiện không chứa tệp dữ liệu gốc của `279.660` giờ dùng để pre-train `LSTM v1`, nên **không xác minh được khoảng thời gian phủ sóng** của tập pre-train đó. Nếu tập dữ liệu nền của `v1` có chứa giai đoạn năm 2026, `v1` có thể đã gián tiếp "nhìn thấy" vùng thời gian của tập test ERA5-Land 2026. Do đó, phép so sánh `v1` vs `v2` tại Benchmark 1 mang giới hạn chưa kiểm chứng được về rò rỉ thời gian (trong khi `v2` được chứng minh 100% chia tập theo thời gian trên giờ gốc, không rò rỉ).

---

## 2. Benchmark 2 — Trên tập đối chứng MÔ PHỎNG Phú Hòa 45 ngày (`phu_hoa_tdm_45d.csv`, `213` mẫu test cuối)

> **Cảnh báo bản chất dữ liệu & giới hạn rò rỉ ranh giới:**
> 1. **Dữ liệu mô phỏng, KHÔNG phải đo thật:** `phu_hoa_tdm_45d.csv` (`1.080` giờ, `16/10/2026 → 30/11/2026`) được sinh bởi `backend/ml/fetch_local_sensor_csv.py` từ **Open-Meteo cộng dao động AR(1) mô phỏng** (chỉ gắn nhãn `ESP32_01`), **không phải số liệu đo từ cảm biến SHT31 thật**.
> 2. **Lợi thế miền sẵn có của `LSTM v1`:** Vì `LSTM v1` vốn được fine-tune trực tiếp trên chính phân phối mô phỏng của tệp này, kết quả `v1` tốt hơn ở bảng dưới **không được hiểu là bằng chứng `v1` tốt hơn `v2` trên cảm biến thật ngoài hiện trường**.
> 3. **Rò rỉ nhẹ ~16 giờ tại ranh giới 80/20:** Để đối chiếu 1–1 trên đúng `213` mẫu test của `evaluation_metrics.json`, nhánh phụ này (dòng 255 `train_lstm_v2.py`) giữ cùng cách chia 80/20 sau khi tạo cửa sổ trượt như `train_model.py` (dòng 263). Cách chia này làm khoảng `16` giờ ở ranh giới vừa thuộc đáp án mẫu train cuối vừa thuộc đầu vào mẫu test đầu — đây là giới hạn rò rỉ nhẹ mà cả `v1` và `v2` đều cùng chịu trên tập đối chứng phụ này.

### 2.1. Kết quả tổng thể 5 giờ
| Mô hình | MAE (°C) | RMSE (°C) | $R^2$ | Tỷ lệ sai số ≤ 1,0°C | Tỷ lệ sai số ≤ 1,5°C | Tỷ lệ sai số ≤ 2,0°C |
|---|---:|---:|---:|---:|---:|---:|
| **Persistence** | 2,8192 | 3,8573 | 0,0939 | 32,30% | 43,38% | 52,11% |
| **LSTM v1 (đang chạy — Pre-train 279.660h + FT trên tập mô phỏng)** | **1,9041** | **2,5201** | **0,6132** | **35,02%** | **50,89%** | **64,04%** |
| **LSTM v2 Zero-shot (ERA5-Land 5 năm)** | 2,4409 | 3,2795 | 0,3450 | 30,33% | 42,91% | 54,18% |
| **LSTM v2 Fine-tuned (ERA5-Land → FT 723 train / 128 val trong 851 cửa sổ)** | 2,2168 | 2,6976 | 0,5568 | 24,79% | 37,93% | 52,30% |

### 2.2. Chi tiết theo từng mốc dự báo `+1h → +5h` (Tập mô phỏng Phú Hòa 45 ngày — 213 mẫu test)

| Mốc | Persistence (MAE / RMSE / $R^2$) | LSTM v1 đang chạy (MAE / RMSE / $R^2$) | LSTM v2 Zero-shot (MAE / RMSE / $R^2$) | LSTM v2 Fine-tuned (MAE / RMSE / $R^2$) |
|---|---|---|---|---|
| **`+1h`** | `1,3141` / `1,8012` / `0,8000` | **`1,2188` / `1,6445` / `0,8333`** | `1,4476` / `1,8690` / `0,7847` *(kém Persistence)* | `1,6532` / `1,9956` / `0,7545` *(kém Persistence)* |
| **`+2h`** | `2,1662` / `2,9258` / `0,4754` | **`1,7212` / `2,2634` / `0,6861`** | `2,0381` / `2,6554` / `0,5679` | `2,0654` / `2,4840` / `0,6219` |
| **`+3h`** | `2,9052` / `3,8160` / `0,1151` | **`2,0467` / `2,6484` / `0,5738`** | `2,5611` / `3,3250` / `0,3282` | `2,3034` / `2,8123` / `0,5194` |
| **`+4h`** | `3,5606` / `4,5661` / `-0,2625` | **`2,1671` / `2,8240` / `0,5171`** | `3,0123` / `3,8736` / `0,0914` | `2,5163` / `3,0140` / `0,4499` |
| **`+5h`** | `4,1502` / `5,2132` / `-0,6384` | **`2,3669` / `2,9898` / `0,4611`** | `3,1451` / `4,1437` / `-0,0351` | `2,5457` / `3,0396` / `0,4430` |

---

## 3. Phân tích trung thực & Kết luận quyết định mô hình

1. **Khi đánh giá trong cùng miền dữ liệu tái phân tích ERA5-Land (`6.462` mẫu năm 2026 — không rò rỉ):**
   - `LSTM v2` học rất tốt động học chuỗi thời gian 5 năm của ERA5-Land (`MAE = 1,4873 °C`, `RMSE = 2,0121 °C`, `R² = 0,7770`), vượt xa `Persistence` (`MAE = 2,5963 °C`, `R² = 0,2957`) và vượt `LSTM v1` ở tổng thể cùng các mốc `+2h..+5h` (lưu ý giới hạn chưa rõ khoảng thời gian tập pre-train của `v1`).
2. **Khi đánh giá trên tập mô phỏng Phú Hòa 45 ngày (`213` mẫu test của `phu_hoa_tdm_45d.csv` — Open-Meteo + AR(1)):**
   - **Cả `LSTM v2 Zero-shot` lẫn `LSTM v2 Fine-tuned` đều cho sai số cao hơn `LSTM v1`** ở cả 5 mốc (`MAE 2,44` & `2,22 °C` so với `v1 = 1,90 °C`; đặc biệt ở mốc `+1h`, cả hai bản v2 thậm chí **không thắng được Persistence `1,31 °C`**).
   - **Nguyên nhân kỹ thuật:**
     - `LSTM v1` có lợi thế miền vì đã được tinh chỉnh trực tiếp trên chính phân phối mô phỏng Open-Meteo + AR(1) của tệp này, cùng với biểu diễn nền học từ `279.660` giờ.
     - Dữ liệu tái phân tích lưới ERA5-Land (`~10 km`) trơn và mát hơn so với chuỗi có nhiễu AR(1) mô phỏng dao động điểm đo.
     - Phép so sánh trên tệp mô phỏng này chỉ mang ý nghĩa kiểm tra độ tương thích và hành vi chuyển miền; **không thể dùng để kết luận mô hình nào tốt hơn trên phần cứng SHT31 thật**.
3. **Đánh giá trên cảm biến thật `ESP32_01`:**
   - Hiện `ESP32_01` mới có `40` giờ hợp lệ rời rạc (chuỗi liên tục dài nhất `6` giờ < `17` giờ tối thiểu), nên **chưa đủ điều kiện tính MAE/RMSE/R² dự báo `+1h..+5h` trên `ESP32_01`** (chưa có bằng chứng thực nghiệm trên trạm thật cho cả `v1` lẫn `v2`).
4. **Quyết định kỹ thuật cuối cùng:**
   - **GIỮ NGUYÊN `LSTM v1` (`backend/ml/heat_index_lstm.keras`)** đang phục vụ trong Backend sản xuất theo nguyên tắc bảo toàn ổn định (không thay mô hình khi chưa có kết quả kiểm định thắng thuyết phục trên cảm biến thật).
   - Lưu riêng `LSTM v2` và `LSTM v2 Fine-tuned` trong `backend/ml/v2_era5_land/` làm phiên bản nghiên cứu/so sánh; chỉ xem xét chuyển đổi khi `ESP32_01` thu thập đủ `≥ 152` cửa sổ 17 giờ liên tục (~7 ngày) và chạy kiểm định đối đầu trực tiếp bằng:
     - `python backend/ml/evaluate_real_station.py --device ESP32_01` (cho `v1`)
     - `python backend/ml/evaluate_real_station.py --device ESP32_01 --model backend/ml/v2_era5_land/heat_index_lstm_v2.keras --scaler backend/ml/v2_era5_land/scaler_v2.pkl` (cho `v2`).

---

## 4. Giới hạn của mô hình hiện tại
- **Rủi ro lệch miền chuẩn hóa (`scaler_v2.pkl`):** Bộ chuẩn hóa `scaler_v2.pkl` học trên dải `17,9–43,3 °C` của ERA5-Land vốn mát hơn điểm đo thực tế khoảng `3–5 °C`. Khi chạy `v2` trên `ESP32_01`, các mốc nóng cực trị có thể vượt biên `43,3 °C` khiến mô hình phải ngoại suy; cần theo dõi trực tiếp khi kiểm định ở T3.
- **Giới hạn dữ liệu nền & rò rỉ ranh giới trên tập phụ:** Không xác minh được khung thời gian của `279.660` giờ pre-train `v1` (có nguy cơ trùng năm 2026 ở Benchmark 1), và nhánh phụ 45 ngày có rò rỉ nhẹ `~16` giờ ranh giới do chia 80/20 trên cửa sổ trượt.
- **Đặc trưng đầu vào:** Chỉ dự báo đơn biến `heat_index` (chưa đưa thêm bức xạ mặt trời, tốc độ gió, lượng mưa hay đặc trưng tuần hoàn giờ trong ngày `sin/cos(hour)`).
- **Thiếu dữ liệu kiểm định hiện trường:** Chưa có đủ dữ liệu liên tục nhiều ngày từ cảm biến thật `ESP32_01` đặt ngoài trời có nhật ký đo rõ ràng.
- **Lưu ý học thuật:** **Không** diễn giải $R^2$ (ví dụ `0,7770` hoặc `0,8333`) là phần trăm độ chính xác; chỉ dùng tỷ lệ đạt ngưỡng sai số (ví dụ `≤ 1,0 °C`, `≤ 1,5 °C`, `≤ 2,0 °C`) khi nêu rõ ngưỡng đi kèm.
