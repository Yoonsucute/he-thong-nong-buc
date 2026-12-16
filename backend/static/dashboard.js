/* HeatWatch: same-origin Flask REST client. No demo values are substituted. */
"use strict";

(() => {
  const $ = (id) => document.getElementById(id);
  const csrfToken = $("admin-csrf")?.content || "";
  const publicView = $("public-current")?.dataset?.public === "true";
  const adminView = Boolean(document.body?.classList?.contains("admin-view"));
  const state = {
    devices: [], selectedId: "", history: [], alerts: [], busy: false, queued: false,
    generation: 0, editingId: null, detailDeviceId: null, forecastStationId: null, selectedForecastIndex: 0, historyChart: null, forecastChart: null,
    filters: { limit: "500", start: "", end: "", hours: publicView ? 3 : 12, date: "" }, map: null, markers: null, thermalLayer: null, showThermal: true,
    activeThermalPoint: null,
    deviceMarkers: new Map(), hasFittedLocations: false, search: "",
    alertSource: null, alertSound: false, alertNotify: false,
  };
  const timeZone = "Asia/Ho_Chi_Minh";
  const clockFormat = new Intl.DateTimeFormat("vi-VN", { timeZone, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
  const dateFormat = new Intl.DateTimeFormat("vi-VN", { timeZone, day: "2-digit", month: "2-digit", year: "numeric" });
  const shortClock = new Intl.DateTimeFormat("vi-VN", { timeZone, hour: "2-digit", minute: "2-digit", hour12: false });
  // Tên trạm cho người đọc: không ghi mã mạch "ESP32_01" mà ghi "Trạm 01".
  // Trạm ảo (máy chủ gắn cờ is_virtual) sinh số liệu giả lập nên luôn là "Trạm mô phỏng 11",
  // không bao giờ trông giống trạm IoT thật. Mã thiết bị chỉ hiện ở chỗ quản trị ghi rõ "Mã thiết bị".
  function isSimulated(id) {
    const text = String(id ?? "").trim();
    return /^VIRTUAL[\s_-]*\d+$/i.test(text) || state.devices.some((device) => device.device_id === text && device.is_virtual);
  }
  function stationCode(id) {
    const text = String(id ?? "").trim();
    const match = /^(?:ESP32|VIRTUAL)[\s_-]*0*(\d+)$/i.exec(text);
    if (!match) return text;
    return `${isSimulated(text) ? "Trạm mô phỏng" : "Trạm"} ${match[1].padStart(2, "0")}`;
  }
  function namedStation(name, id) {
    const text = String(name ?? "").trim();
    const unnamed = !text || text.toUpperCase() === String(id ?? "").trim().toUpperCase() || /^ESP32[\s_-]*\d+$/i.test(text);
    if (unnamed) return stationCode(id);
    return isSimulated(id) && !/mô phỏng|simulated/i.test(text) ? `${text} (mô phỏng)` : text;
  }
  const SIMULATED_NOTE = "Trạm mô phỏng · số liệu giả lập, không phải cảm biến thật";
  const DUST_UNCALIBRATED_NOTE = "Cảm biến bụi chưa hiệu chuẩn: chỉ để tham khảo kỹ thuật, không dùng đánh giá chất lượng không khí.";
  const dustCalibrated = (reading) => reading?.dust_calibrated === true;
  const stationName = (device) => namedStation(device?.name, device?.device_id);
  const readingStation = (reading) => namedStation(reading?.device_name, reading?.device_id);
  function todayIsoDate() {
    const parts = new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date());
    const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
    return `${map.year}-${map.month}-${map.day}`;
  }
  let toastTimer;

  function node(tag, className = "", value) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (value !== undefined) element.textContent = String(value);
    return element;
  }
  function numeric(value) {
    if (!["number", "string"].includes(typeof value) || (typeof value === "string" && !value.trim())) return null;
    const result = Number(value);
    return Number.isFinite(result) ? result : null;
  }
  function rainText(value) {
    return value == null ? "—" : value ? "Có mưa" : "Không mưa";
  }
  function measure(value, suffix = "") {
    const result = numeric(value);
    return result === null ? "—" : `${result.toFixed(1)}${suffix}`;
  }
  function parseTime(value) {
    if (!value) return null;
    if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
    let normalized = String(value).replace(" ", "T");
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(normalized)) normalized += "+07:00";
    const result = new Date(normalized);
    return Number.isNaN(result.getTime()) ? null : result;
  }
  function timeText(value, short = false) {
    const date = parseTime(value);
    return date ? (short ? shortClock.format(date) : `${clockFormat.format(date)} · ${dateFormat.format(date)}`) : "Chưa có bản đo";
  }
  function relativeTime(value) {
    const date = parseTime(value);
    if (!date) return "Chưa có bản đo";
    const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
    if (seconds < 60) return `Cập nhật ${seconds < 5 ? "vừa xong" : `${seconds} giây trước`}`;
    if (seconds < 3600) return `Cập nhật ${Math.floor(seconds / 60)} phút trước`;
    if (seconds < 86400) return `Cập nhật ${Math.floor(seconds / 3600)} giờ trước`;
    return `Cập nhật ${Math.floor(seconds / 86400)} ngày trước`;
  }
  function trustedPosition(device, now = Date.now()) {
    if (!device || device.location_status === "unavailable") return null;
    const latitude = numeric(device.latitude), longitude = numeric(device.longitude);
    const source = device.location_source;
    const updatedAt = parseTime(device.location_updated_at);
    if (latitude === null || longitude === null || Math.abs(latitude) > 90 || Math.abs(longitude) > 180 ||
        (latitude === 0 && longitude === 0) ||
        !["manual", "lbs", "gnss", "gps"].includes(source) || !updatedAt) return null;
    const age = (now - updatedAt.getTime()) / 1000;
    if (age < -30) return null;
    const status = source === "manual" ? "manual" : device.location_pending || device.is_online === false || device.location_status === "last_known"
      ? "last_known" : source === "lbs"
      ? (age <= 600 ? "estimated" : "last_known") : (age <= 120 ? "current" : "last_known");
    return { latitude, longitude, source, updatedAt, status };
  }
  function locationText(device) {
    const position = trustedPosition(device);
    if (!position) return device?.gps_valid === false ? "Chưa bắt được GPS" : "Đang định vị";
    // Trạm mô phỏng: tọa độ do máy chủ sinh quanh trạm thật, không có module GPS hay vệ tinh.
    if (device?.is_virtual) return `Vị trí mô phỏng · ${timeText(position.updatedAt)}`;
    const description = ({ lbs: "Vị trí ước lượng qua mạng 4G", gnss: "Vị trí GPS/GNSS", gps: "GPS ATGM336H", manual: "Vị trí lắp đặt được nhập" })[position.source];
    const fix = device.gps_valid === false ? " · Chưa bắt được GPS" :
      position.status === "current" && Number.isInteger(device.satellites) ? ` · ${device.satellites} vệ tinh` : "";
    return `${position.status === "last_known" ? "Vị trí gần nhất · " : ""}${description}${fix} · ${timeText(position.updatedAt)}`;
  }
  // Thang NOAA do máy chủ gửi (backend/heat_levels.py → window.HEATWATCH_SCALE); không đặt ngưỡng ở đây.
  const HEAT_SCALE = window.HEATWATCH_SCALE || { levels: [], alert_min: Infinity, source: "" };
  const HEAT_CSS = { safe: "normal", caution: "caution", extreme_caution: "caution", danger: "danger", extreme_danger: "danger" };
  const HEAT_ICON = { safe: "✓", caution: "△", extreme_caution: "△", danger: "⚠", extreme_danger: "⚠" };
  // Màu từng mức lấy từ thang của máy chủ (cùng màu với app); chỉ màu "chưa có số" đặt ở đây.
  const HEAT_NEUTRAL = "#64748b";
  function heatBand(heat) {
    if (heat === null || !HEAT_SCALE.levels.length) return null;
    let band = HEAT_SCALE.levels[0];
    for (const item of HEAT_SCALE.levels) if (item.from !== null && heat >= item.from) band = item;
    return band;
  }
  function warning(value) {
    const heat = numeric(value?.heat_index);
    const band = HEAT_SCALE.levels.find((item) => item.code === value?.warning_level) || heatBand(heat);
    if (!band) return { level: "neutral", cls: "neutral", code: "unknown", color: HEAT_NEUTRAL, label: "Chưa có dữ liệu", plainLabel: "Chưa có dữ liệu" };
    // level: 3 nhóm cũ (bố cục, âm báo); cls thêm lvl-<mã> để tô đủ 5 màu (heat_levels.css).
    return { level: HEAT_CSS[band.code], cls: `${HEAT_CSS[band.code]} lvl-${band.code}`, code: band.code,
      color: band.color || HEAT_NEUTRAL, label: `${HEAT_ICON[band.code]} ${band.label}`, plainLabel: band.label };
  }
  // Từ mức "Rất thận trọng": tính là cảnh báo (tab Cảnh báo, chuông, đếm trạm nóng).
  function isHeatAlert(value) {
    const heat = numeric(value?.heat_index);
    return heat !== null && heat >= HEAT_SCALE.alert_min;
  }
  function heatColor(heat) { return warning({ heat_index: heat }).color; }
  function badge(label, level) { return node("span", `badge-status ${level}`, label); }
  function message(id, text, error = false) {
    const target = $(id);
    if (!target) return;
    target.textContent = text;
    target.classList.toggle("error", error);
  }
  function emptyRow(targetId, columns, text) {
    const row = node("tr");
    const cell = node("td", "empty-cell", text);
    cell.colSpan = columns;
    row.append(cell);
    $(targetId).replaceChildren(row);
  }
  function toast(text) {
    $("toast-message").textContent = text;
    $("toast-message").hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { $("toast-message").hidden = true; }, 4500);
  }
  async function api(path, options = {}) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 18000);
    try {
      const response = await fetch(path, { ...options, headers: { "Accept": "application/json", ...(options.body ? { "Content-Type": "application/json" } : {}), ...(csrfToken && options.method ? { "X-CSRF-Token": csrfToken } : {}) }, signal: controller.signal });
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        const error = new Error(data?.error || `Máy chủ trả về lỗi ${response.status}.`);
        error.code = data?.code;
        error.status = response.status;
        throw error;
      }
      if (data === null) throw new Error("Máy chủ trả về dữ liệu không hợp lệ.");
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("Máy chủ phản hồi quá lâu. Hãy thử làm mới.");
      throw error;
    } finally { clearTimeout(timeout); }
  }

  function formatUptime(seconds) {
    const val = numeric(seconds);
    if (val === null) return "—";
    const s = Math.floor(val);
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    if (d > 0) return `${d}d ${h}h ${m}m`;
    if (h > 0) return `${h}h ${m}m`;
    if (m > 0) return `${m}m ${s % 60}s`;
    return `${s}s`;
  }

  function evaluateHardware(device) {
    if (device?.is_virtual) {
      // Trạm mô phỏng gửi gói chẩn đoán giả lập: không chấm "6/6 phần cứng ổn" như mạch thật.
      return { hasHw: false, simulated: true, okCount: 0, errorCount: 0, warnCount: 0, totalCount: 0,
        overallLevel: "neutral", overallLabel: "Trạm mô phỏng · không có phần cứng thật", components: [] };
    }
    const hw = device?.hardware;
    const comp = hw?.components || {};
    const hasHw = Boolean(hw && typeof hw === "object");

    const sht = comp.sht31;
    const shtState = sht
      ? (sht.ok === true
        ? { status: "ok", badge: "Bình thường", detail: `Nhiệt độ ${measure(sht.temp, " °C")} · Độ ẩm ${measure(sht.hum, "%")}` }
        : { status: "error", badge: "Lỗi đọc", detail: "Không đọc được SHT31 qua I2C (0x44). Kiểm tra dây SDA=21, SCL=22." })
      : (device?.latest?.temperature != null
        ? { status: "ok", badge: "Bình thường", detail: `Nhiệt độ ${measure(device.latest.temperature, " °C")} · Độ ẩm ${measure(device.latest.humidity, "%")}` }
        : { status: "unknown", badge: "Chưa báo cáo", detail: "Chưa có dữ liệu từ cảm biến SHT31." });

    const oled = comp.oled;
    const oledState = oled
      ? (oled.ok === true
        ? { status: "ok", badge: "Bình thường", detail: "SSD1306 128×64 (0x3C) đang hiển thị Nhiệt độ, Độ ẩm & Heat Index." }
        : { status: "error", badge: "Lỗi I2C", detail: "Không tìm thấy màn hình OLED tại địa chỉ 0x3C." })
      : { status: "unknown", badge: "Chưa báo cáo", detail: "Chưa có phản hồi trạng thái màn hình OLED." };

    const sim = comp.sim4g;
    let simState;
    if (sim) {
      if (sim.ok === false) {
        simState = { status: "error", badge: "Lỗi modem", detail: "Modem A7680C không phản hồi lệnh AT (UART2 RX16/TX17)." };
      } else if (sim.sim_ready === false) {
        const simMsg = sim.sim_status === "NO_SIM" ? "Chưa gắn SIM hoặc khay SIM tiếp xúc kém"
          : sim.sim_status === "PIN_LOCKED" ? "SIM đang bị khóa mã PIN"
          : `Trạng thái SIM: ${sim.sim_status || "Lỗi"}`;
        simState = { status: "error", badge: "Lỗi SIM", detail: `${simMsg}${sim.model ? ` · ${sim.model}` : ""}` };
      } else if (sim.lte === false || sim.mqtt === false) {
        simState = { status: "warn", badge: "Mất kết nối", detail: `LTE: ${sim.lte ? "OK" : "Chưa đăng ký"} · MQTT: ${sim.mqtt ? "OK" : "Mất"} · CSQ: ${sim.csq ?? "—"}` };
      } else {
        simState = { status: "ok", badge: "Bình thường", detail: `SIM sẵn sàng · CSQ ${sim.csq ?? "—"} · LTE & MQTT OK${sim.model ? ` · ${sim.model}` : ""}` };
      }
    } else if (device) {
      simState = device.is_online
        ? { status: "ok", badge: "Đang gửi", detail: "Thiết bị đang gửi dữ liệu qua mạng." }
        : { status: "warn", badge: "Chưa rõ", detail: "Chưa nhận được gói chẩn đoán modem A7680C." };
    } else {
      simState = { status: "unknown", badge: "Chưa báo cáo", detail: "Chưa có dữ liệu." };
    }

    const gps = comp.gps;
    let gpsState;
    if (gps) {
      if (gps.fix === true) {
        const hdopTxt = gps.hdop != null ? ` · HDOP ${Number(gps.hdop).toFixed(1)}` : "";
        gpsState = { status: "ok", badge: "Đã bắt GPS", detail: `${gps.sats ?? 0} vệ tinh${hdopTxt} · Đã nhận ${gps.rx_bytes ?? 0} B` };
      } else if (gps.receiving === true) {
        gpsState = { status: "warn", badge: "Đang tìm vệ tinh", detail: `Đã nhận ${gps.rx_bytes ?? 0} bytes NMEA · ${gps.sats ?? 0} vệ tinh (cần ra nơi thoáng)` };
      } else {
        gpsState = { status: "error", badge: "Không tín hiệu", detail: "Không nhận được dữ liệu UART từ ATGM336H (GPIO32). Kiểm tra dây TXD/D32 & nguồn." };
      }
    } else if (device?.gps_valid === true) {
      gpsState = { status: "ok", badge: "Đã bắt GPS", detail: `${device.satellites ?? 0} vệ tinh` };
    } else if (device?.gps_valid === false) {
      gpsState = { status: "warn", badge: "Chưa có fix", detail: "GPS chưa khóa được vị trí vệ tinh." };
    } else {
      gpsState = { status: "unknown", badge: "Chưa báo cáo", detail: "Chưa nhận được trạng thái GPS ATGM336H." };
    }

    const rain = comp.rain;
    let rainState;
    if (rain) {
      if (rain.ok === true) {
        rainState = { status: "ok", badge: rain.raining ? "Đang mưa" : "Bình thường (Khô)", detail: `DO: ${rain.do_low ? "LOW" : "HIGH"} · AO: ${rain.ao ?? "—"} (dao động ${rain.spread ?? "—"})` };
      } else {
        rainState = { status: "warn", badge: "Nhiễu / Lỏng dây", detail: `AO=${rain.ao ?? "—"}, DO=${rain.do_low ? "LOW" : "HIGH"} (dao động ${rain.spread ?? "—"}). Kiểm tra dây AO GPIO34 & GND.` };
      }
    } else {
      rainState = { status: "unknown", badge: "Chưa báo cáo", detail: "Chưa có dữ liệu từ cảm biến mưa LM393." };
    }

    const dust = comp.dust;
    let dustState = null;
    if (dust) {
      const dustValue = `${measure(dust.ug_m3, " µg/m³")} · ${dust.voltage != null ? Number(dust.voltage).toFixed(2) : "—"} V (ADC ${dust.raw ?? "—"} mV${dust.spread != null ? `, dao động ${dust.spread}` : ""})`;
      if (dust.ok === false) {
        dustState = {
          status: "warn",
          badge: "Nhiễu / Quá áp",
          detail: `Tín hiệu bất thường: ${dustValue}. Kiểm tra dây Vo GPIO27, LED14 & cầu chia áp.`,
        };
      } else {
        const clean = !(Number(dust.ug_m3) > 0);
        const calibrated = dustCalibrated(device?.latest);
        dustState = {
          status: "ok",
          badge: calibrated ? "Bình thường" : "Chưa hiệu chuẩn",
          detail: calibrated
            ? (clean ? `Không khí sạch · ${dustValue}` : `Bụi ước tính ${dustValue}`)
            : `Tín hiệu bình thường · bụi ước tính ${dustValue}. ${DUST_UNCALIBRATED_NOTE}`,
        };
      }
    }

    const items = [
      { key: "sht31", name: "Cảm biến SHT31", short: "SHT31", port: "I2C (SDA21 / SCL22 · 0x44)", ...shtState },
      { key: "oled", name: "Màn hình OLED", short: "OLED", port: "I2C SSD1306 (0x3C)", ...oledState },
      { key: "sim4g", name: "Module 4G & SIM", short: "4G & SIM", port: "A7680C (RX16 / TX17)", ...simState },
      { key: "gps", name: "Module GPS", short: "GPS", port: "ATGM336H (RX32 / TX33)", ...gpsState },
      { key: "rain", name: "Cảm biến mưa", short: "Mưa", port: "LM393 (DO25 / AO34)", ...rainState },
    ];
    if (dustState) items.push({ key: "dust", name: "Cảm biến bụi", short: "Bụi", port: "GP2Y1010 (LED14 / Vo27)", ...dustState });

    const okCount = items.filter((item) => item.status === "ok").length;
    const errorCount = items.filter((item) => item.status === "error").length;
    const warnCount = items.filter((item) => item.status === "warn").length;

    let overallLevel = "normal";
    let overallLabel = "Tất cả bình thường";
    if (!device?.enabled) {
      overallLevel = "neutral";
      overallLabel = "Thiết bị đã tắt";
    } else if (!device?.is_online) {
      overallLevel = "neutral";
      overallLabel = "Mất kết nối · Dữ liệu lần cuối";
    } else if (!hasHw) {
      overallLevel = "neutral";
      overallLabel = "Firmware cũ · Chưa có gói chẩn đoán";
    } else if (errorCount > 0) {
      overallLevel = "danger";
      overallLabel = `${errorCount} phần cứng lỗi · ${okCount}/${items.length} bình thường`;
    } else if (warnCount > 0) {
      overallLevel = "caution";
      overallLabel = `${warnCount} cần kiểm tra · ${okCount}/${items.length} bình thường`;
    } else {
      overallLevel = "normal";
      overallLabel = `${okCount}/${items.length} phần cứng bình thường`;
    }

    return { hasHw, okCount, errorCount, warnCount, totalCount: items.length, overallLevel, overallLabel, components: items };
  }

  function renderAdminHardwareSummary(device) {
    const strip = $("admin-hw-summary");
    if (!strip || !adminView) return;
    if (!device) {
      strip.hidden = true;
      strip.replaceChildren();
      return;
    }
    const diag = evaluateHardware(device);
    strip.hidden = false;
    if (diag.simulated) {
      strip.replaceChildren(node("span", "hw-strip-label", "Trạm mô phỏng: không có phần cứng thật, số liệu do máy chủ sinh."));
      return;
    }
    const label = node("span", "hw-strip-label", `Phần cứng trạm (${diag.okCount}/${diag.totalCount} ổn):`);
    const chips = diag.components.map((item) => {
      const chip = node("button", `hw-chip ${item.status}`, `${item.short || item.name}: ${item.badge}`);
      chip.type = "button";
      chip.title = `${item.name} — ${item.detail}`;
      chip.addEventListener("click", () => openDeviceDetailDialog(device.device_id));
      return chip;
    });
    strip.replaceChildren(label, ...chips);
  }

  function renderDeviceDetailDialog(device) {
    if (!device) return;
    const diag = evaluateHardware(device);
    // Trạm mô phỏng: gói chẩn đoán là giả lập, không hiện thời gian chạy hay RAM như mạch thật.
    const hw = device.is_virtual ? {} : (device.hardware || {});
    $("detail-dialog-title").textContent = stationName(device);
    $("detail-dialog-id").textContent = `Mã thiết bị: ${device.device_id}${device.is_virtual ? " · Trạm mô phỏng" : " · Trạm đo thật"}`;
    const overall = $("detail-dialog-overall");
    overall.textContent = diag.overallLabel;
    overall.className = `badge-status ${diag.overallLevel}`;

    const metaItems = [
      ["Kết nối", !device.enabled ? "Đã tạm ngưng" : device.is_online ? "● Đang trực tuyến" : "○ Mất kết nối"],
      ["Báo cáo phần cứng", device.is_virtual ? "Không có (trạm mô phỏng)" : hw.reported_at ? `${timeText(hw.reported_at)} · ${relativeTime(hw.reported_at)}` : "Chưa có gói chẩn đoán"],
      ["Thời gian trạm chạy liên tục", formatUptime(hw.uptime_s)],
      ["RAM trống (Heap)", hw.free_heap != null ? `${Math.round(hw.free_heap / 1024)} KB` : "—"],
    ];
    $("detail-dialog-meta").replaceChildren(...metaItems.map(([k, v]) => {
      const box = node("div", "hw-meta-item");
      box.append(node("span", "", k), node("strong", "", v));
      return box;
    }));

    const reading = device.latest;
    const comp = hw.components || {};
    const rainBroken = comp.rain && comp.rain.ok === false;
    const dustBroken = comp.dust && comp.dust.ok === false;

    const rawRain = reading?.rain_detected ?? hw.rain_detected;
    const rawDust = reading?.dust_ug_m3 ?? comp.dust?.ug_m3;

    const rainVal = rainBroken ? "Nhiễu dây" : (rawRain === true ? "Đang mưa" : rawRain === false ? "Khô ráo" : "—");
    const dustVal = dustBroken ? "Nhiễu dây" : (rawDust != null ? measure(rawDust, " µg/m³") : "—");

    const readingItems = [
      ["Chỉ số nóng bức", measure(reading?.heat_index, " °C"), false],
      ["Nhiệt độ", measure(reading?.temperature, " °C"), false],
      ["Độ ẩm", measure(reading?.humidity, " %"), false],
      ["Trạng thái mưa", rainVal, Boolean(rainBroken)],
      [dustCalibrated(reading) ? "Bụi mịn GP2Y1010" : "Bụi (ước tính) · chưa hiệu chuẩn", dustVal, Boolean(dustBroken)],
    ];
    $("detail-dialog-readings").replaceChildren(...readingItems.map(([k, v, isWarn]) => {
      const box = node("div", `hw-reading-pill${isWarn ? " warn" : ""}`);
      box.append(node("span", "", k), node("strong", "", v));
      return box;
    }));

    $("detail-dialog-components").replaceChildren(...diag.components.map((item) => {
      const card = node("article", `hw-card ${item.status}`);
      const head = node("div", "hw-card-head");
      const titleWrap = node("div");
      titleWrap.append(node("strong", "", item.name), node("small", "", item.port));
      const badgeCls = item.status === "ok" ? "normal" : item.status === "warn" ? "caution" : item.status === "error" ? "danger" : "neutral";
      head.append(titleWrap, badge(item.badge, badgeCls));
      card.append(head, node("p", "hw-card-detail", item.detail));
      return card;
    }));
  }

  function openDeviceDetailDialog(deviceId) {
    const dialog = $("device-detail-dialog");
    if (!dialog) return;
    const device = state.devices.find((entry) => entry.device_id === deviceId);
    if (!device) return;
    state.detailDeviceId = deviceId;
    renderDeviceDetailDialog(device);
    if (!dialog.open) dialog.showModal();
  }

  function renderDevices() {
    renderStationList();
    const active = state.devices.filter((device) => device.enabled);
    $("total-devices").textContent = String(publicView ? active.length : state.devices.length);
    $("online-count").textContent = `${active.filter((device) => device.is_online).length} đang kết nối${publicView ? "" : ` · ${state.devices.length - active.length} đã tắt`}`;
    // Chỉ đếm trạm thật đang kết nối, khớp danh sách cảnh báo (bỏ trạm mô phỏng) và chuông của app.
    const warnings = active.filter((device) => !device.is_virtual && device.is_online && device.latest && isHeatAlert(device.latest)).length;
    $("warning-count").textContent = String(warnings);
    const navAlert = $("nav-alert-count");
    if (navAlert) {
      navAlert.textContent = warnings > 99 ? "99+" : String(warnings);
      navAlert.hidden = warnings <= 0;
    }
    const select = $("device-select");
    const options = (publicView ? active : state.devices).map((device) => {
      const option = node("option", "", `${stationName(device)}${device.enabled ? "" : " · Đã tắt"}`);
      option.value = device.device_id;
      return option;
    });
    if (!options.length) {
      const option = node("option", "", "Chưa có thiết bị");
      option.value = "";
      options.push(option);
    }
    select.replaceChildren(...options);
    select.value = state.selectedId;
    select.disabled = !(publicView ? active : state.devices).length;
    const historySelect = $("history-device-select");
    if (historySelect) {
      historySelect.replaceChildren(...options.map((opt) => opt.cloneNode(true)));
      historySelect.value = state.selectedId;
      historySelect.disabled = select.disabled;
    }
    if (!$("device-rows")) return;
    if (!state.devices.length) {
      emptyRow("device-rows", 6, "Bật trạm đo có kết nối MQTT. Trạm sẽ tự đăng ký khi gửi dữ liệu.");
      return;
    }
    const rows = state.devices.map((device) => {
      const row = node("tr");
      const name = node("td");
      const open = node("button", "text-button device-name", stationName(device));
      open.type = "button";
      open.addEventListener("click", () => selectDevice(device.device_id, true));
      const idLine = node("span", "device-id", device.device_id);
      if (device.is_virtual) idLine.append(" ", node("span", "virtual-tag", "TRẠM MÔ PHỎNG"));
      name.append(open, idLine);
      const coordinates = node("td", "coordinate");
      const position = trustedPosition(device);
      coordinates.textContent = position ? `${position.latitude.toFixed(5)}, ${position.longitude.toFixed(5)}` : locationText(device);
      if (position) coordinates.append(node("span", "device-id", locationText(device)));
      const heat = node("td", "", measure(device.latest?.heat_index, " °C"));
      const status = node("td");
      status.append(badge(!device.enabled ? "Đã tắt" : device.is_online ? "Đang kết nối" : "Mất kết nối", !device.enabled || !device.is_online ? "neutral" : "normal"));
      if (device.is_virtual) {
        status.append(node("span", "device-id", "Không có phần cứng (mô phỏng)"));
      } else if (device.hardware) {
        const hwDiag = evaluateHardware(device);
        status.append(node("span", "device-id", `${hwDiag.okCount}/${hwDiag.totalCount} phần cứng ổn`));
      }
      const last = node("td", "", timeText(device.last_seen));
      const actions = node("td");
      const controls = node("div", "device-actions");
      const detail = node("button", "text-button", "Chi tiết");
      detail.type = "button";
      detail.setAttribute("aria-label", `Chi tiết phần cứng ${stationName(device)}`);
      detail.addEventListener("click", () => openDeviceDetailDialog(device.device_id));
      controls.append(detail);
      const edit = node("button", "text-button", "Sửa");
      edit.type = "button";
      edit.setAttribute("aria-label", `Sửa ${stationName(device)}`);
      edit.addEventListener("click", () => openDeviceDialog(device));
      controls.append(edit);
      if (device.enabled) {
        const disable = node("button", "text-button danger", "Tạm ngưng");
        disable.type = "button";
        disable.setAttribute("aria-label", `Tạm ngưng ${stationName(device)}`);
        disable.addEventListener("click", () => disableDevice(device, disable));
        controls.append(disable);
      }
      actions.append(controls);
      row.append(name, coordinates, heat, status, last, actions);
      return row;
    });
    $("device-rows").replaceChildren(...rows);
  }

  function renderStationList() {
    const query = state.search.trim().toLocaleLowerCase("vi");
    const devices = state.devices.filter(device => device.enabled &&
      `${device.name || ""} ${stationName(device)} ${device.device_id}`.toLocaleLowerCase("vi").includes(query));
    $("station-result-count").textContent = String(devices.length);
    const cards = devices.map(device => {
      const level = warning(device.latest);
      const card = node("button", `station-item ${level.cls} ${device.is_online ? "" : "offline"} ${device.device_id === state.selectedId ? "selected" : ""}`);
      card.type = "button";
      card.setAttribute("role", "listitem");
      card.setAttribute("aria-label", `${stationName(device)}, ${device.is_online ? "đang kết nối" : "mất kết nối"}, ${level.label}`);
      const top = node("div", "station-item-heading");
      top.append(node("strong", "", stationName(device)), node("b", "station-number", measure(device.latest?.heat_index, "°")));
      if (device.is_virtual) {
        card.classList.add("simulated");
        top.querySelector("strong").append(" ", node("span", "sim-tag", "MÔ PHỎNG"));
      }
      const status = node("div", "station-status-line");
      status.append(node("span", "status-label", device.is_online ? "● Đang kết nối" : "○ Mất kết nối"), node("span", "", trustedPosition(device) ? level.label : "Đang định vị"));
      const metrics = node("div", "station-mini-metrics");
      if (device.latest) {
        metrics.append(
          node("span", "station-mini-chip", `Nhiệt độ ${measure(device.latest.temperature, "°C")}`),
          node("span", "station-mini-chip", `Độ ẩm ${measure(device.latest.humidity, "%")}`),
        );
      }
      card.append(top, node("span", "station-caption", stationCode(device.device_id) !== stationName(device) ? `${stationCode(device.device_id)} · ${relativeTime(device.last_seen)}` : relativeTime(device.last_seen)));
      if (metrics.children.length) card.append(metrics);
      card.append(status);
      card.addEventListener("click", () => {
        void selectDevice(device.device_id, false);
        const position = trustedPosition(device);
        if (position && state.map) {
          state.map.setView([position.latitude, position.longitude], 12, { animate: false });
          if (!publicView) state.deviceMarkers.get(device.device_id)?.openPopup();
          if (publicView && window.innerWidth < 800) $("public-current").scrollIntoView({ behavior: "smooth", block: "start" });
          else if (!publicView && window.innerWidth < 980) $("station-map").scrollIntoView({ behavior: "smooth", block: "center" });
        } else if (publicView) $("public-current").scrollIntoView({ behavior: "smooth", block: "start" });
        else $("station-detail").scrollIntoView({ behavior: "smooth", block: "start" });
      });
      return card;
    });
    $("station-list").replaceChildren(...(cards.length ? cards : [node("p", "section-message", query ? "Không tìm thấy trạm. Thử tên hoặc mã khác." : "Chưa có điểm đo. Thiết bị sẽ tự xuất hiện khi gửi dữ liệu.")]));
  }

  // Thanh phổ 3 đoạn (2fr · 1.2fr · 1fr): dưới mức cảnh báo, từ mức cảnh báo
  // đến mức Nguy hiểm, từ Nguy hiểm trở lên. Mốc lấy từ thang NOAA của máy chủ.
  function heatSpectrumPercent(heat) {
    if (heat === null) return null;
    const alertFrom = HEAT_SCALE.alert_min;
    const dangerFrom = HEAT_SCALE.levels.find((item) => item.code === "danger")?.from;
    if (!Number.isFinite(alertFrom) || !Number.isFinite(dangerFrom)) return null;
    const low = alertFrom - 12, high = dangerFrom + (dangerFrom - alertFrom);
    if (heat <= alertFrom) return Math.max(2, Math.min(47.6, ((heat - low) / (alertFrom - low)) * 47.6));
    if (heat <= dangerFrom) return 47.6 + ((heat - alertFrom) / (dangerFrom - alertFrom)) * 28.6;
    return Math.min(98, 76.2 + ((heat - dangerFrom) / (high - dangerFrom)) * 23.8);
  }

  function renderReading(device) {
    if (publicView) window.HeatWatchWeather?.setStation(device && { ...device, name: stationName(device) }, trustedPosition(device));
    const forecastStation = publicView && $("weather-forecast-station");
    if (forecastStation) {
      const id = device?.device_id || "";
      if (state.forecastStationId !== id) {
        $("weather-hours").hidden = true;
        if ($("weather-hour-detail")) $("weather-hour-detail").hidden = true;
        publicForecastNote(id ? "Đang tải dự báo LSTM 5 giờ tới…" : "Chưa có điểm đo để xem dự báo.");
      }
      state.forecastStationId = id;
      forecastStation.hidden = !id;
      forecastStation.textContent = id ? stationName(device) : "";
    }
    $("detail-station-name").textContent = device ? stationName(device) : "Chi tiết điểm đo";
    const reading = device?.latest;
    $("temperature").textContent = measure(reading?.temperature);
    $("humidity").textContent = measure(reading?.humidity);
    $("heat-index").textContent = measure(reading?.heat_index);
    $("reading-warning").textContent = warning(reading).label;
    $("reading-update").textContent = reading ? `${relativeTime(reading.created_at)} · ${timeText(reading.created_at)}${publicView ? "" : ` · ${locationText(device)}`}` : "Chưa có số đo. Đang chờ thiết bị gửi dữ liệu.";
    $("heat-index").closest(".reading-card")?.setAttribute("class", `reading-card heat-index ${warning(reading).cls}`);
    const scaleMarker = publicView && $("heat-scale-marker");
    if (scaleMarker && scaleMarker.style) {
      const pct = heatSpectrumPercent(numeric(reading?.heat_index));
      scaleMarker.hidden = pct === null;
      if (pct !== null) scaleMarker.style.left = `${pct.toFixed(1)}%`;
    }
    const humFill = publicView && $("humidity-bar-fill");
    if (humFill && humFill.style) {
      const hum = numeric(reading?.humidity);
      humFill.style.width = `${hum === null ? 0 : Math.max(0, Math.min(100, hum))}%`;
    }
    const online = device?.enabled && device?.is_online;
    $("station-status").textContent = !device ? "Chưa chọn điểm đo" : !device.enabled ? "Thiết bị đã tắt" : online ? (publicView ? "Đang đo trực tiếp" : "Đang kết nối") : (publicView ? "Tạm ngừng gửi · Số đo gần nhất" : "Mất kết nối · Bản đo gần nhất");
    $("station-status").className = `badge-status ${online ? "normal" : "neutral"}`;
    if ($("open-selected-detail")) $("open-selected-detail").disabled = !device;
    renderAdminHardwareSummary(device);
    if ($("history-subtitle")) $("history-subtitle").textContent = device
      ? (publicView ? `${stationName(device)} · Diễn biến nhiệt độ và độ ẩm gần đây` : `Điểm đo: ${stationName(device)} · Thời gian Việt Nam (UTC+7)`)
      : "Dữ liệu của điểm đo đang chọn.";
  }

  function initMap() {
    if (!window.L) {
      $("station-map").replaceChildren(node("div", "map-loading", "Không tải được thư viện bản đồ. Kiểm tra Internet rồi tải lại trang."));
      if (publicView) window.HeatWatchLocation?.init(null);
      return;
    }
    $("station-map").replaceChildren();
    state.map = L.map("station-map", { scrollWheelZoom: false }).setView([13, 109], 5);
    // Imagery only. Do not add Reference/World_Boundaries_and_Places,
    // World_Transportation or a hybrid basemap: those add place-name labels.
    L.tileLayer("https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 19, attribution: "Ảnh © Esri, Maxar, Earthstar Geographics, GIS User Community",
    }).on("tileerror", () => { $("station-map").setAttribute("aria-label", "Bản đồ đang gặp lỗi tải ảnh vệ tinh. Kiểm tra kết nối Internet."); }).addTo(state.map);
    state.thermalLayer = L.layerGroup().addTo(state.map);
    state.markers = L.layerGroup().addTo(state.map);
    const islandPane = state.map.createPane("vietnameseIslandLabels");
    islandPane.style.zIndex = "450"; // Above imagery, below ESP32 marker/popup panes.
    islandPane.style.pointerEvents = "none";
    for (const [point, label] of [[[16.5414, 111.6853], "Hoàng Sa"], [[8.6444, 111.9192], "Trường Sa"]]) {
      const title = node("div", "island-label", label);
      L.marker(point, { pane: "vietnameseIslandLabels", icon: L.divIcon({ html: title, className: "", iconSize: [92, 28], iconAnchor: [46, 14] }), interactive: false, keyboard: false }).addTo(state.map);
    }
    if (publicView) {
      const useDefaultOrigin = window.HeatWatchRainRoutes?.init(state.map);
      window.HeatWatchLocation?.init(state.map, (position) => {
        state.hasFittedLocations = true;
        useDefaultOrigin?.(position);
      });
    }
  }
  // Bán kính vùng nhiệt của từng trạm: tối đa 450 m nhưng không quá nửa khoảng cách tới trạm gần nhất,
  // để các vùng không chồng lên nhau và mỗi chỗ trên bản đồ chỉ mang màu của trạm gần nó nhất.
  function thermalZoneRadii(positions, maxRadius = 450, minRadius = 10) {
    return positions.map((position, index) => {
      let nearest = Infinity;
      positions.forEach((other, otherIndex) => {
        if (otherIndex === index) return;
        nearest = Math.min(nearest, L.latLng(position.latitude, position.longitude)
          .distanceTo([other.latitude, other.longitude]));
      });
      return Math.max(minRadius, Math.min(maxRadius, nearest / 2));
    });
  }
  function renderMap() {
    const active = state.devices.filter((entry) => entry.enabled);
    const located = active.map((device) => ({ device, position: trustedPosition(device) })).filter((entry) => entry.position);
    const mapMessage = !active.length ? "Chưa có thiết bị đang theo dõi." : !located.length
      ? "Chưa nhận được vị trí thực từ thiết bị. Bản đồ chưa có ghim trạm; đang chờ kết quả định vị hợp lệ."
      : `${located.length}/${active.length} thiết bị có vị trí. Mở ghim để xem nguồn và trạng thái định vị của trạm.`;
    $("map-location-message").textContent = mapMessage;
    $("station-map").setAttribute("aria-label", `Bản đồ vị trí thiết bị. ${mapMessage}`);
    if (!state.map || !state.markers) return;
    state.thermalLayer?.clearLayers();
    const ids = new Set(located.map(({ device }) => device.device_id));
    for (const [id, marker] of state.deviceMarkers) {
      if (!ids.has(id)) { state.markers.removeLayer(marker); state.deviceMarkers.delete(id); }
    }
    const zoneRadius = thermalZoneRadii(located.map(({ position }) => position));
    located.forEach(({ device, position }, index) => {
      if (state.showThermal && state.thermalLayer) {
        // Mỗi vùng thuộc đúng 1 trạm (trạm gần nhất), không chồng lên vùng khác nên màu không bị pha.
        const thermalColor = warning(device.latest).color;
        const radius = zoneRadius[index];
        // Vùng của trạm mô phỏng: viền nét đứt, tô nhạt, để không lẫn với số đo thật.
        const simulated = Boolean(device.is_virtual);
        L.circle([position.latitude, position.longitude], {
          radius, color: thermalColor, fillColor: thermalColor,
          fillOpacity: simulated ? 0.08 : 0.18, weight: 1.5, opacity: 0.7, interactive: false,
          dashArray: simulated ? "6 6" : null,
        }).addTo(state.thermalLayer);
        if (!simulated) {
          L.circle([position.latitude, position.longitude], {
            radius: radius * 0.4, color: thermalColor, fillColor: thermalColor,
            fillOpacity: 0.22, weight: 0, interactive: false,
          }).addTo(state.thermalLayer);
        }
      }
      const pin = node("div", `station-pin ${device.is_online && position.status !== "last_known" ? warning(device.latest).cls : "offline"}${device.is_virtual ? " simulated" : ""}`);
      const popup = node("div");
      popup.append(node("div", "popup-title", stationName(device)));
      if (device.is_virtual) popup.append(node("div", "popup-line sim-note", SIMULATED_NOTE));
      popup.append(node("div", "popup-line", device.is_online ? "● Đang kết nối" : "○ Mất kết nối · Số đo gần nhất"));
      popup.append(node("div", `popup-heat ${warning(device.latest).cls}`, measure(device.latest?.heat_index, "°C")));
      popup.append(node("div", "popup-line", `Chỉ số nóng bức · ${warning(device.latest).label}`));
      const stats = node("div", "popup-stats");
      for (const [label, value] of [["Nhiệt độ", measure(device.latest?.temperature, " °C")], ["Độ ẩm", measure(device.latest?.humidity, "%")]]) {
        const item = node("span", "", label); item.append(node("strong", "", value)); stats.append(item);
      }
      popup.append(stats, node("div", "popup-line", relativeTime(device.last_seen)));
      popup.append(node("div", "popup-line", locationText(device)));
      const button = node("button", "btn btn-primary btn-sm popup-button", publicView ? "Xem số đo" : "Xem chi tiết");
      button.type = "button";
      button.addEventListener("click", () => { void selectDevice(device.device_id, false); state.map?.closePopup(); showStationDetails(); });
      popup.append(button);
      const icon = L.divIcon({ html: pin, className: "", iconSize: [18, 18], iconAnchor: [9, 9] });
      const title = `${stationName(device)} · ${locationText(device)}`;
      let marker = state.deviceMarkers.get(device.device_id);
      if (marker) {
        marker.setLatLng([position.latitude, position.longitude]).setIcon(icon).setPopupContent(popup);
        marker.options.title = title;
        marker.getElement()?.setAttribute("title", title);
      } else {
        marker = L.marker([position.latitude, position.longitude], { title, icon }).bindPopup(popup, { maxWidth: 260, maxHeight: 280, autoPanPadding: [12, 12] }).addTo(state.markers);
        if (publicView) marker.on?.("click", () => { void selectDevice(device.device_id, false); });
        state.deviceMarkers.set(device.device_id, marker);
      }
    });
    if (state.showThermal && state.thermalLayer && state.activeThermalPoint) {
      // Điểm đang xem thời tiết: chỉ vẽ vòng nét đứt, không tô màu đè lên vùng của trạm đo.
      const { lat, lon, heatIndex } = state.activeThermalPoint;
      const thermalColor = heatColor(heatIndex);
      L.circle([lat, lon], {
        radius: 150, color: thermalColor, fill: false,
        weight: 2, opacity: 0.85, dashArray: "6 6", interactive: false,
      }).addTo(state.thermalLayer);
    }
    if (located.length && !state.hasFittedLocations) {
      fitMap();
      state.hasFittedLocations = true;
    }
  }
  function fitMap() {
    if (!state.map) return;
    const points = state.devices.filter((device) => device.enabled).map((device) => trustedPosition(device)).filter(Boolean).map((position) => [position.latitude, position.longitude]);
    if (points.length) state.map.fitBounds(L.latLngBounds(points), { padding: [40, 40], maxZoom: 13 });
    else state.map.setView([13, 109], 5);
  }
  window.HeatWatchMapFocus = (lat, lon, label) => {
    if (!state.map || !Number.isFinite(lat) || !Number.isFinite(lon)) return;
    if (!state.searchPinLayer) {
      state.searchPinLayer = L.layerGroup().addTo(state.map);
    }
    state.searchPinLayer.clearLayers();
    const marker = L.circleMarker([lat, lon], {
      radius: 9,
      color: "#ffffff",
      weight: 3,
      fillColor: "#ea580c",
      fillOpacity: 1,
    }).addTo(state.searchPinLayer);
    if (label) {
      marker.bindTooltip(String(label), {
        permanent: true,
        direction: "top",
        offset: [0, -10],
        className: "user-location-tooltip",
      });
    }
    state.hasFittedLocations = true;
    state.map.setView([lat, lon], 14, { animate: true });
  };
  window.HeatWatchSetThermalPoint = (lat, lon, heatIndex, label) => {
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || !Number.isFinite(heatIndex)) return;
    state.activeThermalPoint = { lat, lon, heatIndex, label: label || "" };
    renderMap();
  };

  function areaGradient(ctx, colorTop, colorBottom) {
    const area = ctx.chart?.chartArea;
    if (!area) return colorTop;
    const gradient = ctx.chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
    gradient.addColorStop(0, colorTop);
    gradient.addColorStop(1, colorBottom);
    return gradient;
  }
  const heatThresholdsPlugin = {
    id: "heatThresholds",
    beforeDatasetsDraw(chart) {
      const yScale = chart.scales?.y;
      const area = chart.chartArea;
      if (!yScale || !area) return;
      const ctx = chart.ctx;
      const lines = HEAT_SCALE.levels.filter((band) => band.from !== null && band.from >= HEAT_SCALE.alert_min)
        .map((band) => [band.from, `${band.color || HEAT_NEUTRAL}8c`,
          `${band.from}°C ${band.label}`]);
      for (const [val, color, label] of lines) {
        if (val < yScale.min || val > yScale.max) continue;
        const y = yScale.getPixelForValue(val);
        ctx.save();
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.25;
        ctx.setLineDash([5, 5]);
        ctx.beginPath();
        ctx.moveTo(area.left, y);
        ctx.lineTo(area.right, y);
        ctx.stroke();
        ctx.fillStyle = color;
        ctx.font = "600 10px 'Be Vietnam Pro', 'Segoe UI', sans-serif";
        ctx.textAlign = "right";
        ctx.fillText(label, area.right - 6, y - 5);
        ctx.restore();
      }
    },
  };
  function isDarkTheme() {
    return Boolean(document.body?.classList?.contains("theme-dark"));
  }
  function chartOptions() {
    const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    const dark = isDarkTheme();
    const tickColor = dark ? "#93a8c3" : "#68829e";
    const gridColor = dark ? "#223454" : "#e8f1f9";
    const legendColor = dark ? "#d2e1f2" : "#3b5672";
    return {
      responsive: true,
      maintainAspectRatio: false,
      animation: reduceMotion ? false : { duration: 350 },
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          position: "bottom",
          labels: { usePointStyle: true, boxWidth: 7, padding: 18, color: legendColor, font: { size: 11, weight: "600" } },
        },
        tooltip: {
          backgroundColor: dark ? "#0b1221" : "#0f2942",
          titleColor: "#e2f0ff",
          bodyColor: "#ffffff",
          borderColor: "rgba(45, 212, 191, 0.5)",
          borderWidth: 1,
          padding: 11,
          cornerRadius: 10,
          displayColors: true,
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { maxTicksLimit: 8, color: tickColor, font: { size: 10 } }, border: { display: false } },
        y: {
          title: { display: true, text: "°C", color: tickColor, font: { size: 11, weight: "600" } },
          grid: { color: gridColor },
          border: { display: false },
          ticks: { color: tickColor, font: { size: 10 } },
        },
      },
    };
  }
  function renderHistory(rows) {
    state.history = rows;
    if (!$("history-rows")) return;
    if ($("export-history")) $("export-history").disabled = !rows.length;
    if (state.historyChart) { state.historyChart.destroy(); state.historyChart = null; }
    if ($("history-chart-wrap")) $("history-chart-wrap").hidden = !rows.length || !window.Chart;
    const statsWrap = $("history-summary-stats");
    if (statsWrap) {
      const heatVals = rows.map((row) => numeric(row.heat_index)).filter((v) => v !== null);
      statsWrap.hidden = !heatVals.length;
      if (heatVals.length) {
        const minV = Math.min(...heatVals);
        const maxV = Math.max(...heatVals);
        const avgV = heatVals.reduce((sum, v) => sum + v, 0) / heatVals.length;
        $("history-min").textContent = `${minV.toFixed(1)} °C`;
        $("history-avg").textContent = `${avgV.toFixed(1)} °C`;
        $("history-max").textContent = `${maxV.toFixed(1)} °C`;
      }
    }
    const dateLabel = state.filters.date ? state.filters.date.split("-").reverse().join("/") : "";
    const publicHistoryMsg = rows.length
      ? (dateLabel ? `Hiển thị ${rows.length} lần đo trong ngày ${dateLabel}.` : `Hiển thị ${rows.length} lần đo trong ${state.filters.hours || 3} giờ gần nhất.`)
      : (dateLabel ? `Không có dữ liệu đo trong ngày ${dateLabel}.` : "Chưa có dữ liệu lịch sử trong khoảng thời gian này.");
    let adminHistoryMsg = "";
    if (!publicView) {
      const sDate = state.filters.startDate || "";
      const eDate = state.filters.endDate || "";
      const fmtD = (d) => d ? d.split("-").reverse().join("/") : "";
      if (!rows.length) {
        adminHistoryMsg = sDate && eDate && sDate === eDate
          ? `Chưa có dữ liệu đo trong ngày ${fmtD(sDate)}.`
          : (sDate && eDate ? `Chưa có dữ liệu đo từ ${fmtD(sDate)} đến ${fmtD(eDate)}.` : "Chưa có dữ liệu lịch sử trong khoảng thời gian này.");
      } else {
        const firstT = parseTime(rows[0].created_at);
        const lastT = parseTime(rows[rows.length - 1].created_at);
        const spanHours = firstT && lastT ? Math.max(0.1, (lastT.getTime() - firstT.getTime()) / 3600000) : 0;
        const spanNote = sDate && eDate && sDate === eDate && state.filters.hours
          ? ` · Khung ${state.filters.hours} giờ${spanHours > 0 ? ` (thực tế có ${spanHours < 1 ? `${Math.max(1, Math.round(spanHours * 60))} phút` : `${spanHours.toFixed(1)} giờ`} dữ liệu)` : ""}`
          : "";
        adminHistoryMsg = `${rows.length} lần đo${sDate && eDate ? (sDate === eDate ? ` trong ngày ${fmtD(sDate)}` : ` từ ${fmtD(sDate)} đến ${fmtD(eDate)}`) : ""}${spanNote}.`;
      }
    }
    message("history-message", publicView ? publicHistoryMsg : adminHistoryMsg);
    if (!rows.length) {
      if (publicView) $("history-rows").replaceChildren();
      else emptyRow("history-rows", 7, "Chưa có dữ liệu phù hợp");
      return;
    }
    if (window.Chart) {
      const options = chartOptions();
      options.scales.humidity = { position: "right", min: 0, max: 100, grid: { display: false }, border: { display: false }, ticks: { color: "#4d78b8", font: { size: 10 } }, title: { display: true, text: "%", color: "#4d78b8", font: { size: 11, weight: "600" } } };
      state.historyChart = new Chart($("history-chart"), {
        type: "line",
        data: {
          labels: rows.map((row) => timeText(row.created_at, true)),
          datasets: [
            {
              label: "Chỉ số nóng bức (°C)",
              data: rows.map((row) => numeric(row.heat_index)),
              borderColor: "#0ea5a4",
              backgroundColor: (ctx) => areaGradient(ctx, "rgba(14, 165, 164, 0.24)", "rgba(14, 165, 164, 0.01)"),
              fill: true,
              tension: 0.32,
              borderWidth: 2.5,
              pointRadius: 0,
              pointHoverRadius: 5,
              pointHoverBackgroundColor: "#0ea5a4",
            },
            {
              label: "Nhiệt độ (°C)",
              data: rows.map((row) => numeric(row.temperature)),
              borderColor: "#f59e0b",
              tension: 0.32,
              borderWidth: 1.8,
              pointRadius: 0,
              pointHoverRadius: 4,
            },
            {
              label: "Độ ẩm (%)",
              data: rows.map((row) => numeric(row.humidity)),
              borderColor: "#2563eb",
              borderDash: [4, 3],
              tension: 0.32,
              borderWidth: 1.6,
              pointRadius: 0,
              pointHoverRadius: 4,
              yAxisID: "humidity",
            },
          ],
        },
        options,
      });
    }
    if (publicView) {
      $("history-rows").replaceChildren(...[...rows].reverse().slice(0, 6).map((reading) => {
        const level = warning(reading);
        const card = node("article", `history-reading ${level.cls}`);
        card.setAttribute("role", "listitem");
        const time = node("time", "", timeText(reading.created_at));
        time.dateTime = reading.created_at;
        card.append(time, node("strong", "", measure(reading.heat_index, " °C")),
          node("p", "", `${measure(reading.temperature, " °C")} · Độ ẩm ${measure(reading.humidity, "%")}`
            + (reading.rain_detected != null ? ` · ${rainText(reading.rain_detected)}` : "")), badge(level.label, level.cls));
        return card;
      }));
      return;
    }
    if ($("dust-note")) $("dust-note").hidden = rows.some((reading) => dustCalibrated(reading));
    $("history-rows").replaceChildren(...[...rows].reverse().map((reading) => {
      const row = node("tr");
      row.append(node("td", "", timeText(reading.created_at)), node("td", "", measure(reading.temperature, " °C")), node("td", "", measure(reading.humidity, " %")), node("td", "", measure(reading.heat_index, " °C")),
        node("td", "", rainText(reading.rain_detected)), node("td", "", measure(reading.dust_ug_m3, "")));
      const status = node("td");
      const level = warning(reading);
      status.append(badge(level.label, level.cls));
      row.append(status);
      return row;
    }));
  }
  function forecastHour(hour, isPeak = false, index = 0, isSelected = false, onSelect = null) {
    const level = warning(hour);
    const item = node("button", `forecast-hour ${level.cls}${isPeak ? " is-peak" : ""}${isSelected ? " is-selected" : ""}`);
    item.type = "button";
    item.dataset.step = `+${index + 1}h`;
    item.dataset.timestamp = hour.time || "";
    item.setAttribute("aria-pressed", String(Boolean(isSelected)));
    const time = node("time", "", timeText(hour.time, true));
    time.dateTime = hour.time;
    const todayKey = new Intl.DateTimeFormat("sv-SE", { timeZone }).format(new Date());
    const crossesMidnight = typeof hour.time === "string" && hour.time.length >= 10 && hour.time.slice(0, 10) !== todayKey;
    const dateShort = crossesMidnight ? `${hour.time.slice(8, 10)}/${hour.time.slice(5, 7)}` : "";
    const stepText = crossesMidnight ? `+${index + 1}h · ${dateShort}` : `+${index + 1}h · ${level.label}`;
    item.append(time, node("strong", "", measure(hour.heat_index, " °C")), node("small", "", stepText));
    // L7: nhãn "Đỉnh điểm" tô theo mức của chính giờ đỉnh (an toàn thì xanh, không còn luôn vàng).
    if (isPeak) item.append(node("span", `forecast-peak-tag ${level.cls}`, "Đỉnh điểm"));
    if (typeof onSelect === "function") {
      item.addEventListener("click", () => onSelect(index));
    }
    return item;
  }
  function publicForecastNote(text, error = false) {
    const target = $("weather-forecast-message");
    if (!target) return;
    target.hidden = !text;
    message("weather-forecast-message", text, error);
  }
  function forecastMessage(text, error = false) {
    if ($("forecast-content")) $("forecast-content").hidden = true;
    message("forecast-message", text, error);
    if (publicView && $("weather-hours")) {
      $("weather-hours").hidden = true;
      if ($("weather-hour-detail")) $("weather-hour-detail").hidden = true;
      publicForecastNote(text, error);
    }
  }
  function renderForecast(data) {
    const hours = Array.isArray(data.hourly) ? data.hourly : [];
    if (hours.length !== 5 || hours.some(hour => !parseTime(hour?.time) || numeric(hour?.heat_index) === null)) {
      throw new Error("Máy chủ chưa cung cấp đủ 5 giờ dự báo LSTM hợp lệ.");
    }
    const peak = Math.max(...hours.map((hour) => Number(hour.heat_index)));
    const peakIndex = hours.findIndex((hour) => Number(hour.heat_index) === peak);
    if (state.selectedForecastIndex < 0 || state.selectedForecastIndex >= hours.length) {
      state.selectedForecastIndex = 0;
    }
    const renderPublicHours = () => {
      if (!(publicView && $("weather-hours"))) return;
      $("weather-hours").replaceChildren(
        ...hours.map((hour, index) =>
          forecastHour(hour, index === peakIndex, index, index === state.selectedForecastIndex, (pickedIdx) => {
            state.selectedForecastIndex = pickedIdx;
            renderPublicHours();
          })
        )
      );
      $("weather-hours").dataset.source = "lstm";
      $("weather-hours").hidden = false;
      publicForecastNote(data.simulated ? "Dự báo LSTM trên chuỗi số liệu của trạm mô phỏng (giả lập), không phải cảm biến thật." : "");
      const selected = hours[state.selectedForecastIndex];
      const todayKey = new Intl.DateTimeFormat("sv-SE", { timeZone }).format(new Date());
      const crossesMidnight = typeof selected.time === "string" && selected.time.length >= 10 && selected.time.slice(0, 10) !== todayKey;
      window.HeatWatchWeather?.renderForecastDetail?.({
        source: "lstm",
        stepLabel: `+${state.selectedForecastIndex + 1}h`,
        timestamp: selected.time,
        timeText: timeText(selected.time, true),
        dateText: crossesMidnight ? `${selected.time.slice(8, 10)}/${selected.time.slice(5, 7)}` : "",
        heatIndex: selected.heat_index,
      });
    };
    renderPublicHours();
    if (!$("forecast-content")) return;
    $("forecast-content").hidden = false;
    message("forecast-message", window.Chart ? "" : "Không tải được thư viện biểu đồ; kết quả từng giờ vẫn hiển thị bên dưới.");
    const level = warning({ heat_index: peak, warning_level: data.warning_level, warning_status: data.warning_status });
    $("forecast-status").textContent = level.label;
    $("forecast-status").className = `badge-status ${level.cls}`;
    $("forecast-generated").textContent = `Tạo lúc ${timeText(data.generated_at)}`;
    $("model-note").textContent = (data.simulated ? "⚠ Trạm mô phỏng: chuỗi đầu vào là số liệu giả lập, không phải cảm biến thật. " : "")
      + (data.model_note || "Mô hình thử nghiệm phục vụ đồ án. Kết quả dự báo có thể khác điều kiện thực tế.");
    const renderAdminHours = () => {
      $("forecast-hours").replaceChildren(
        ...hours.map((hour, index) =>
          forecastHour(hour, index === peakIndex, index, index === state.selectedForecastIndex, (pickedIdx) => {
            state.selectedForecastIndex = pickedIdx;
            renderAdminHours();
          })
        )
      );
    };
    renderAdminHours();
    if (state.forecastChart) { state.forecastChart.destroy(); state.forecastChart = null; }
    if ($("forecast-chart")?.parentElement) $("forecast-chart").parentElement.hidden = !window.Chart;
    if (window.Chart) {
      const values = hours.map((hour) => numeric(hour.heat_index));
      const pointColors = values.map((v) => heatColor(v));
      const options = chartOptions();
      options.plugins.legend.display = false;
      options.scales.y.suggestedMin = Math.floor(Math.min(...values, 28) - 1);
      options.scales.y.suggestedMax = Math.ceil(Math.max(...values, 34) + 1.5);
      state.forecastChart = new Chart($("forecast-chart"), {
        type: "line",
        data: {
          labels: hours.map((hour) => timeText(hour.time, true)),
          datasets: [{
            label: "Chỉ số nóng bức (°C)",
            data: values,
            borderColor: "#155eef",
            backgroundColor: (ctx) => areaGradient(ctx, "rgba(21, 94, 239, 0.22)", "rgba(14, 165, 164, 0.02)"),
            fill: true,
            borderWidth: 2.8,
            pointRadius: 5.5,
            pointHoverRadius: 7,
            pointBackgroundColor: "#ffffff",
            pointBorderColor: pointColors,
            pointBorderWidth: 2.8,
            tension: 0.34,
          }],
        },
        options,
        plugins: [heatThresholdsPlugin],
      });
    }
  }
  function alertKey(reading) {
    return `${reading?.id ?? ""}|${reading?.device_id ?? ""}|${reading?.created_at ?? ""}`;
  }
  function buildAlertItem(reading, isNew = false) {
    const level = warning(reading);
    const item = node("article", `alert-item ${level.cls}${isNew ? " is-new" : ""}`);
    const detail = node("div", "alert-detail");
    const heading = node("strong", "", level.plainLabel || level.label);
    if (isNew) heading.append(node("span", "alert-new-tag", "MỚI"));
    const stationLabel = readingStation(reading);
    detail.append(heading, node("p", "", `${stationLabel} · Chỉ số nóng bức ${measure(reading.heat_index, " °C")} · Nhiệt độ ${measure(reading.temperature, " °C")} · Độ ẩm ${measure(reading.humidity, " %")}`));
    // Máy chủ gộp bản tin liên tiếp thành một đợt: hiện khoảng thời gian và số bản tin.
    const when = reading.started_at && reading.ended_at
      ? `${timeText(reading.started_at, true)} – ${timeText(reading.ended_at)} · ${reading.readings ?? 1} bản tin · chỉ số cao nhất`
      : timeText(reading.created_at);
    item.append(node("span", "alert-symbol", level.level === "danger" ? "⚠" : "△"), detail, node("time", "alert-time", when));
    return item;
  }
  function renderAlerts(readings, newKeys = new Set()) {
    state.alerts = Array.isArray(readings) ? readings.slice(0, 50) : [];
    message("alert-message", state.alerts.length ? `${state.alerts.length} đợt nóng gần nhất (bản tin liên tiếp được gộp). Tự động cập nhật theo thời gian thực.` : "Không có bản đo vượt ngưỡng tại điểm đo này.");
    $("alert-list").replaceChildren(...state.alerts.map((reading) => buildAlertItem(reading, newKeys.has(alertKey(reading)))));
  }
  function setAlertLiveStatus(mode, text) {
    const pill = $("alert-live-status");
    if (!pill) return;
    pill.className = `alert-live-pill ${mode}`;
    const span = pill.querySelector("span");
    if (span) span.textContent = text;
  }
  function playAlertBeep(level) {
    if (!state.alertSound) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const now = ctx.currentTime;
      const freqs = level === "danger" ? [880, 1175, 880] : [740, 932];
      freqs.forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now + idx * 0.14);
        gain.gain.setValueAtTime(0.08, now + idx * 0.14);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.14 + 0.12);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(now + idx * 0.14);
        osc.stop(now + idx * 0.14 + 0.13);
      });
      setTimeout(() => { ctx.close?.().catch(() => {}); }, 700);
    } catch (_) { /* ignore audio errors */ }
  }
  const ALERT_POPUP_INTERVAL_MS = 10 * 60 * 1000;
  const ALERT_POPUP_KEY = "heatwatch.lastAlertPopup";
  function shouldPopAlert(level, now = Date.now()) {
    const rank = { normal: 0, caution: 1, danger: 2 }[level] ?? 0;
    let last = null;
    try { last = JSON.parse(localStorage.getItem(ALERT_POPUP_KEY) || "null"); } catch (_) { last = null; }
    const show = !last || !Number.isFinite(last.at) || now - last.at >= ALERT_POPUP_INTERVAL_MS
      || now < last.at || rank > (last.rank ?? 0);
    if (show) {
      try { localStorage.setItem(ALERT_POPUP_KEY, JSON.stringify({ at: now, rank })); } catch (_) { /* chế độ riêng tư */ }
    }
    return show;
  }
  function handleRealtimeAlert(reading) {
    if (!reading || numeric(reading.heat_index) === null) return;
    // Trạm mô phỏng không phải số đo thật: không đẩy vào danh sách cảnh báo, chuông hay thông báo.
    if (isSimulated(reading.device_id)) return;
    const key = alertKey(reading);
    if (!state.selectedId || isSimulated(state.selectedId) || reading.device_id === state.selectedId) {
      // Bản tin mới thuộc đợt đang diễn ra (cùng trạm, cách ≤ 30 phút) thì gộp vào đợt đó.
      const head = state.alerts[0];
      const gap = head ? parseTime(reading.created_at) - parseTime(head.ended_at || head.created_at) : NaN;
      let episode;
      if (head && head.device_id === reading.device_id && gap >= 0 && gap <= 30 * 60 * 1000) {
        const higher = numeric(reading.heat_index) > numeric(head.heat_index);
        episode = { ...(higher ? reading : head), started_at: head.started_at || head.created_at,
          ended_at: reading.created_at, created_at: reading.created_at, readings: (head.readings ?? 1) + 1 };
      } else {
        episode = { ...reading, started_at: reading.created_at, ended_at: reading.created_at, readings: 1 };
      }
      const rest = episode.readings > 1 ? state.alerts.slice(1) : state.alerts.filter((item) => alertKey(item) !== key);
      renderAlerts([episode, ...rest].slice(0, 50), new Set([alertKey(episode)]));
    }
    const navBadge = $("nav-alert-count");
    if (navBadge) {
      if (navBadge.hidden) {
        navBadge.textContent = "1";
        navBadge.hidden = false;
      }
      navBadge.classList.remove("pulse");
      void navBadge.offsetWidth;
      navBadge.classList.add("pulse");
    }
    // Không hiện thanh cảnh báo nổi. Tiếng bíp, thông báo trình duyệt (nếu bật): tối đa 10 phút/lần (trừ khi mức cảnh báo tăng lên).
    // Danh sách cảnh báo và số trên chuông vẫn cập nhật mỗi lần.
    void refresh();
    if (!shouldPopAlert(warning(reading).level)) return;
    playAlertBeep(warning(reading).level);
    if (state.alertNotify && "Notification" in window && Notification.permission === "granted") {
      try {
        const level = warning(reading);
        new Notification(`HeatWatch · ${level.label}`, {
          body: `${readingStation(reading)}: Heat Index ${measure(reading.heat_index, " °C")} (${measure(reading.temperature, " °C")}, ${measure(reading.humidity, "%")})`,
        });
      } catch (_) { /* ignore notification errors */ }
    }
  }
  function connectAlertStream() {
    if (typeof window.EventSource !== "function") {
      setAlertLiveStatus("error", "Trình duyệt không hỗ trợ SSE · Tự làm mới mỗi 15 giây");
      return;
    }
    if (state.alertSource) { state.alertSource.close(); state.alertSource = null; }
    setAlertLiveStatus("connecting", "Đang kết nối cảnh báo trực tiếp…");
    const source = new EventSource("/api/alerts/stream");
    state.alertSource = source;
    source.addEventListener("connected", () => {
      setAlertLiveStatus("live", "Đang theo dõi trực tiếp");
    });
    source.onopen = () => {
      setAlertLiveStatus("live", "Đang theo dõi trực tiếp");
    };
    source.addEventListener("alert", (event) => {
      try {
        const reading = JSON.parse(event.data);
        handleRealtimeAlert(reading);
      } catch (_) { /* ignore malformed event */ }
    });
    // Mọi bản tin MQTT mới (không vượt ngưỡng): tải lại số đo & chẩn đoán phần cứng ngay.
    source.addEventListener("reading", () => {
      clearTimeout(state.liveRefreshTimer);
      state.liveRefreshTimer = setTimeout(() => {
        if (!document.hidden && !$("device-dialog")?.open) void refresh();
      }, 800);
    });
    source.onerror = () => {
      setAlertLiveStatus("connecting", "Mất kết nối trực tiếp · Đang tự động nối lại…");
    };
  }

  async function loadDetails(id, generation) {
    if (!id) {
      renderHistory([]); renderAlerts([]);
      message("history-message", publicView ? "Chưa có điểm đo để xem lịch sử." : "Đăng ký hoặc chọn điểm đo để xem lịch sử.");
      forecastMessage(publicView ? "Chưa có điểm đo để xem dự báo." : "Đăng ký hoặc chọn điểm đo để xem dự báo.");
      message("alert-message", publicView ? "Chưa có điểm đo để xem cảnh báo." : "Đăng ký hoặc chọn điểm đo để xem cảnh báo.");
      return;
    }
    const params = new URLSearchParams({ device_id: id, limit: state.filters.limit });
    if (publicView) {
      if (state.filters.date) {
        params.set("start", `${state.filters.date}T00:00:00+07:00`);
        params.set("end", `${state.filters.date}T23:59:59+07:00`);
      } else {
        const hours = Number(state.filters.hours) || 3;
        const device = state.devices.find((entry) => entry.device_id === id);
        const anchor = parseTime(device?.latest?.created_at) || new Date();
        const startTime = new Date(anchor.getTime() - hours * 3600 * 1000);
        params.set("start", startTime.toISOString());
        params.set("end", anchor.toISOString());
      }
    } else {
      const sDate = state.filters.startDate || "";
      const eDate = state.filters.endDate || "";
      if (sDate && eDate && sDate === eDate) {
        const hours = Number(state.filters.hours) || 12;
        const dayStart = parseTime(`${sDate}T00:00:00+07:00`);
        const dayEnd = parseTime(`${sDate}T23:59:59+07:00`);
        const isToday = sDate === todayIsoDate();
        const endBound = isToday && dayEnd && Date.now() < dayEnd.getTime() ? new Date() : dayEnd;
        const startBound = dayStart && endBound
          ? new Date(Math.max(dayStart.getTime(), endBound.getTime() - hours * 3600 * 1000))
          : dayStart;
        if (startBound) params.set("start", startBound.toISOString());
        if (endBound) params.set("end", endBound.toISOString());
      } else {
        if (sDate) params.set("start", `${sDate}T00:00:00+07:00`);
        if (eDate) params.set("end", `${eDate}T23:59:59+07:00`);
      }
    }
    // Tab Cảnh báo chỉ hiển thị trạm IoT thật: khi đang chọn trạm mô phỏng thì lấy cảnh báo trạm thật.
    const alertQuery = isSimulated(id)
      ? new URLSearchParams({ limit: "50" })
      : new URLSearchParams({ device_id: id, limit: "50" });
    const results = await Promise.allSettled([
      api(`/api/sensor/history?${params}`),
      api(`/api/sensor/forecast?${new URLSearchParams({ device_id: id })}`),
      api(`/api/alerts?${alertQuery}`),
    ]);
    if (generation !== state.generation || id !== state.selectedId) return;
    if (results[0].status === "fulfilled") renderHistory(Array.isArray(results[0].value) ? results[0].value : []);
    else {
      renderHistory([]);
      message("history-message", `Không tải được lịch sử: ${results[0].reason.message}`, true);
    }
    if (results[1].status === "fulfilled") {
      try { renderForecast(results[1].value); }
      catch (error) { forecastMessage(error.message, true); }
    } else {
      const error = results[1].reason;
      const friendlyForecast = publicView && ["insufficient_data", "stale_data"].includes(error.code)
        ? "Hệ thống đang thu thập thêm dữ liệu (cần đủ 12 giờ liên tục) để dự báo 5 giờ tới."
        : `Chưa có dự báo · ${error.message}`;
      forecastMessage(friendlyForecast, !["insufficient_data", "model_unavailable", "stale_data"].includes(error.code));
    }
    if (results[2].status === "fulfilled") renderAlerts(Array.isArray(results[2].value) ? results[2].value : []);
    else { $("alert-list").replaceChildren(); message("alert-message", `Không tải được cảnh báo: ${results[2].reason.message}`, true); }
  }

  async function refresh() {
    if (state.busy) { state.queued = true; return; }
    state.busy = true;
    $("refresh-button").disabled = true;
    const generation = ++state.generation;
    try {
      const devices = await api("/api/devices");
      if (!Array.isArray(devices)) throw new Error("Danh sách thiết bị không hợp lệ.");
      state.devices = devices;
      // Mặc định chọn thiết bị thật (không phải trạm ảo) đang bật, rồi mới tới trạm khác.
      if (!devices.some((device) => device.device_id === state.selectedId && (!publicView || device.enabled))) {
        state.selectedId = devices.find((device) => device.enabled && !device.is_virtual)?.device_id
          || devices.find((device) => device.enabled)?.device_id || (publicView ? "" : devices[0]?.device_id) || "";
      }
      renderDevices();
      renderReading(devices.find((device) => device.device_id === state.selectedId));
      renderMap();
      if (adminView && $("device-detail-dialog")?.open && state.detailDeviceId) {
        const activeDetail = devices.find((device) => device.device_id === state.detailDeviceId);
        if (activeDetail) renderDeviceDetailDialog(activeDetail);
      }
      $("global-error").hidden = true;
      $("connection-status").textContent = publicView ? "Đang hoạt động" : "Đã kết nối máy chủ";
      $("connection-dot").className = "status-dot";
      const now = new Date();
      $("sync-time").textContent = clockFormat.format(now);
      $("sync-date").textContent = `${dateFormat.format(now)} · Giờ Việt Nam`;
      await loadDetails(state.selectedId, generation);
    } catch (error) {
      $("global-error").textContent = `Không kết nối được dữ liệu máy chủ: ${error.message} Chọn “Làm mới” để thử lại. Các dữ liệu đang hiển thị (nếu có) thuộc lần đồng bộ trước.`;
      $("global-error").hidden = false;
      $("connection-status").textContent = "Mất kết nối máy chủ";
      $("connection-dot").className = "status-dot error";
      if (!state.devices.length && $("device-rows")) emptyRow("device-rows", 6, "Không tải được danh sách thiết bị. Hãy kiểm tra Flask và MySQL rồi chọn Làm mới.");
    } finally {
      state.busy = false;
      $("refresh-button").disabled = false;
      if (state.queued) { state.queued = false; void refresh(); }
    }
  }
  async function selectDevice(id, focus) {
    state.selectedId = id;
    $("device-select").value = id;
    if ($("history-device-select")) $("history-device-select").value = id;
    const generation = ++state.generation;
    const device = state.devices.find((entry) => entry.device_id === id);
    renderReading(device);
    renderStationList();
    renderHistory([]);
    $("alert-list").replaceChildren();
    message("history-message", "Đang tải lịch sử…");
    forecastMessage("Đang tải dự báo LSTM…");
    message("alert-message", "Đang tải cảnh báo…");
    if (focus) {
      $(publicView ? "public-current" : "overview").scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
      const position = trustedPosition(device);
      if (state.map && position) state.map.setView([position.latitude, position.longitude], 13);
    }
    await loadDetails(id, generation);
  }

  function setPublicTab(tab, updateHash = true) {
    if (!publicView) return;
    const allowed = ["weather", "alerts"];
    const target = allowed.includes(tab) ? tab : "weather";
    document.body?.setAttribute?.("data-active-tab", target);
    document.querySelectorAll(".public-header .nav-item").forEach((item) => {
      const itemTab = item.dataset?.tabTarget || item.getAttribute?.("href")?.replace(/^#/, "");
      item.classList?.toggle("active", itemTab === target);
    });
    if (updateHash && window.history?.replaceState) {
      window.history.replaceState(null, "", `#${target}`);
    }
    if (target === "weather") {
      setTimeout(() => {
        state.map?.invalidateSize();
        if (!state.hasFittedLocations) fitMap();
      }, 60);
    }
    window.scrollTo?.({ top: 0, behavior: "instant" });
  }

  function setAdminTab(tab, updateHash = true) {
    if (!adminView) return;
    const titles = {
      overview: "Tổng quan",
      devices: "Quản lý thiết bị",
      history: "Lịch sử & Xuất CSV",
      forecast: "Dự báo & Đánh giá AI",
      alerts: "Cảnh báo trực tiếp",
      users: "Người dùng",
      "telegram-bot": "Cài đặt bot Telegram",
      support: "Yêu cầu hỗ trợ",
    };
    const target = Object.prototype.hasOwnProperty.call(titles, tab) ? tab : "overview";
    document.body?.setAttribute?.("data-active-tab", target);
    if ($("admin-page-title")) $("admin-page-title").textContent = titles[target];
    document.querySelectorAll(".sidebar .nav-item").forEach((item) => {
      const itemTab = item.dataset?.adminTab || item.getAttribute?.("href")?.replace(/^#/, "");
      item.classList?.toggle("active", itemTab === target);
    });
    if (updateHash && window.history?.replaceState) {
      window.history.replaceState(null, "", `#${target}`);
    }
    if (target === "overview") {
      setTimeout(() => {
        state.map?.invalidateSize();
        if (!state.hasFittedLocations) fitMap();
      }, 60);
    } else if (target === "history" || target === "forecast") {
      setTimeout(() => {
        state.historyChart?.resize();
        state.forecastChart?.resize();
      }, 60);
    }
    if (target === "users") void loadUsers();
    if (target === "telegram-bot") void loadTelegramBot();
    if (target === "support") void loadSupportRequests();
    window.scrollTo?.({ top: 0, behavior: "instant" });
  }

  // Yêu cầu hỗ trợ (chỉ trang quản trị): xem, đổi trạng thái, trả lời về Telegram người dùng.
  async function loadSupportRequests() {
    if (!adminView) return;
    const msg = $("support-message");
    const list = $("support-list");
    if (!list) return;
    try {
      const data = await api("/api/admin/support");
      const rows = Array.isArray(data.requests) ? data.requests : [];
      if (msg) msg.textContent = `${rows.length} yêu cầu · ${rows.filter((r) => r.status === "Mới").length} yêu cầu mới`;
      if (!rows.length) {
        list.innerHTML = `<div class="empty-cell">Chưa có yêu cầu hỗ trợ nào.</div>`;
        return;
      }
      list.innerHTML = rows.map((r) => `
        <div class="panel" style="padding:14px;border:1px solid rgba(148,163,184,.25);" data-support-id="${r.id}">
          <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center;">
            <strong>#${r.id} · ${escapeHtml(r.category)} · ${escapeHtml(r.phone_masked || "Khách")}</strong>
            <small style="opacity:.75;">${escapeHtml(r.created_at || "")}${r.telegram_chat_id ? " · Có Telegram" : " · Chưa liên kết Telegram"}</small>
          </div>
          <p style="margin:8px 0;white-space:pre-wrap;">${escapeHtml(r.description)}</p>
          <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;">
            <div>
              <label class="form-label" style="font-size:12px;">Trạng thái</label>
              <select class="form-select form-select-sm support-status">
                ${["Mới", "Đang xử lý", "Đã xong"].map((st) => `<option value="${st}" ${r.status === st ? "selected" : ""}>${st}</option>`).join("")}
              </select>
            </div>
            <div style="flex:1;min-width:220px;">
              <label class="form-label" style="font-size:12px;">Trả lời người dùng</label>
              <input class="form-control form-control-sm support-reply" value="${escapeHtml(r.admin_reply || "")}" placeholder="Nhập câu trả lời (gửi về Telegram nếu đã liên kết)…">
            </div>
            <button class="btn btn-sm btn-primary support-save" type="button">Lưu &amp; Gửi</button>
          </div>
        </div>
      `).join("");
      list.querySelectorAll(".support-save").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const card = btn.closest("[data-support-id]");
          const id = card?.getAttribute("data-support-id");
          const status = card?.querySelector(".support-status")?.value;
          const reply = card?.querySelector(".support-reply")?.value || "";
          btn.disabled = true;
          try {
            const res = await api(`/api/admin/support/${id}`, {
              method: "POST",
              body: JSON.stringify({ status, reply }),
            });
            if (msg) msg.textContent = res.telegram_sent
              ? `Đã cập nhật #${id} và gửi trả lời về Telegram.`
              : `Đã cập nhật yêu cầu #${id}.`;
            await loadSupportRequests();
          } catch (err) {
            if (msg) msg.textContent = err.message || "Không cập nhật được yêu cầu hỗ trợ.";
            btn.disabled = false;
          }
        });
      });
    } catch (err) {
      if (msg) msg.textContent = err.message || "Không tải được danh sách hỗ trợ.";
    }
  }
  $("support-refresh")?.addEventListener("click", () => void loadSupportRequests());

  // Cài đặt bot Telegram (chỉ trang quản trị): xem/đổi/xóa ảnh đại diện bot.
  async function loadTelegramBot() {
    if (!adminView) return;
    const infoLine = $("bot-info-line");
    const curImg = $("bot-current-photo");
    const noImg = $("bot-no-photo");
    const removeBtn = $("bot-photo-remove");
    try {
      const data = await api("/api/admin/telegram-bot");
      if (!data.configured) {
        if (infoLine) infoLine.textContent = "Chưa cấu hình TELEGRAM_BOT_TOKEN trong backend/.env.";
        if (curImg) curImg.hidden = true;
        if (noImg) noImg.hidden = false;
        if (removeBtn) removeBtn.disabled = true;
        return;
      }
      const handle = data.username ? `@${data.username}` : (data.name || "Bot Telegram");
      if (infoLine) infoLine.textContent = `Bot: ${handle}`;
      if (data.has_photo && data.photo_url) {
        if (curImg) {
          curImg.src = data.photo_url;
          curImg.hidden = false;
        }
        if (noImg) noImg.hidden = true;
        if (removeBtn) removeBtn.disabled = false;
      } else {
        if (curImg) curImg.hidden = true;
        if (noImg) noImg.hidden = false;
        if (removeBtn) removeBtn.disabled = true;
      }
    } catch (err) {
      if (infoLine) infoLine.textContent = err.message || "Không tải được thông tin bot.";
    }
  }

  function initTelegramBotPanel() {
    if (!adminView) return;
    const input = $("bot-photo-input");
    const preview = $("bot-preview-photo");
    const noPreview = $("bot-no-preview");
    const saveBtn = $("bot-photo-save");
    const removeBtn = $("bot-photo-remove");
    const status = $("bot-photo-status");
    const refreshBtn = $("bot-refresh");
    let previewUrl = null;

    refreshBtn?.addEventListener("click", () => void loadTelegramBot());
    input?.addEventListener("change", () => {
      const file = input.files?.[0];
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
        previewUrl = null;
      }
      if (status) status.textContent = "";
      if (!file) {
        if (preview) preview.hidden = true;
        if (noPreview) noPreview.hidden = false;
        if (saveBtn) saveBtn.disabled = true;
        return;
      }
      if (!["image/jpeg", "image/png"].includes(file.type)) {
        if (status) status.textContent = "Chỉ hỗ trợ ảnh định dạng JPG hoặc PNG.";
        if (preview) preview.hidden = true;
        if (noPreview) noPreview.hidden = false;
        if (saveBtn) saveBtn.disabled = true;
        return;
      }
      if (file.size > 2 * 1024 * 1024) {
        if (status) status.textContent = "Ảnh quá lớn (tối đa 2 MB).";
        if (preview) preview.hidden = true;
        if (noPreview) noPreview.hidden = false;
        if (saveBtn) saveBtn.disabled = true;
        return;
      }
      previewUrl = URL.createObjectURL(file);
      if (preview) {
        preview.src = previewUrl;
        preview.hidden = false;
      }
      if (noPreview) noPreview.hidden = true;
      if (saveBtn) saveBtn.disabled = false;
    });

    saveBtn?.addEventListener("click", async () => {
      const file = input?.files?.[0];
      if (!file) return;
      saveBtn.disabled = true;
      if (status) status.textContent = "Đang tải ảnh lên Telegram…";
      try {
        const form = new FormData();
        form.append("photo", file);
        const csrf = document.getElementById("admin-csrf")?.content || "";
        const res = await fetch("/api/admin/telegram-bot/photo", {
          method: "POST",
          headers: csrf ? { "X-CSRF-Token": csrf } : {},
          body: form,
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || "Không cập nhật được ảnh.");
        if (status) status.textContent = data.message || "Đã cập nhật ảnh đại diện bot.";
        if (input) input.value = "";
        if (preview) preview.hidden = true;
        if (noPreview) noPreview.hidden = false;
        await loadTelegramBot();
      } catch (err) {
        if (status) status.textContent = err.message || "Lỗi tải ảnh.";
        saveBtn.disabled = false;
      }
    });

    removeBtn?.addEventListener("click", async () => {
      removeBtn.disabled = true;
      if (status) status.textContent = "Đang xóa ảnh đại diện bot…";
      try {
        const data = await api("/api/admin/telegram-bot/photo", { method: "DELETE" });
        if (status) status.textContent = data.message || "Đã xóa ảnh đại diện bot.";
        await loadTelegramBot();
      } catch (err) {
        if (status) status.textContent = err.message || "Không xóa được ảnh.";
        removeBtn.disabled = false;
      }
    });
  }
  initTelegramBotPanel();

  // Người dùng app (chỉ trang quản trị): số điện thoại che, xem số khi bấm, đặt mật khẩu tạm, khóa/mở.
  async function loadUsers() {
    const rows = $("user-rows");
    if (!rows || !adminView) return;
    const message = $("users-message");
    try {
      const data = await api("/api/admin/users");
      const users = Array.isArray(data.users) ? data.users : [];
      if (message) message.textContent = `${users.length} tài khoản · ${users.filter((u) => u.links?.telegram).length} đã liên kết Telegram`;
      if (!users.length) {
        const empty = node("td", "empty-cell", "Chưa có ai đăng ký.");
        empty.colSpan = 5;
        const line = node("tr");
        line.append(empty);
        rows.replaceChildren(line);
        return;
      }
      rows.replaceChildren(...users.map(userRow));
    } catch (error) {
      if (message) message.textContent = error.message;
    }
  }

  function showTempPassword(phoneMasked, password) {
    const box = $("user-temp-password");
    if (!box) return;
    if ($("user-temp-title")) $("user-temp-title").textContent = `Mật khẩu tạm cho ${phoneMasked || "tài khoản"} (chỉ hiện một lần)`;
    if ($("user-temp-value")) $("user-temp-value").textContent = password || "";
    box.hidden = false;
    box.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }
  function hideTempPassword() {
    const box = $("user-temp-password");
    if (!box) return;
    box.hidden = true;
    if ($("user-temp-value")) $("user-temp-value").textContent = "";
  }

  function userRow(user) {
    const row = node("tr");
    // Tài khoản email: tên + email che; tài khoản cũ đăng ký bằng số điện thoại: số che + nút "Xem số".
    const label = user.full_name || user.email_masked || user.phone_masked || "—";
    const phone = node("td");
    phone.append(node("strong", "", label));
    if (user.full_name && user.email_masked) phone.append(node("span", "device-id", user.email_masked));
    if (user.phone_masked) {
      const shown = node("span", "device-id", user.phone_masked);
      const reveal = node("button", "text-button", "Xem số");
      reveal.type = "button";
      reveal.addEventListener("click", async () => {
        try {
          const data = await api(`/api/admin/users/${encodeURIComponent(user.id)}/phone`);
          shown.textContent = data.phone;
          reveal.remove();
        } catch (error) { toast(error.message); }
      });
      phone.append(shown, " ", reveal);
    }
    const linked = (on) => badge(on ? "Đã liên kết" : "Chưa", on ? "normal" : "neutral");
    const telegram = node("td"); telegram.append(linked(Boolean(user.links?.telegram)));
    const status = node("td");
    status.append(badge(user.locked ? "Đã khóa" : "Hoạt động", user.locked ? "danger" : "normal"));
    if (user.must_change_password) status.append(node("span", "device-id", "Đang dùng mật khẩu tạm"));
    const actions = node("td");
    const controls = node("div", "device-actions");
    const reset = node("button", "text-button", "Đặt lại mật khẩu");
    reset.type = "button";
    reset.addEventListener("click", async () => {
      if (!window.confirm(`Đặt mật khẩu tạm cho ${label}? Mọi phiên đăng nhập của tài khoản này sẽ hết hiệu lực.`)) return;
      try {
        const data = await api(`/api/admin/users/${encodeURIComponent(user.id)}/reset-password`, { method: "POST" });
        showTempPassword(label, data.temporary_password);
        void loadUsers();
      } catch (error) { toast(error.message); }
    });
    const lock = node("button", user.locked ? "text-button" : "text-button danger", user.locked ? "Mở khóa" : "Khóa");
    lock.type = "button";
    lock.addEventListener("click", async () => {
      if (!user.locked && !window.confirm(`Khóa tài khoản ${label}? Người dùng sẽ bị đăng xuất.`)) return;
      try {
        await api(`/api/admin/users/${encodeURIComponent(user.id)}/lock`, { method: "POST", body: JSON.stringify({ locked: !user.locked }) });
        void loadUsers();
      } catch (error) { toast(error.message); }
    });
    controls.append(reset, lock);
    actions.append(controls);
    row.append(phone, node("td", "", timeText(user.created_at)), telegram, status, actions);
    return row;
  }

  function showStationDetails() {
    if (publicView) {
      // Trang công khai chỉ còn tab Thời tiết / Cảnh báo: chuyển thẻ thời tiết sang đúng trạm đang chọn.
      const device = state.devices.find((entry) => entry.device_id === state.selectedId);
      if (device) {
        window.HeatWatchWeather?.selectStation?.({ ...device, name: stationName(device) }, trustedPosition(device));
      }
      if (document.body?.dataset.activeTab !== "weather") setPublicTab("weather", true);
      setTimeout(() => $("weather-current")?.scrollIntoView({ behavior: "smooth", block: "center" }), 80);
      return;
    }
    $("station-detail")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function openDeviceDialog(device = null) {
    state.editingId = device?.device_id || null;
    $("device-dialog-title").textContent = device ? "Cập nhật thiết bị" : "Thêm thiết bị";
    $("device-form").reset();
    $("form-device-id").value = device?.device_id || "";
    $("form-device-id").readOnly = Boolean(device);
    $("form-device-name").value = device?.name || "";
    const position = trustedPosition(device);
    $("form-latitude").value = position?.latitude ?? "";
    $("form-longitude").value = position?.longitude ?? "";
    $("form-latitude").required = !device;
    $("form-longitude").required = !device;
    $("form-enabled").checked = device ? Boolean(device.enabled) : true;
    $("form-error").hidden = true;
    $("device-dialog").showModal();
  }
  async function saveDevice(event) {
    event.preventDefault();
    if (!$("device-form").reportValidity()) return;
    $("save-device").disabled = true;
    $("form-error").hidden = true;
    const data = { device_id: $("form-device-id").value.trim(), name: $("form-device-name").value.trim(), enabled: $("form-enabled").checked };
    const latitude = $("form-latitude").value.trim(), longitude = $("form-longitude").value.trim();
    if (latitude || longitude) {
      if (!latitude || !longitude) {
        $("form-error").textContent = "Cần nhập cả vĩ độ và kinh độ, hoặc để trống cả hai khi chỉ sửa tên thiết bị.";
        $("form-error").hidden = false;
        $("save-device").disabled = false;
        return;
      }
      data.latitude = Number(latitude);
      data.longitude = Number(longitude);
    }
    try {
      await api(state.editingId ? `/api/devices/${encodeURIComponent(state.editingId)}` : "/api/devices", { method: state.editingId ? "PUT" : "POST", body: JSON.stringify(data) });
      $("device-dialog").close();
      toast(state.editingId ? "Đã cập nhật thiết bị." : "Đã thêm thiết bị. Chờ trạm gửi bản đo đầu tiên.");
      if (!state.selectedId) state.selectedId = data.device_id;
      await refresh();
    } catch (error) {
      $("form-error").textContent = error.message;
      $("form-error").hidden = false;
    } finally { $("save-device").disabled = false; }
  }
  async function disableDevice(device, button) {
    if (!window.confirm(`Tắt điểm đo “${stationName(device)}”? Lịch sử đo được giữ lại. Bạn có thể bật lại trong phần Sửa.`)) return;
    button.disabled = true;
    try {
      await api(`/api/devices/${encodeURIComponent(device.device_id)}`, { method: "DELETE" });
      toast("Đã tắt thiết bị và giữ lại lịch sử.");
      await refresh();
    } catch (error) { toast(`Không tắt được thiết bị: ${error.message}`); }
    finally { button.disabled = false; }
  }
  function syncAdminHistoryRangeVisibility() {
    if (!adminView) return;
    const startVal = $("history-start")?.value || "";
    const endVal = $("history-end")?.value || "";
    const sameDay = Boolean(startVal && endVal && startVal === endVal);
    const wrap = $("history-range-wrap");
    if (wrap) wrap.hidden = !sameDay;
  }
  async function applyHistory(event) {
    event.preventDefault();
    const startDate = $("history-start")?.value || "";
    const endDate = $("history-end")?.value || "";
    if (startDate && endDate && startDate > endDate) { toast("Ngày bắt đầu cần trước hoặc bằng ngày kết thúc."); return; }
    syncAdminHistoryRangeVisibility();
    const rangeVal = Number($("history-limit")?.value) || 12;
    state.filters = { limit: "500", startDate, endDate, hours: rangeVal, date: "" };
    await selectDevice(state.selectedId, false);
  }
  function exportHistory() {
    if (!state.history.length) return;
    const safeCell = (value) => {
      let text = String(value ?? "");
      if (/^[=+@\-\t\r]/.test(text)) text = `'${text}`;
      return `"${text.replaceAll('"', '""')}"`;
    };
    const records = [["Mã thiết bị", "Thời gian (UTC+7)", "Nhiệt độ (°C)", "Độ ẩm (%)", "Chỉ số nóng bức (°C)", "Mưa", "Bụi ước tính – chưa hiệu chuẩn (µg/m³)", "Cảnh báo"], ...state.history.map((reading) => [reading.device_id, timeText(reading.created_at), reading.temperature, reading.humidity, reading.heat_index, reading.rain_detected == null ? "" : rainText(reading.rain_detected), reading.dust_ug_m3, warning(reading).label])];
    const blob = new Blob(["\uFEFF", records.map((record) => record.map(safeCell).join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = node("a");
    anchor.href = url;
    anchor.download = `heatwatch-${state.selectedId.replace(/[^a-zA-Z0-9_.-]/g, "_")}-history.csv`;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  $("theme-toggle")?.addEventListener("click", () => {
    document.body?.classList?.toggle("theme-dark");
    if (state.history.length) renderHistory(state.history);
  });
  $("station-search").addEventListener("input", (event) => { state.search = event.target.value; renderStationList(); });
  if (publicView) {
    $("open-station-detail")?.addEventListener("click", (event) => { event.preventDefault(); showStationDetails(); });
    $("station-detail")?.addEventListener("toggle", () => {
      if ($("station-detail").open) { state.historyChart?.resize(); state.forecastChart?.resize(); }
    });
  }
  $("refresh-button").addEventListener("click", () => {
    if (publicView) window.HeatWatchWeather?.refresh();
    void refresh();
  });
  $("device-select").addEventListener("change", (event) => { void selectDevice(event.target.value, true); });
  $("history-device-select")?.addEventListener("change", (event) => { void selectDevice(event.target.value, false); });
  $("fit-map").addEventListener("click", fitMap);
  $("toggle-thermal-layer")?.addEventListener("click", (event) => {
    state.showThermal = !state.showThermal;
    const btn = event.currentTarget;
    btn.classList.toggle("active", state.showThermal);
    btn.setAttribute("aria-pressed", String(state.showThermal));
    renderMap();
  });
  $("add-device")?.addEventListener("click", () => openDeviceDialog());
  $("open-selected-detail")?.addEventListener("click", () => {
    if (state.selectedId) openDeviceDetailDialog(state.selectedId);
  });
  $("close-detail-dialog")?.addEventListener("click", () => $("device-detail-dialog").close());
  $("detail-dialog-close-btn")?.addEventListener("click", () => $("device-detail-dialog").close());
  $("detail-dialog-overview")?.addEventListener("click", () => {
    const id = state.detailDeviceId;
    $("device-detail-dialog").close();
    if (id) {
      setAdminTab("overview", true);
      void selectDevice(id, true);
    }
  });
  $("detail-dialog-edit")?.addEventListener("click", () => {
    const device = state.devices.find((entry) => entry.device_id === state.detailDeviceId);
    $("device-detail-dialog").close();
    if (device) openDeviceDialog(device);
  });
  $("close-dialog")?.addEventListener("click", () => $("device-dialog").close());
  $("cancel-dialog")?.addEventListener("click", () => $("device-dialog").close());
  $("device-form")?.addEventListener("submit", saveDevice);
  $("history-filter")?.addEventListener("submit", applyHistory);
  $("history-start")?.addEventListener("change", syncAdminHistoryRangeVisibility);
  $("history-end")?.addEventListener("change", syncAdminHistoryRangeVisibility);
  $("clear-history")?.addEventListener("click", () => {
    const today = todayIsoDate();
    if ($("history-start")) $("history-start").value = today;
    if ($("history-end")) $("history-end").value = today;
    if ($("history-limit")) $("history-limit").value = "12";
    syncAdminHistoryRangeVisibility();
    state.filters = { limit: "500", startDate: today, endDate: today, hours: 12, date: "" };
    void selectDevice(state.selectedId, false);
  });
  $("export-history")?.addEventListener("click", exportHistory);
  document.querySelectorAll("[data-history-hours]").forEach((btn) => btn.addEventListener("click", () => {
    const nextHours = Number(btn.dataset.historyHours) || 3;
    const hadDate = Boolean(state.filters.date);
    if (!hadDate && state.filters.hours === nextHours) return;
    state.filters.hours = nextHours;
    state.filters.date = "";
    if ($("history-date")) {
      $("history-date").value = "";
      $("history-date").closest(".history-date-picker")?.classList.remove("active");
    }
    document.querySelectorAll("[data-history-hours]").forEach((el) => el.classList.toggle("active", el === btn));
    if (state.selectedId) void selectDevice(state.selectedId, false);
  }));
  $("history-date")?.addEventListener("change", (event) => {
    const picked = event.target.value || "";
    state.filters.date = picked;
    event.target.closest(".history-date-picker")?.classList.toggle("active", Boolean(picked));
    document.querySelectorAll("[data-history-hours]").forEach((el) => {
      el.classList.toggle("active", !picked && Number(el.dataset.historyHours) === state.filters.hours);
    });
    if (state.selectedId) void selectDevice(state.selectedId, false);
  });
  document.querySelectorAll(".nav-item, [data-tab-target], [data-admin-tab]").forEach((link) => link.addEventListener("click", (event) => {
    if (publicView) {
      const target = link.dataset?.tabTarget || link.getAttribute?.("href")?.replace(/^#/, "");
      if (["weather", "points", "overview", "alerts"].includes(target)) {
        event.preventDefault();
        setPublicTab(target, true);
        return;
      }
    }
    if (adminView) {
      const target = link.dataset?.adminTab || link.getAttribute?.("href")?.replace(/^#/, "");
      if (["overview", "devices", "history", "forecast", "alerts", "users", "telegram-bot", "support"].includes(target)) {
        event.preventDefault();
        setAdminTab(target, true);
        return;
      }
    }
    document.querySelectorAll(".nav-item").forEach((item) => item.classList.remove("active"));
    link.classList.add("active");
  }));
  $("users-refresh")?.addEventListener("click", () => void loadUsers());
  $("user-temp-close")?.addEventListener("click", hideTempPassword);
  $("user-temp-copy")?.addEventListener("click", async () => {
    const val = $("user-temp-value")?.textContent || "";
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      toast("Đã sao chép mật khẩu tạm.");
    } catch (_) {
      toast("Hãy bôi đen mật khẩu tạm để sao chép.");
    }
  });
  if (adminView) {
    const today = todayIsoDate();
    if ($("history-start")) $("history-start").value = today;
    if ($("history-end")) $("history-end").value = today;
    if ($("history-limit")) $("history-limit").value = "12";
    state.filters = { limit: "500", startDate: today, endDate: today, hours: 12, date: "" };
    syncAdminHistoryRangeVisibility();
    const initialAdminTab = (window.location?.hash || "").replace(/^#/, "");
    setAdminTab(["overview", "devices", "history", "forecast", "alerts", "users", "telegram-bot", "support"].includes(initialAdminTab) ? initialAdminTab : "overview", false);
    window.addEventListener?.("hashchange", () => {
      const nextTab = (window.location?.hash || "").replace(/^#/, "");
      if (["overview", "devices", "history", "forecast", "alerts", "users", "telegram-bot", "support"].includes(nextTab)) setAdminTab(nextTab, false);
    });
  }
  if (publicView) {
    const today = todayIsoDate();
    state.filters.date = today;
    if ($("history-date")) {
      $("history-date").value = today;
      $("history-date").closest(".history-date-picker")?.classList.add("active");
    }
    document.querySelectorAll("[data-history-hours]").forEach((el) => el.classList.remove("active"));
    const initialTab = (window.location?.hash || "").replace(/^#/, "");
    setPublicTab(["weather", "alerts"].includes(initialTab) ? initialTab : "weather", false);
    window.addEventListener?.("hashchange", () => {
      const nextTab = (window.location?.hash || "").replace(/^#/, "");
      if (["weather", "alerts"].includes(nextTab)) setPublicTab(nextTab, false);
    });
  }
  $("alert-sound-toggle")?.addEventListener("click", (event) => {
    state.alertSound = !state.alertSound;
    const btn = event.currentTarget;
    btn.setAttribute("aria-pressed", String(state.alertSound));
    btn.textContent = state.alertSound ? "🔊 Âm thanh: Bật" : "🔇 Âm thanh";
    if (state.alertSound) playAlertBeep("caution");
  });
  $("alert-notify-toggle")?.addEventListener("click", async (event) => {
    const btn = event.currentTarget;
    if (!("Notification" in window)) {
      toast("Trình duyệt không hỗ trợ thông báo hệ thống.");
      return;
    }
    if (state.alertNotify) {
      state.alertNotify = false;
      btn.setAttribute("aria-pressed", "false");
      btn.textContent = "🔔 Thông báo";
      return;
    }
    const perm = Notification.permission === "granted" ? "granted" : await Notification.requestPermission();
    state.alertNotify = perm === "granted";
    btn.setAttribute("aria-pressed", String(state.alertNotify));
    btn.textContent = state.alertNotify ? "🔔 Thông báo: Bật" : "🔔 Thông báo";
    toast(state.alertNotify ? "Đã bật thông báo trình duyệt cho cảnh báo nóng bức." : "Chưa được cấp quyền thông báo trình duyệt.");
  });
  async function loadModelMetrics() {
    const panel = $("model-metrics-panel");
    if (!panel) return;
    try {
      const data = await api("/api/model/metrics");
      if (!data?.available || !data?.metrics?.overall) {
        message("metric-message", data?.message || "Chưa có báo cáo đánh giá mô hình.");
        if ($("metric-source-badge")) $("metric-source-badge").textContent = "Chưa có báo cáo";
        if ($("metric-body")) $("metric-body").hidden = true;
        return;
      }
      const overall = data.metrics.overall;
      $("metric-mae").textContent = `${Number(overall.mae).toFixed(4)} °C`;
      $("metric-rmse").textContent = `${Number(overall.rmse).toFixed(4)} °C`;
      $("metric-r2").textContent = Number(overall.r2).toFixed(4);
      const srcLabel = data.source === "mysql" ? "Dữ liệu thực MySQL" : data.source === "csv" ? "Dữ liệu mô phỏng (CSV)" : "Dữ liệu mẫu kiểm thử";
      if ($("metric-source-badge")) {
        $("metric-source-badge").textContent = srcLabel;
        $("metric-source-badge").className = `badge-status ${data.source === "mysql" ? "normal" : "caution"}`;
      }
      $("metric-meta").textContent = `Huấn luyện lúc ${timeText(data.trained_at)} · ${data.train_samples} mẫu train / ${data.test_samples} mẫu test (${data.total_valid_hours} giờ hợp lệ).`
        + (data.source === "mysql" ? "" : " Chỉ số đo trên dữ liệu huấn luyện, chưa phải trên số đo của trạm IoT thật — xem thẻ \"Dữ liệu trạm thật\" bên dưới.");
      const rows = (data.metrics.per_horizon || []).map((item) => {
        const tr = node("tr");
        tr.append(
          node("td", "", `+${item.horizon_hour} giờ`),
          node("td", "", Number(item.mae).toFixed(4)),
          node("td", "", Number(item.rmse).toFixed(4)),
          node("td", "", Number(item.r2).toFixed(4)),
        );
        return tr;
      });
      $("metric-horizon-rows").replaceChildren(...rows);
      message("metric-message", "");
      $("metric-body").hidden = false;
    } catch (error) {
      message("metric-message", `Không tải được chỉ số đánh giá: ${error.message}`, true);
    }
  }
  async function loadRealDataStatus() {
    const panel = $("real-data-panel");
    if (!panel) return;
    const badge = $("real-data-badge");
    try {
      const data = await api("/api/model/real-data-status");
      const stations = data?.stations || [];
      if (!stations.length) {
        message("real-data-message", "Chưa có số đo nào từ trạm IoT thật. Dự báo và chỉ số đánh giá hiện chỉ có trên trạm mô phỏng.");
        if (badge) { badge.textContent = "Chưa có dữ liệu"; badge.className = "badge-status caution"; }
        $("real-data-rows").replaceChildren();
        return;
      }
      const anyEval = stations.some((item) => item.eval_ready);
      const anyForecast = stations.some((item) => item.forecast_ready);
      if (badge) {
        badge.textContent = anyEval ? "Đủ để đánh giá" : anyForecast ? "Đủ để dự báo" : "Chưa đủ 12 giờ";
        badge.className = `badge-status ${anyEval ? "normal" : "caution"}`;
      }
      const rows = stations.map((item) => {
        const row = node("div", "real-data-row");
        const head = node("div", "real-data-head");
        head.append(
          node("strong", "", stationCode(item.device_id)),
          node("span", `badge-status ${item.online ? "normal" : "neutral"}`, item.online ? "Đang gửi" : "Đã ngắt"),
        );
        const forecastText = item.forecast_ready
          ? `Dự báo: đủ (${item.current_run_hours} giờ liên tục đến hiện tại).`
          : item.online
            ? `Dự báo: đang chạy ${item.current_run_hours}/${item.lookback_hours} giờ liên tục, còn ${item.hours_to_forecast} giờ.`
            : `Dự báo: trạm không gửi trong giờ vừa qua; cần ${item.lookback_hours} giờ liên tục kể từ khi bật lại.`;
        const evalPct = Math.min(100, Math.round((100 * item.eval_windows) / item.eval_target_windows));
        const evalText = item.eval_ready
          ? `Đánh giá LSTM: đủ ${item.eval_windows} cửa sổ 17 giờ.`
          : `Đánh giá LSTM: ${item.eval_windows}/${item.eval_target_windows} cửa sổ 17 giờ (${evalPct}%).`;
        const bar = node("div", "real-data-bar");
        const fill = node("span");
        fill.style.width = `${evalPct}%`;
        bar.append(fill);
        bar.setAttribute("role", "progressbar");
        bar.setAttribute("aria-valuenow", String(evalPct));
        bar.setAttribute("aria-valuemin", "0");
        bar.setAttribute("aria-valuemax", "100");
        bar.setAttribute("aria-label", "Tiến độ dữ liệu để đánh giá LSTM");
        row.append(
          head,
          node("p", "", `Tổng ${item.total_hours} giờ có số đo · ${item.run_count} đoạn · dài nhất ${item.longest_run_hours} giờ liên tục · giờ gần nhất ${item.last_hour || "—"}.`),
          node("p", "", forecastText),
          node("p", "", evalText),
          bar,
        );
        return row;
      });
      $("real-data-rows").replaceChildren(...rows);
      message("real-data-message", "");
    } catch (error) {
      message("real-data-message", `Không tải được thống kê dữ liệu thật: ${error.message}`, true);
      if (badge) badge.textContent = "Lỗi";
    }
  }
  initMap();
  window.addEventListener("resize", () => state.map?.invalidateSize());
  void refresh();
  void loadModelMetrics();
  void loadRealDataStatus();
  // Số giờ liên tục tăng theo thời gian: cập nhật thẻ mỗi 5 phút.
  setInterval(() => { if (!document.hidden) void loadRealDataStatus(); }, 300000);
  connectAlertStream();
  window.addEventListener("beforeunload", () => { state.alertSource?.close(); });
  setInterval(() => { if (!document.hidden && !$("device-dialog")?.open) void refresh(); }, 15000);
  // Hộp chẩn đoán đang mở: cập nhật "x giây trước" liên tục giữa các lần đồng bộ.
  setInterval(() => {
    if (!adminView || document.hidden || !$("device-detail-dialog")?.open || !state.detailDeviceId) return;
    const device = state.devices.find((entry) => entry.device_id === state.detailDeviceId);
    if (device) renderDeviceDetailDialog(device);
  }, 5000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !$("device-dialog")?.open) void refresh(); });
})();
