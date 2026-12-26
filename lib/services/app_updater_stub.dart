import 'package:http/http.dart' as http;

/// Stub trên Web: trình duyệt tự nạp bản web mới, không tải APK.
Future<String> downloadApkToCache(
  String url,
  String filename, {
  required void Function(int received, int total) onProgress,
  int reuseSize = 0,
  http.Client? client,
}) async {
  throw UnsupportedError('Cập nhật APK chỉ hỗ trợ trên Android.');
}
