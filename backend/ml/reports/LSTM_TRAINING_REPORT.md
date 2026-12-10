# LSTM TRAINING REPORT — BÁO CÁO HUẤN LUYỆN MÔ HÌNH LSTM v2

**Ngày huấn luyện:** 10/12/2026 (`2026-12-10T21:31:09+07:00`, đính chính học thuật cùng ngày theo đối soát chéo)  
**Kịch bản huấn luyện:** `backend/ml/train_lstm_v2.py`  
**Thời gian huấn luyện:** `286,48` giây (~4 phút 46 giây, CPU Windows TensorFlow)  
**Trạng thái mô hình sản xuất cũ (`heat_index_lstm.keras`):** **GIỮ NGUYÊN 100%, KHÔNG GHI ĐÈ (`active_production_model_modified = false`)**.

---

## 1. Dữ liệu & Chiến lược chia tập chống rò rỉ (Zero Leakage)

Để tuyệt đối không có bất kỳ mốc giờ nào bị dùng chung giữa các tập qua cửa sổ trượt 17 giờ, chuỗi giờ gốc (`43.183` giờ từ `phu_hoa_era5_land_2022_2026.csv`) được **chia theo đúng thứ tự thời gian TRƯỚC khi tạo cửa sổ trượt**:

| Tập dữ liệu | Tỷ lệ | Thời gian bắt đầu → kết thúc (UTC+7) | Số giờ gốc | Số cửa sổ (`12h → 5h`) | Vai trò |
|---|---:|---|---:|---:|---|
| **Train** | 70% | `2022-01-01 00:00` → `2025-06-13 11:00` | `30.228` | **`30.212`** | Học trọng số & **fit `MinMaxScaler` duy nhất trên tập này** |
| **Validation** | 15% | `2025-06-13 12:00` → `2026-03-10 08:00` | `6.477` | **`6.461`** | Theo dõi `val_loss`, điều chỉnh `ReduceLROnPlateau` & `EarlyStopping` |
| **Test** | 15% | `2026-03-10 09:00` → `2026-12-05 06:00` | `6.478` | **`6.462`** | Đánh giá cuối cùng độc lập (hoàn toàn nằm ở tương lai năm 2026) |

- **Thông số chuẩn hóa học CHỈ từ tập Train (`scaler_v2.pkl`):**
  - `MinMaxScaler(feature_range=(0, 1))`
  - `data_min = 17,9 °C`, `data_max = 43,3 °C`.
  - **Lưu ý rủi ro lệch miền chuẩn hóa (Domain Shift / Extrapolation):** `scaler_v2.pkl` được fit hoàn toàn trên lưới tái phân tích ERA5-Land — vốn có biên độ mượt và thường mát hơn `3–5 °C` so với điểm đo cục bộ (xem `DATA_QUALITY_REPORT.md`). Nếu đưa `LSTM v2` chạy trực tiếp trên cảm biến thật `ESP32_01` và chỉ số nóng bức vượt biên trên `43,3 °C`, giá trị sau chuẩn hóa sẽ lớn hơn `1,0`, buộc mô hình phải ngoại suy ngoài miền học. Cần kiểm định trực tiếp rủi ro này trên dữ liệu thật bằng `evaluate_real_station.py --device ESP32_01 --model backend/ml/v2_era5_land/heat_index_lstm_v2.keras --scaler backend/ml/v2_era5_land/scaler_v2.pkl` khi đủ dữ liệu (T3).

---

## 2. Kiến trúc mô hình & Siêu tham số (Tương thích 100% với `ml_service.py`)

Giữ nguyên kiến trúc của mô hình hiện tại để bảo đảm khả năng tương thích trực tiếp với Backend mà không cần thay đổi API hay Database:

| Thành phần | Cấu hình |
|---|---|
| Đầu vào (`Input`) | `(12, 1)` — 12 giờ liên tiếp `heat_index` đã chuẩn hóa |
| Lớp 1 | `LSTM(units=64, return_sequences=True)` |
| Lớp 2 | `Dropout(0.2)` |
| Lớp 3 | `LSTM(units=32, return_sequences=False)` |
| Lớp 4 | `Dropout(0.2)` |
| Lớp 5 | `Dense(units=16, activation="relu")` |
| Đầu ra (`Output`) | `Dense(units=5)` — dự báo 5 mốc `+1h, +2h, +3h, +4h, +5h` |
| Hàm mất mát | `mean_squared_error` (MSE) |
| Bộ tối ưu | `Adam(lr=1e-3)` + `ReduceLROnPlateau(factor=0.5, patience=3, min_lr=1e-5)` |
| Dừng sớm | `EarlyStopping(monitor="val_loss", patience=6, restore_best_weights=True)` |
| Batch size / Epochs | `batch_size = 64`, `max_epochs = 40`, `shuffle = False`, `seed = 42` |

---

## 3. Diễn biến hội tụ quá trình huấn luyện

### 3.1. Huấn luyện chính `LSTM v2` (5 năm ERA5-Land)
- Chạy đủ `40/40` epoch, `val_loss` giảm mượt mà và ổn định không quá khớp:
  - Epoch 1: `loss = 0,0254`, `val_loss = 0,0161` (`lr = 1e-3`)
  - Epoch 11: `loss = 0,0075`, `val_loss = 0,0108` (`lr = 5e-4`)
  - Epoch 20: `loss = 0,0063`, `val_loss = 0,0067` (`lr = 2,5e-4`)
  - Epoch 24: `loss = 0,0058`, `val_loss = 0,0054` (`lr = 1,25e-4`)
  - Epoch 28–40: `loss = 0,0053`, **`best_val_loss = 0,005066`** (`lr` hạ dần về `1e-5`).
- Lưu tách biệt tại:
  - `backend/ml/v2_era5_land/heat_index_lstm_v2.keras`
  - `backend/ml/v2_era5_land/scaler_v2.pkl`

### 3.2. Thử nghiệm Fine-tune `LSTM v2 Fine-tuned` trên tập mô phỏng Phú Hòa 45 ngày (`phu_hoa_tdm_45d.csv`)
- **Bản chất dữ liệu:** `phu_hoa_tdm_45d.csv` (`1.080` giờ, `16/10/2026 → 30/11/2026`) là **dữ liệu mô phỏng từ Open-Meteo cộng dao động AR(1)** do `backend/ml/fetch_local_sensor_csv.py` sinh ra (gắn nhãn `ESP32_01`), **KHÔNG phải dữ liệu đo thật từ cảm biến SHT31**. Mục đích nhánh thử nghiệm này chỉ nhằm so sánh đối chứng kỹ thuật trên cùng tệp mà `LSTM v1` từng dùng để fine-tune.
- **Chi tiết chia mẫu & cấu hình:** Khởi tạo từ `heat_index_lstm_v2.keras`, giữ nguyên `scaler_v2.pkl`. Từ `1.064` cửa sổ trượt 17 giờ, lấy `851` cửa sổ đầu (80%) làm phần huấn luyện và `213` cửa sổ cuối (20%) làm tập kiểm thử đối chứng. Trong `851` cửa sổ đầu, **`723` cửa sổ (85%, `ft_split = int(851 * 0.85)`) được dùng để cập nhật trọng số (`train`)** và **`128` cửa sổ (15%) làm tập thẩm định nội bộ (`val`)** (`Adam lr = 3e-4`, `batch_size = 16`, `EarlyStopping patience = 5`).
- **Giới hạn rò rỉ nhẹ tại ranh giới của nhánh phụ 45 ngày:** Khác với luồng chính 5 năm ERA5-Land ở Mục 1 (chia trên giờ gốc TRƯỚC khi tạo cửa sổ → **0 giờ rò rỉ**), nhánh phụ `phu_hoa_tdm_45d.csv` (dòng 255 của `train_lstm_v2.py`) chia 80/20 trên các cửa sổ trượt chồng lấp nhằm giữ khớp đúng `213` mẫu test của `train_model.py` (dòng 263) và `evaluation_metrics.json`. Do đó có khoảng **16 giờ ranh giới** vừa nằm ở phần đáp án của mẫu train cuối vừa nằm ở phần đầu vào của mẫu test đầu (cả `v1` và `v2` đều chịu chung giới hạn này). Khi có dữ liệu thật `ESP32_01`, việc đánh giá sẽ chia theo khối thời gian rời hoặc dùng tập test hoàn toàn tách biệt.
- Dừng sớm ở **Epoch 23** (`best val_loss = 0,0108` tại Epoch 18).
- Lưu tách biệt tại: `backend/ml/v2_era5_land/heat_index_lstm_v2_finetuned.keras`.

---

## 4. Tệp đầu ra & Bảo toàn khả năng khôi phục
- Mô hình cũ đang chạy: `backend/ml/heat_index_lstm.keras` + `backend/ml/scaler.pkl` (**không bị sửa đổi**).
- Phiên bản mới tách biệt: `backend/ml/v2_era5_land/` (`heat_index_lstm_v2.keras`, `scaler_v2.pkl`, `heat_index_lstm_v2_finetuned.keras`, `evaluation_metrics_v2.json`).
