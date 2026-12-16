// Cấu hình địa chỉ Backend 24/24 cho HeatWatch Frontend (tĩnh).
// Khi deploy backend lên VPS / Railway / Render, đổi giá trị bên dưới thành domain HTTPS của backend,
// ví dụ: "https://api.heatwatch.vn" (không có dấu / ở cuối).
//
// Bạn cũng có thể thử nhanh bằng query string: ?api=https://api.heatwatch.vn
(function () {
  var DEFAULT_API_BASE = "https://epiphloedal-lovably-charise.ngrok-free.dev";
  var params = new URLSearchParams(window.location.search);
  var fromQuery = (params.get("api") || "").trim().replace(/\/+$/, "");
  if (fromQuery) {
    try {
      localStorage.setItem("heatwatch_api_base", fromQuery);
    } catch (_) {}
    window.HEATWATCH_API_BASE = fromQuery;
    return;
  }
  var fromStorage = "";
  try {
    fromStorage = (localStorage.getItem("heatwatch_api_base") || "").trim().replace(/\/+$/, "");
  } catch (_) {}
  window.HEATWATCH_API_BASE = fromStorage || DEFAULT_API_BASE;
})();
