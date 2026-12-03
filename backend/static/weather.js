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

  const timeLabel = (value) => value?.slice(11, 16) || "—";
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

  function renderOpenMeteoFallbackForecast(data, point) {
    const hoursEl = $("weather-hours");
    const msgEl = $("weather-forecast-message");
    const pillEl = $("weather-hours-pill");
    const subEl = $("weather-hours-subtitle");
    const stEl = $("weather-forecast-station");
    if (!hoursEl || !msgEl) return;

    // Nếu khu vực có trạm ESP32 gần đó và dashboard đã render dự báo LSTM thì giữ nguyên LSTM.
    if (hasNearbyStation(point) && !hoursEl.hidden && hoursEl.dataset.source === "lstm") {
      return;
    }
    // Nếu không có trạm ở khu vực đang xem (hoặc chưa có LSTM), dùng 5 giờ từ Open-Meteo.
    const hourly = Array.isArray(data?.hourly) ? data.hourly : [];
    const items = [];
    for (const row of hourly) {
      const hi = calculateHeatIndex(row.temperature, row.humidity);
      if (hi === null) continue;
      items.push({ time: timeLabel(row.time), value: hi });
      if (items.length === 5) break;
    }
    if (!items.length) return;

    if (!hasNearbyStation(point) || hoursEl.hidden || hoursEl.dataset.source !== "lstm") {
      hoursEl.dataset.source = "open-meteo";
      hoursEl.replaceChildren();
      items.forEach((item, idx) => {
        const lvl = item.value >= 38 ? "danger" : item.value >= 32 ? "caution" : "normal";
        const card = document.createElement("div");
        card.className = `forecast-hour ${lvl}`;
        const t = document.createElement("span");
        t.textContent = item.time;
        const v = document.createElement("strong");
        v.textContent = `${decimal.format(item.value)} °C`;
        const step = document.createElement("small");
        step.textContent = `+${idx + 1}h`;
        card.append(t, v, step);
        hoursEl.appendChild(card);
      });
      hoursEl.hidden = false;
      msgEl.textContent = "Nguồn: Open-Meteo.";
      msgEl.classList.remove("error");
      msgEl.hidden = false;
      if (pillEl) pillEl.textContent = "5 giờ tới";
      if (subEl) subEl.hidden = true;
      if (stEl) {
        stEl.textContent = shortLabel(point.label);
        stEl.hidden = false;
      }
    }
  }

  function render(data) {
    lastData = data;
    const point = activePoint();
    const current = data?.current || null;
    const espReading = hasNearbyStation(point) ? currentDevice?.latest || null : null;
    const labelEl = $("weather-now-label");

    if (espReading) {
      if (labelEl) labelEl.textContent = "HIỆN TẠI";
      $("weather-temperature").textContent = measure(espReading.temperature, " °C");
      $("weather-humidity").textContent = measure(espReading.humidity, "%");
      $("weather-icon").textContent = current ? (symbols[current.icon] || symbols.unknown) : "🌡️";
      $("weather-description").textContent = current?.description || "";
      $("weather-rain-label").textContent = current?.rain_until
        ? `Khả năng mưa đến ${timeLabel(current.rain_until)}`
        : "Khả năng mưa";
      $("weather-rain").textContent = current ? measure(current.rain_probability, "%") : "—";
      $("weather-time").textContent = `Cập nhật lúc ${timeLabel(espReading.created_at)}`;
      $("weather-current").hidden = false;
      $("weather-status").hidden = true;
      renderOpenMeteoFallbackForecast(data, point);
      return;
    }

    if (!current) return;
    if (labelEl) labelEl.textContent = searchedPlace ? "ĐỊA CHỈ TÌM KIẾM · OPEN-METEO" : (user ? "VỊ TRÍ CỦA BẠN · OPEN-METEO" : "HIỆN TẠI · OPEN-METEO");
    $("weather-temperature").textContent = measure(current.temperature, " °C");
    $("weather-icon").textContent = symbols[current.icon] || symbols.unknown;
    $("weather-description").textContent = current.description;
    $("weather-humidity").textContent = measure(current.humidity, "%");
    $("weather-rain-label").textContent = current.rain_until ? "Khả năng mưa đến " + timeLabel(current.rain_until) : "Khả năng mưa";
    $("weather-rain").textContent = measure(current.rain_probability, "%");
    $("weather-time").textContent = "Cập nhật lúc " + timeLabel(current.time);
    $("weather-current").hidden = false;
    $("weather-status").hidden = true;
    const currentHi = calculateHeatIndex(current.temperature, current.humidity);
    if (currentHi !== null) {
      window.HeatWatchSetThermalPoint?.(point.latitude, point.longitude, currentHi, shortLabel(point.label));
    }
    renderOpenMeteoFallbackForecast(data, point);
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
      const position = service?.getPosition() || await service?.requestPosition({ focusMap: false });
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

  renderRecentPlaces();
  setTimeout(() => { if (!activeKey) void load(); }, 800);
  return {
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
