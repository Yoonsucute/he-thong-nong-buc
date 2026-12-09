import 'package:web/web.dart' as web;

/// Mở đường dẫn trong thẻ mới (t.me / zalo.me tự chuyển sang ứng dụng nếu có).
Future<bool> openExternalUrl(String url) async {
  try {
    return web.window.open(url, '_blank') != null;
  } catch (_) {
    return false;
  }
}
