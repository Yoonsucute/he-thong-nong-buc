# DATA SOURCE DOCUMENTATION — TÀI LIỆU NGUỒN DỮ LIỆU KHÍ TƯỢNG LỊCH SỬ

**Ngày thu thập & lập báo cáo:** 10/12/2026 (`2026-12-10T21:20:59+07:00`, đính chính học thuật cùng ngày theo đối soát chéo)  
**Kịch bản thu thập:** `backend/ml/fetch_historical_era5_noaa.py`  
**Tệp siêu dữ liệu tự động:** `backend/ml/datasets/dataset_manifest.json`  
**Địa điểm nghiên cứu:** Khu vực Phú Hòa, Thủ Dầu Một, Bình Dương (`10.9756°N, 106.6817°E`)

---

## 1. Phân tách nghiêm ngặt các nguồn dữ liệu (KHÔNG trộn lẫn)

Hệ thống phân biệt rõ **3 nhóm nguồn dữ liệu chính** cùng **1 tập tham chiếu mô phỏng cũ** và lưu ở các tệp hoàn toàn tách biệt (không ghi đè dữ liệu gốc `backend/ml/phu_hoa_tdm_45d.csv` và không đưa Open-Meteo vào runtime của trạm thật trên Website/Mobile App):

| # | Nhóm nguồn | Tệp dữ liệu lưu trữ | Phân loại bản chất dữ liệu |
|---|---|---|---|
| **1** | **Khí tượng lịch sử bên ngoài (Nguồn huấn luyện chính v2)** | `backend/ml/datasets/phu_hoa_era5_land_2022_2026.csv` | **Dữ liệu tái phân tích lưới (Reanalysis — ECMWF ERA5-Land)** qua Open-Meteo Historical Weather API (`models=era5_land`). **KHÔNG phải dữ liệu đo trực tiếp tại trạm Phú Hòa.** |
| **2** | **Quan trắc trạm khí tượng độc lập (Đối chiếu)** | `backend/ml/datasets/noaa_isd_vvts_2022_2025.csv` & `noaa_metar_vvts_recent.csv` | **Dữ liệu quan trắc trực tiếp tại trạm khí tượng chính thức** (Sân bay Quốc tế Tân Sơn Nhất — WMO `48900` / ICAO `VVTS`, cách Phú Hòa ~21 km). **KHÔNG trộn vào chuỗi Phú Hòa.** |
| **3** | **Cảm biến IoT thực tế `ESP32_01`** | `backend/ml/datasets/esp32_01_real_snapshot.csv` (trích từ `iot_db.sensor_logs`) | **Dữ liệu đo trực tiếp bằng cảm biến SHT31** của trạm phần cứng thật `ESP32_01` (đã loại bỏ hoàn toàn các trạm mô phỏng `ESP32_11..18` và `VIRTUAL_01`). Lưu ý: tập chụp có lẫn 333 dòng mang tọa độ mặc định TP.HCM (`location_source=unknown`), chi tiết ở `DATA_QUALITY_REPORT.md`. |
| *(Tham chiếu mô phỏng cũ)* | **Tập mô phỏng Phú Hòa 45 ngày** | `backend/ml/phu_hoa_tdm_45d.csv` | **Dữ liệu mô phỏng từ Open-Meteo cộng dao động AR(1)** do `backend/ml/fetch_local_sensor_csv.py` sinh ra (`16/10/2026 → 30/11/2026`, `1.080` giờ, chỉ gắn nhãn `ESP32_01` — **KHÔNG phải số liệu đo thật từ cảm biến SHT31**). Giữ nguyên bản để đối chiếu cấu trúc với `LSTM v1`. |

---

## 2. Thông số kỹ thuật chi tiết của từng nguồn bên ngoài

### 2.1. Open-Meteo Historical Weather API — Mô hình `ERA5-Land` (Nguồn huấn luyện chính v2)
- **Endpoint truy vấn:** `https://archive-api.open-meteo.com/v1/archive` với tham số tường minh `models=era5_land`, `timezone=Asia/Ho_Chi_Minh`.
- **Tọa độ yêu cầu:** `10.9756°N, 106.6817°E` (Phú Hòa, Thủ Dầu Một).
- **Nút lưới thực tế của ERA5-Land trả về:** `11.0000°N, 106.70001°E`, cao độ `30,0 m` (độ phân giải không gian lưới `~0,1°` ≈ `9–11 km`).
- **Tần suất lấy mẫu:** 1 giờ/mẫu (`hourly`), múi giờ Việt Nam (`UTC+7`).
- **Thời gian yêu cầu:** `01/01/2022 → 10/12/2026`.
- **Thời gian thực tế nguồn cung cấp dữ liệu hợp lệ:** **`2022-01-01 00:00` → `2026-12-05 06:00` (UTC+7)**.
  - *Lý do dừng ở `05/12/2026 06:00`:* ECMWF ERA5-Land có độ trễ công bố chính thức ~5 ngày; `137` giờ cuối (`05/12/2026 07:00 → 10/12/2026 23:00`) trả về `null` và đã bị loại bỏ trung thực (không tự nội suy, không ghép mô hình dự báo).
- **Các trường dữ liệu:** `created_at`, `temperature` (`temperature_2m`, °C), `humidity` (`relative_humidity_2m`, %), `heat_index` (tính theo công thức Rothfusz/Steadman của Backend), `precipitation_mm` (mm), `wind_speed_kmh` (km/h), `source_type`, `source_provider`.

### 2.2. NOAA NCEI Global Hourly ISD & NOAA AviationWeather METAR — Trạm Tân Sơn Nhất (`VVTS`)
- **Trạm quan trắc:** Sân bay Quốc tế Tân Sơn Nhất (`STATION = 48900099999`, WMO `48900`, ICAO `VVTS`), khoảng cách ~21 km về phía Nam so với Phú Hòa.
- **Bản chất:** **Quan trắc khí tượng trực tiếp tại trạm mặt đất** (bản tin METAR/SYNOP FM-15).
- **Phạm vi dữ liệu thu thập được:**
  - **NOAA NCEI ISD (`access/services/data/v1`):** `62.424` bản ghi thô → `31.389` giờ hợp lệ từ **`2022-01-01 07:00` → `2025-08-25 04:00`** (UTC+7). Năm 2026 có `0` bản ghi do độ trễ xuất bản của kho ISD.
  - **NOAA AviationWeather METAR (`aviationweather.gov/api/data/metar`):** `400` bản tin 30 phút gần nhất từ **`2026-12-02 13:30` → `2026-12-10 21:00`** (UTC+7).
- **Trường dữ liệu:** Nhiệt độ không khí (`TMP` / `temp`, °C), điểm sương (`DEW` / `dewp`, °C) → tính độ ẩm tương đối `RH` (%) bằng công thức Magnus-Tetens, sau đó tính `heat_index` theo đúng hàm của Backend.

### 2.3. Các nguồn khác đã khảo sát nhưng KHÔNG chọn làm nguồn chính
- **NASA POWER Hourly (MERRA-2):** Kết nối được (`HTTP 200`), có dữ liệu tới `07/12/2026 23:00`, nhưng độ phân giải lưới rất thô (`0,5° × 0,625°` ≈ `55 km`) so với ERA5-Land (`~9–11 km`).
- **IEM ASOS/METAR (`mesonet.agron.iastate.edu`):** Bị ngắt kết nối (`WinError 10054`) từ mạng hiện tại.

---

## 3. Phạm vi sử dụng Open-Meteo và khẳng định tách biệt runtime trạm thật
- **Runtime cho trạm thật không dùng Open-Meteo:** Các API phục vụ trạm thật (`backend/weather.py` — `/api/weather`, `/api/environment`; `backend/rain_routes.py` — `/api/rain-route`; `/api/sensor/forecast`, Website và Mobile App) **không gọi và không phụ thuộc Open-Meteo**; chỉ dùng dữ liệu cảm biến trong MySQL và dự báo từ mô hình LSTM nội bộ.
- **Trạm mô phỏng vẫn dùng Open-Meteo khi bật mô phỏng:** Tệp `backend/virtual_devices.py` vẫn gọi Open-Meteo khi chạy với biến môi trường `VIRTUAL_DEVICES=1` để sinh số liệu nền cho các trạm mô phỏng (`ESP32_11..18`, `VIRTUAL_01`). Các trạm này đã được gắn cờ mô phỏng riêng và loại trừ khỏi tập đánh giá trạm thật (`backend/ml/real_data.py`).
- **Script nghiên cứu ngoại tuyến:** Dữ liệu ERA5-Land từ Open-Meteo Historical Archive (`backend/ml/fetch_historical_era5_noaa.py`) và tệp mô phỏng cũ (`backend/ml/fetch_local_sensor_csv.py`) chỉ tồn tại ở dạng **tệp CSV ngoại tuyến** phục vụ huấn luyện và nghiên cứu đánh giá mô hình, không được nạp vào luồng phục vụ trạm thật.
