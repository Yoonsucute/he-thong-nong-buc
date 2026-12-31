"use strict";

window.HeatWatchWeather = (() => {
  const $ = (id) => document.getElementById(id);
  const city = { latitude: 10.78, longitude: 106.70, label: "TP. Hồ Chí Minh" };
  const RECENT_KEY = "heatwatch_web_recent_places_v1";
  const symbols = {
    clear: "☀️", night: "🌙", "partly-cloudy": "🌤️", "partly-cloudy-night": "☁️",
    cloudy: "☁️", fog: "🌫️", rain: "🌧️", storm: "⛈️", snow: "❄️", unknown: "—",
  };
  let station = city, currentDevice = null, user = null, searchedPlace = null;
  let activeKey, lastAttempt = 0, pending, success, lastData = null;
  let lastClockHourKey = "";

  const pad2 = (n) => String(n).padStart(2, "0");
  const timeLabel = (value) => value?.slice(11, 16) || "—";
  const fullTimeLabel = (value) => {
    if (typeof value !== "string" || value.length < 16) return timeLabel(value);
    return `${value.slice(11, 16)} · ${value.slice(8, 10)}/${value.slice(5, 7)}/${value.slice(0, 4)}`;
  };
  const hourKeyFromIso = (value) => (typeof value === "string" && value.length >= 13 ? value.slice(0, 13) : "");
  const hourKeyFromDate = (d) =>
    `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}`;
  const dateLabelFromIso = (value) =>
    typeof value === "string" && value.length >= 10 ? `${value.slice(8, 10)}/${value.slice(5, 7)}` : "";

  function computeForecastSlots(now = new Date()) {
    const base = new Date(now.getTime());
    base.setMinutes(0, 0, 0);
    const todayKey = `${base.getFullYear()}-${pad2(base.getMonth() + 1)}-${pad2(base.getDate())}`;
    const slots = [];
    for (let offset = 1; offset <= 5; offset++) {
      const target = new Date(base.getTime() + offset * 3600000);
      const dayKey = `${target.getFullYear()}-${pad2(target.getMonth() + 1)}-${pad2(target.getDate())}`;
      slots.push({
        offset,
        stepLabel: `+${offset}h`,
        date: target,
        hourKey: hourKeyFromDate(target),
        timeText: `${pad2(target.getHours())}:00`,
        dateText: `${pad2(target.getDate())}/${pad2(target.getMonth() + 1)}`,
        crossesMidnight: dayKey !== todayKey,
      });
    }
    return slots;
  }

  // Thang NOAA do máy chủ gửi (window.HEATWATCH_SCALE từ backend/heat_levels.py).
  function heatWarning(hi) {
    const n = numeric(hi);
    const levels = (window.HEATWATCH_SCALE || {}).levels || [];
    if (n === null || !levels.length) return { level: "normal", cls: "normal", label: "Chưa rõ" };
    let band = levels[0];
    for (const item of levels) if (item.from !== null && n >= item.from) band = item;
    const css = { safe: "normal", caution: "caution", extreme_caution: "caution", danger: "danger", extreme_danger: "danger" };
    const level = css[band.code] || "normal";
    return { level, cls: `${level} lvl-${band.code}`, label: band.label };
  }

  function renderForecastDetail(item) {
    const detailEl = $("weather-hour-detail");
    if (!detailEl) return;
    if (!item) {
      detailEl.hidden = true;
      detailEl.replaceChildren();
      return;
    }
    const warn = heatWarning(item.heatIndex);
    const datePart = item.dateText ? ` · ${item.dateText}` : "";
    const head = document.createElement("div");
    head.className = "forecast-detail-head";

    const title = document.createElement("span");
    title.className = "forecast-detail-time";
    title.dataset.timestamp = item.timestamp || "";
    title.textContent = `Dự báo lúc ${item.timeText}${datePart} (${item.stepLabel})`;

    const badge = document.createElement("span");
    badge.className = `forecast-detail-badge ${warn.cls}`;
    badge.textContent = warn.label;
    head.append(title, badge);

    const grid = document.createElement("div");
    grid.className = "forecast-detail-grid";
    grid.style.gridTemplateColumns = "1fr";

    // Mô hình LSTM chỉ dự báo Chỉ số nóng bức (Heat Index).
    const cell = document.createElement("div");
    cell.className = "forecast-detail-metric";
    const lbl = document.createElement("span");
    lbl.textContent = "Chỉ số nóng bức (LSTM)";
    const val = document.createElement("strong");
    val.className = warn.level;
    val.textContent = measure(item.heatIndex, " °C");
    cell.append(lbl, val);
    grid.appendChild(cell);

    detailEl.replaceChildren(head, grid);
    detailEl.dataset.selectedStep = item.stepLabel;
    detailEl.dataset.timestamp = item.timestamp || "";
    detailEl.hidden = false;
  }
  const decimal = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
  const numeric = (value) => {
    const n = typeof value === "number" ? value : Number(value);
    return value !== null && value !== undefined && value !== "" && Number.isFinite(n) ? n : null;
  };
  const measure = (value, unit) => {
    const n = numeric(value);
    return n !== null ? decimal.format(n) + unit : "—";
  };

  function shortLabel(label) {
    const parts = String(label || "").split(",").map((s) => s.trim()).filter(Boolean);
    return parts.length <= 2 ? (label || "") : `${parts[0]}, ${parts[1]}`;
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const toRad = (deg) => (deg * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
    return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function calculateHeatIndex(tempC, hum) {
    const t = numeric(tempC), r = numeric(hum);
    if (t === null || r === null) return t;
    const tF = t * 1.8 + 32;
    let hiF = 0.5 * (tF + 61.0 + (tF - 68.0) * 1.2 + r * 0.094);
    if (hiF >= 80) {
      hiF = -42.379 + 2.04901523 * tF + 10.14333127 * r
        - 0.22475541 * tF * r - 0.00683783 * tF * tF - 0.05481717 * r * r
        + 0.00122874 * tF * tF * r + 0.00085282 * tF * r * r - 0.00000199 * tF * tF * r * r;
    }
    return Math.round(((hiF - 32) / 1.8) * 10) / 10;
  }

  function activePoint() {
    return searchedPlace || user || station;
  }

  function hasNearbyStation(point) {
    if (!currentDevice?.latest) return false;
    if (!searchedPlace && !user) return true;
    const sLat = numeric(station?.latitude);
    const sLon = numeric(station?.longitude);
    if (sLat === null || sLon === null) return false;
    return haversineKm(point.latitude, point.longitude, sLat, sLon) <= 3.0;
  }

  function render(data) {
    lastData = data;
    const point = activePoint();
    const current = data?.current || null;
    const espReading = hasNearbyStation(point) ? currentDevice?.latest || null : null;
    const labelEl = $("weather-now-label");

    if (espReading) {
      const isOffline = !currentDevice?.is_online;
      const isSimulated = Boolean(currentDevice?.is_virtual);
      if (labelEl) {
        labelEl.textContent = isOffline
          ? "SỐ ĐO CŨ"
          : (isSimulated ? "TRẠM MÔ PHỎNG" : "HIỆN TẠI");
      }
      $("weather-temperature").textContent = measure(espReading.temperature, " °C");
      $("weather-humidity").textContent = measure(espReading.humidity, "%");
      $("weather-icon").textContent = espReading.rain_detected ? "🌧️" : "🌡️";
      if (isOffline) {
        $("weather-description").textContent = isSimulated
          ? "Trạm mô phỏng (mất tín hiệu) · số liệu giả lập, không phải cảm biến thật"
          : "Trạm mất tín hiệu · số đo gần nhất đã lưu";
      } else if (isSimulated) {
        $("weather-description").textContent = espReading.rain_detected
          ? "Có mưa · Trạm mô phỏng (số liệu giả lập, không phải cảm biến thật)"
          : "Trạm mô phỏng · số liệu giả lập, không phải cảm biến thật";
      } else {
        $("weather-description").textContent = espReading.rain_detected ? "Trạm ghi nhận có mưa" : "Đo trực tiếp từ cảm biến SHT31";
      }
      $("weather-rain-label").textContent = "Cảm biến mưa";
      $("weather-rain").textContent = espReading.rain_detected === true ? "Có mưa" : espReading.rain_detected === false ? "Không mưa" : "—";
      $("weather-time").textContent = isOffline
        ? `Số đo gần nhất lúc ${fullTimeLabel(espReading.created_at)} (trạm mất tín hiệu)`
        : `Cập nhật lúc ${timeLabel(espReading.created_at)}`;
      $("weather-current").hidden = false;
      $("weather-status").hidden = true;
      return;
    }

    if (!current) return;
    if (labelEl) labelEl.textContent = searchedPlace ? "ĐỊA CHỈ TÌM KIẾM" : (user ? "VỊ TRÍ CỦA BẠN" : "HIỆN TẠI");
    $("weather-temperature").textContent = measure(current.temperature, " °C");
    $("weather-icon").textContent = symbols[current.icon] || symbols.unknown;
    $("weather-description").textContent = current.description;
    $("weather-humidity").textContent = measure(current.humidity, "%");
    // Cảm biến mưa của trạm chỉ báo có hay không có mưa tại trạm.
    $("weather-rain-label").textContent = "Mưa tại trạm";
    $("weather-rain").textContent = current.rain_detected === true ? "Có mưa" : current.rain_detected === false ? "Không mưa" : "—";
    $("weather-time").textContent = "Cập nhật lúc " + timeLabel(current.time);
    $("weather-current").hidden = false;
    $("weather-status").hidden = true;
    const currentHi = calculateHeatIndex(current.temperature, current.humidity);
    if (currentHi !== null) {
      window.HeatWatchSetThermalPoint?.(point.latitude, point.longitude, currentHi, shortLabel(point.label));
    }
  }

  async function load(force = false) {
    const point = activePoint();
    const key = point.latitude.toFixed(2) + "," + point.longitude.toFixed(2);
    $("weather-location").textContent = shortLabel(point.label);
    if (hasNearbyStation(point)) {
      render(lastData);
    }
    const same = activeKey === key;
    if (same && (pending || (!force && Date.now() - lastAttempt < (success ? 600000 : 60000)))) return;
    const hadData = (same && !$("weather-current").hidden) || hasNearbyStation(point);
    pending?.abort();
    const controller = new AbortController();
    pending = controller;
    activeKey = key;
    lastAttempt = Date.now();
    $("weather-current").hidden = !hadData;
    $("weather-status").hidden = hadData;
    $("weather-status").textContent = "Đang tải thời tiết · " + shortLabel(point.label);
    $("weather-retry").hidden = true;
    const timeout = setTimeout(() => controller.abort(), 14000);
    let failureMessage = "Chưa tải được thông tin thời tiết.";
    try {
      const response = await fetch("/api/weather?" + new URLSearchParams({ point: key }), { signal: controller.signal });
      const data = await response.json().catch(() => null);
      if (pending !== controller) return;
      if (!response.ok || !data?.current) {
        if (typeof data?.error === "string" && data.error) failureMessage = data.error;
        throw new Error();
      }
      render(data);
      success = true;
    } catch {
      if (pending !== controller) return;
      success = false;
      $("weather-status").hidden = false;
      $("weather-status").textContent = failureMessage + (hadData ? " Đang hiển thị số đo gần nhất." : "");
      $("weather-retry").hidden = false;
    } finally {
      clearTimeout(timeout);
      if (pending === controller) pending = null;
    }
  }

  // Vị trí gần nhất (localStorage)
  function getRecentPlaces() {
    try {
      const parsed = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]");
      return Array.isArray(parsed) ? parsed.slice(0, 5) : [];
    } catch {
      return [];
    }
  }

  function saveRecentPlaces(list) {
    try {
      localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, 5)));
    } catch {
      // ignore storage errors
    }
  }

  function renderRecentPlaces() {
    const wrap = $("weather-recent-wrap");
    const listEl = $("weather-recent-list");
    if (!wrap || !listEl) return;
    const items = getRecentPlaces();
    listEl.replaceChildren();
    if (!items.length) {
      wrap.hidden = true;
      return;
    }
    wrap.hidden = false;
    items.forEach((place) => {
      const chip = document.createElement("span");
      chip.className = "weather-recent-chip" + (searchedPlace?.label === place.label ? " active" : "");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "weather-recent-pick";
      btn.textContent = "📍 " + shortLabel(place.label);
      btn.addEventListener("click", () => selectSearchedPlace(place));

      const del = document.createElement("button");
      del.type = "button";
      del.className = "weather-recent-del";
      del.setAttribute("aria-label", "Xóa vị trí gần nhất");
      del.textContent = "×";
      del.addEventListener("click", () => {
        const next = getRecentPlaces().filter((p) => p.label !== place.label);
        saveRecentPlaces(next);
        renderRecentPlaces();
      });
      chip.append(btn, del);
      listEl.appendChild(chip);
    });
  }

  function selectSearchedPlace(place) {
    searchedPlace = place;
    user = null;
    const next = [place, ...getRecentPlaces().filter((p) => p.label !== place.label)].slice(0, 5);
    saveRecentPlaces(next);
    renderRecentPlaces();
    if ($("weather-search-results")) $("weather-search-results").hidden = true;
    if ($("weather-search-error")) $("weather-search-error").hidden = true;
    if ($("weather-use-station")) $("weather-use-station").hidden = false;
    if ($("weather-use-location")) $("weather-use-location").hidden = false;
    window.HeatWatchMapFocus?.(place.latitude, place.longitude, shortLabel(place.label));
    void load(true);
  }

  const searchForm = $("weather-search-form");
  if (searchForm) {
    searchForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const input = $("weather-search-input");
      const btn = $("weather-search-btn");
      const errEl = $("weather-search-error");
      const resEl = $("weather-search-results");
      const query = (input?.value || "").trim();
      if (query.length < 3) {
        if (errEl) {
          errEl.textContent = "Nhập địa chỉ ít nhất 3 ký tự rồi bấm Tìm.";
          errEl.hidden = false;
        }
        if (resEl) resEl.hidden = true;
        return;
      }
      if (btn) btn.disabled = true;
      if (errEl) errEl.hidden = true;
      if (resEl) {
        resEl.replaceChildren();
        resEl.hidden = true;
      }
      try {
        const response = await fetch("/api/rain-route/geocode?" + new URLSearchParams({ q: query }));
        const data = await response.json().catch(() => null);
        if (!response.ok || !Array.isArray(data?.results)) {
          throw new Error(data?.error || "Không tìm được địa chỉ.");
        }
        const results = data.results
          .filter((r) => r?.label && Array.isArray(r?.point) && r.point.length >= 2)
          .map((r) => ({ label: r.label, latitude: Number(r.point[0]), longitude: Number(r.point[1]) }));
        if (!results.length) {
          if (errEl) {
            errEl.textContent = "Không tìm thấy địa chỉ phù hợp.";
            errEl.hidden = false;
          }
          return;
        }
        if (results.length === 1) {
          selectSearchedPlace(results[0]);
          return;
        }
        if (resEl) {
          results.forEach((choice) => {
            const item = document.createElement("button");
            item.type = "button";
            item.className = "weather-search-choice";
            item.textContent = choice.label;
            item.addEventListener("click", () => selectSearchedPlace(choice));
            resEl.appendChild(item);
          });
          resEl.hidden = false;
        }
      } catch (error) {
        if (errEl) {
          errEl.textContent = error.message || "Không tìm được địa chỉ.";
          errEl.hidden = false;
        }
      } finally {
        if (btn) btn.disabled = false;
      }
    });
  }

  $("weather-use-location").addEventListener("click", async () => {
    const service = window.HeatWatchLocation;
    const button = $("weather-use-location");
    const help = $("weather-location-help");
    button.disabled = true;
    try {
      const position = service?.getFreshPosition() || await service?.requestPosition({ focusMap: false }) || service?.getPosition();
      if (!position) {
        help.textContent = "Chưa lấy được vị trí của bạn. Hãy cho phép quyền vị trí rồi thử lại.";
        help.hidden = false;
        return;
      }
      searchedPlace = null;
      user = { ...position, label: "Khu vực của bạn" };
      help.hidden = true;
      button.hidden = true;
      $("weather-use-station").hidden = false;
      renderRecentPlaces();
      void load(true);
    } finally {
      button.disabled = false;
    }
  });
  $("weather-use-station").addEventListener("click", () => {
    user = null;
    searchedPlace = null;
    $("weather-use-station").hidden = true;
    $("weather-use-location").hidden = false;
    $("weather-location-help").hidden = true;
    renderRecentPlaces();
    void load(true);
  });
  $("weather-retry").addEventListener("click", () => void load(true));

  lastClockHourKey = hourKeyFromDate(new Date());
  setInterval(() => {
    const currentHourKey = hourKeyFromDate(new Date());
    if (currentHourKey !== lastClockHourKey) {
      lastClockHourKey = currentHourKey;
      void load(true);
      window.dispatchEvent(new CustomEvent("heatwatch:hour-changed", { detail: { hourKey: currentHourKey } }));
    }
  }, 20000);

  renderRecentPlaces();
  setTimeout(() => { if (!activeKey) void load(); }, 800);
  return {
    computeForecastSlots,
    renderForecastDetail,
    setStation(device, position) {
      currentDevice = device || null;
      station = position
        ? { ...position, label: device.name || device.device_id }
        : (device ? { ...city, label: device.name || device.device_id } : city);
      if (hasNearbyStation(activePoint())) {
        $("weather-location").textContent = shortLabel(station.label);
        render(lastData);
      }
      void load();
    },
    selectStation(device, position) {
      searchedPlace = null;
      user = null;
      if ($("weather-use-station")) $("weather-use-station").hidden = true;
      if ($("weather-use-location")) $("weather-use-location").hidden = false;
      if ($("weather-location-help")) $("weather-location-help").hidden = true;
      currentDevice = device || null;
      station = position
        ? { ...position, label: device.name || device.device_id }
        : (device ? { ...city, label: device.name || device.device_id } : city);
      $("weather-location").textContent = shortLabel(station.label);
      renderRecentPlaces();
      render(lastData);
      void load(true);
    },
    setUserPosition(position) {
      if (!position || searchedPlace) return;
      user = { ...position, label: "Khu vực của bạn" };
      if ($("weather-use-location")) $("weather-use-location").hidden = true;
      if ($("weather-use-station")) $("weather-use-station").hidden = false;
      void load(true);
    },
    refresh: () => void load(true),
  };
})();
