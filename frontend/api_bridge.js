// Cầu nối API cho bản Frontend tách riêng:
// Tự động ghép window.HEATWATCH_API_BASE vào mọi yêu cầu /api/* (fetch và EventSource),
// gửi kèm cookie phiên (credentials: "include") và CSRF token khi ở trang Admin.
(function () {
  var base = (window.HEATWATCH_API_BASE || "").replace(/\/+$/, "");
  var rawFetch = window.fetch.bind(window);
  var rawEventSource = window.EventSource;

  function resolveUrl(url) {
    if (typeof url === "string" && url.startsWith("/")) {
      return base ? base + url : url;
    }
    return url;
  }

  window.heatwatchApiUrl = resolveUrl;

  window.fetch = function (input, init) {
    var nextInit = init ? Object.assign({}, init) : {};
    var isRelativeApi = false;
    var nextInput = input;

    if (typeof input === "string" && input.startsWith("/")) {
      isRelativeApi = true;
      nextInput = resolveUrl(input);
    } else if (input instanceof Request && base) {
      try {
        var parsed = new URL(input.url);
        if (parsed.origin === window.location.origin && parsed.pathname.startsWith("/api/")) {
          isRelativeApi = true;
          nextInput = new Request(base + parsed.pathname + parsed.search, input);
        }
      } catch (_) {}
    }

    if (isRelativeApi && base) {
      if (!nextInit.credentials) {
        nextInit.credentials = "include";
      }
      var headers = new Headers(nextInit.headers || {});
      if (!headers.has("ngrok-skip-browser-warning")) {
        headers.set("ngrok-skip-browser-warning", "true");
      }
      nextInit.headers = headers;
    }
    return rawFetch(nextInput, nextInit);
  };

  if (rawEventSource) {
    window.EventSource = function (url, config) {
      var target = resolveUrl(url);
      var opts = config ? Object.assign({}, config) : {};
      if (base && typeof url === "string" && url.startsWith("/")) {
        opts.withCredentials = true;
      }
      return new rawEventSource(target, opts);
    };
    window.EventSource.prototype = rawEventSource.prototype;
  }

  // Nếu là trang Admin độc lập: kiểm tra phiên qua /api/admin/session và gắn CSRF token.
  document.addEventListener("DOMContentLoaded", function () {
    if (document.body && document.body.dataset.adminView === "1") {
      window
        .fetch("/api/admin/session")
        .then(function (r) {
          return r.json();
        })
        .then(function (data) {
          if (!data || !data.authenticated) {
            window.location.replace("admin_login.html");
            return;
          }
          var meta = document.querySelector('meta[name="csrf-token"]');
          if (meta && data.csrf_token) {
            meta.setAttribute("content", data.csrf_token);
          }
          // Chuyển form đăng xuất sang gọi POST /api/admin/logout
          var logoutForms = document.querySelectorAll('form[action*="/admin/logout"]');
          logoutForms.forEach(function (form) {
            form.addEventListener("submit", function (ev) {
              ev.preventDefault();
              window
                .fetch("/api/admin/logout", {
                  method: "POST",
                  headers: { "X-CSRF-Token": data.csrf_token || "" },
                })
                .finally(function () {
                  window.location.replace("admin_login.html");
                });
            });
          });
        })
        .catch(function () {
          // Không kết nối được backend: giữ nguyên trang để người dùng thấy thông báo lỗi mạng.
        });
    }
  });
})();
