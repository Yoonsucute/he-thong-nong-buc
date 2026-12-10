# DATA QUALITY REPORT — BÁO CÁO KIỂM TRA CHẤT LƯỢNG DỮ LIỆU

**Ngày kiểm tra:** 10/12/2026 (`2026-12-10T21:20:59+07:00`, bổ sung phân tách tọa độ `ESP32_01` cùng ngày)  
**Công thức Heat Index áp dụng:** `backend/ml/ml_service.py::calculate_heat_index(T, R)` (Steadman + Rothfusz, làm tròn 0,1 °C — đồng nhất 100% với Backend & App, không sửa đổi công thức).

---

## 1. Kiểm tra chất lượng bộ dữ liệu chính: ERA5-Land Phú Hòa (`phu_hoa_era5_land_2022_2026.csv`)

| Tiêu chí kiểm tra | Kết quả thực tế | Đánh giá |
|---|---|---|
| Tổng số giờ API trả về (`01/01/2022 → 10/12/2026`) | `43.320` giờ | Đúng số giờ lịch 5 năm |
| Số giờ bị loại ở cuối chuỗi (chưa phát hành) | **`137` giờ** (`2026-12-05 07:00 → 2026-12-10 23:00`) | Trả về `null` từ ECMWF ERA5-Land → **cắt bỏ hoàn toàn, không nội suy** |
| Số giờ hợp lệ giữ lại | **`43.183` giờ** (`2022-01-01 00:00 → 2026-12-05 06:00`) | 100% hợp lệ |
| Bản ghi trùng timestamp | **`0`** | Sạch |
| Giá trị thiếu (`temperature`, `humidity`, `heat_index`) trong chuỗi giữ lại | **`0` / `0` / `0`** | Sạch, không cần nội suy |
| Giá trị ngoại lai ngoài miền vật lý (`T ∉ [-20, 60]°C`, `RH ∉ [0, 100]%`) | **`0` / `0`** | Hợp lệ hoàn toàn |
| Gián đoạn bước thời gian (`Δt ≠ 1 giờ`) | **`0`** | Chuỗi thời gian liên tục tuyệt đối |
| Các khoảng trống nội bộ | **`0` khoảng trống** | Không có khoảng khuyết |
| Số cửa sổ trượt liên tục 17 giờ (`12h vào + 5h ra`) | **`43.167` cửa sổ** | 0 giờ nội suy |

### Thống kê mô tả trên `43.183` giờ ERA5-Land Phú Hòa
| Thông số | Đơn vị | Giá trị nhỏ nhất | Trung bình | Giá trị lớn nhất |
|---|---|---:|---:|---:|
| Nhiệt độ (`temperature`) | °C | 16,80 | 27,12 | 37,20 |
| Độ ẩm tương đối (`humidity`) | % | 27,00 | 79,49 | 100,00 |
| Chỉ số nóng bức (`heat_index`) | °C | 16,50 | 29,57 | 43,30 |

---

## 2. Kiểm tra chất lượng nguồn đối chiếu độc lập: NOAA Tân Sơn Nhất (`VVTS`)
- **NOAA ISD (`noaa_isd_vvts_2022_2025.csv`):**
  - Tổng bản ghi thô tải về (2022–2026): `62.424` dòng (`2022: 17.371`, `2023: 17.220`, `2024: 16.741`, `2025: 11.092`, `2026: 0`).
  - Lọc bỏ bản ghi mã thiếu `9999`, cờ chất lượng nghi ngờ/lỗi (`QC ∈ {2, 3, 6, 7}`), và `DEW > TMP + 0,5 °C`; đổi UTC → UTC+7 và gộp theo đầu giờ.
  - Còn lại **`31.389` giờ quan trắc hợp lệ** (`2022-01-01 07:00 → 2025-08-25 04:00`).
  - Khoảng thiếu lớn: từ `25/08/2025 05:00` đến `10/12/2026` không có trong kho ISD.
- **NOAA AviationWeather METAR (`noaa_metar_vvts_recent.csv`):**
  - **`400` bản tin hợp lệ** (chu kỳ 30 phút) từ `2026-12-02 13:30 → 2026-12-10 21:00`.

### Đối chiếu sai lệch giữa ERA5-Land (Phú Hòa) và NOAA ISD (Tân Sơn Nhất `VVTS`)
Trên **`31.389` giờ trùng khớp** (`01/01/2022 → 25/08/2025`):

| Thông số đối chiếu | MAE | Bias (`ERA5-Land − NOAA VVTS`) | Tương quan Pearson ($r$) |
|---|---:|---:|---:|
| Nhiệt độ không khí (°C) | 1,699 °C | **-1,493 °C** | — |
| Độ ẩm tương đối (%) | 6,327% | **+2,146%** | — |
| Chỉ số nóng bức Heat Index (°C) | **3,363 °C** | **-3,114 °C** | **`0,8542`** |

**Diễn giải khoa học:**
- Tương quan cao (`r = 0,8542`) chứng minh ERA5-Land phản ánh rất đúng nhịp biến thiên ngày–đêm và biến thiên mùa của khu vực Đông Nam Bộ.
- Sai lệch âm (`-1,49 °C` nhiệt độ, `-3,11 °C` Heat Index) cho thấy lưới tái phân tích `~10 km` làm mịn đỉnh nhiệt so với điểm đo bê-tông/nhựa đường tại sân bay Tân Sơn Nhất (hiệu ứng đảo nhiệt đô thị). Do có bias hệ thống giữa hai vị trí/loại nguồn, **không trộn trực tiếp chuỗi NOAA VVTS vào chuỗi Phú Hòa**.

---

## 3. Kiểm tra chất lượng dữ liệu cảm biến thật `ESP32_01` (`esp32_01_real_snapshot.csv`)
- **Phạm vi bản ghi trong MySQL (`device_id = 'ESP32_01'`):** `5.962` bản ghi từ `2026-10-29 14:51:08` đến `2026-12-09 16:18:45`.
- **Số giờ riêng biệt:** `41` giờ (`40` giờ có `heat_index` hợp lệ).
- **Chuỗi giờ liên tục dài nhất:** **`6` giờ** (bị gián đoạn do tắt/mở thiết bị trong quá trình thử nghiệm).
  - **Hệ quả:** Hiện tại **`ESP32_01` tạo được `0` cửa sổ 17 giờ liên tục**, chưa đủ điều kiện đánh giá dự báo `+1h..+5h` độc lập (không nội suy khoảng trống dài).
- **Phân tách nguồn tọa độ (`location_source`) trong `5.962` bản ghi `ESP32_01`:**
  - **Nhóm có định vị tại Phú Hòa (`location_source` ∈ `{gps, lbs}`, `10.9742..10.9797°N, 106.6759..106.6807°E`):** **`5.629` bản ghi** (`29` giờ trùng khớp với ERA5-Land).
  - **Nhóm tọa độ mặc định trung tâm TP.HCM (`location_source = unknown`, cố định `10.7769°N, 106.7009°E` — KHÔNG nằm tại Phú Hòa):** **`333` bản ghi** (`5` giờ trùng khớp với ERA5-Land).

### Đối chiếu theo từng nhóm tọa độ giữa `ESP32_01` và ERA5-Land (`29/10/2026 → 03/12/2026`)

| Phân nhóm bản ghi `ESP32_01` | Số bản ghi | Số giờ trùng khớp | T bias / MAE (°C) | RH bias / MAE (%) | HI bias / MAE (°C) |
|---|---:|---:|---:|---:|---:|
| **Phú Hòa (`gps`/`lbs`)** | `5.629` | `29` | `+3,069` / `4,148` | `-16,050` / `16,931` | **`+5,793`** / `8,444` |
| **Mặc định TP.HCM (`unknown`)** | `333` | `5` | `+0,147` / `3,903` | `-9,465` / `9,465` | `+2,325` / `9,227` |
| **Gộp toàn bộ bản ghi hợp lệ** | `5.962` | `33` *(có HI)* | `+2,811` / `4,144` | `-15,344` / `16,118` | **`+5,373`** / `8,539` |

*(Ghi chú: quy ước `bias = ESP32_01 − ERA5-Land`; 34 giờ trùng theo cặp T/RH gồm 33 giờ có giá trị `heat_index` hợp lệ trong MySQL.)*

- **Cảnh báo phương pháp luận & giới hạn diễn giải:**
  1. **Không có nhật ký điều kiện đặt mạch (trong nhà hay ngoài trời):** Trong các phiên thử nghiệm vừa qua không ghi nhận rõ mạch `ESP32_01` được đặt ngoài trời có che bức xạ hay trong phòng/khu vực kín gió (hoặc chịu nhiệt tự tỏa của bo mạch/vỏ hộp).
  2. **Lẫn tọa độ mặc định:** `333` bản ghi mang tọa độ mặc định TP.HCM (`location_source=unknown`) do mất định vị khi thử nghiệm.
  3. **Kết luận thận trọng:** Sai lệch lớn (`HI bias +5,37 °C` gộp hay `+5,79 °C` tại nhóm `gps/lbs`) phản ánh điều kiện thử nghiệm cục bộ chưa chuẩn hóa và tọa độ hỗn hợp, **KHÔNG đủ cơ sở để kết luận về độ chính xác của ERA5-Land hay mô hình LSTM**. Cần đặt `ESP32_01` cố định ngoài trời có nhật ký hiện trường rõ ràng và kiểm định trực tiếp bằng `backend/ml/evaluate_real_station.py` khi đủ `≥ 152` cửa sổ liên tục (~7 ngày), đồng thời luôn **giữ tách biệt tuyệt đối** nguồn cảm biến ESP32 và nguồn tái phân tích bên ngoài.
