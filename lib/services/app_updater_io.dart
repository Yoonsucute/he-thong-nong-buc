import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

import 'server_routes.dart';

/// Mạng đứng quá lâu thì bỏ kết nối đó, nối lại và tải tiếp phần còn thiếu.
const _stall = Duration(seconds: 15);

/// Số lần liên tiếp nối lại mà không tải thêm được gì thì mới báo lỗi.
const _maxIdleTries = 4;

/// [reuseSize] là cỡ tệp đúng của bản này (0: tải lại từ đầu, không tải tiếp).
///
/// Tải tệp APK bằng streaming về `<cacheDir>/updates/<filename>` (chỉ Android/IO).
Future<String> downloadApkToCache(
  String url,
  String filename, {
  required void Function(int received, int total) onProgress,
  int reuseSize = 0,
  http.Client? client,
  Duration retryDelay = const Duration(seconds: 2),
}) async {
  final cache = await getTemporaryDirectory();
  final dir = Directory('${cache.path}${Platform.pathSeparator}updates');
  if (!await dir.exists()) await dir.create(recursive: true);

  final safeName = filename.replaceAll(RegExp(r'[^0-9A-Za-z._-]'), '_');
  final target = File('${dir.path}${Platform.pathSeparator}$safeName');
  // Dọn các file APK cũ trong cache/updates để không chiếm bộ nhớ máy; tệp
  // đang tải dở của đúng bản này thì giữ lại để tải tiếp.
  await for (final entity in dir.list()) {
    if (entity is File &&
        entity.path.endsWith('.apk') &&
        (reuseSize <= 0 || !entity.path.endsWith(safeName))) {
      try {
        await entity.delete();
      } catch (_) {}
    }
  }

  final httpClient = client ?? RouteClient();
  try {
    var idleTries = 0;
    while (true) {
      var have = await target.exists() ? await target.length() : 0;
      if (reuseSize > 0 && have > reuseSize) {
        await target.delete();
        have = 0;
      }
      if (reuseSize > 0 && have == reuseSize) {
        onProgress(have, reuseSize);
        return target.path;
      }
      try {
        final done = await _downloadPart(
          httpClient,
          url,
          target,
          have,
          reuseSize,
          onProgress,
        );
        if (done) return target.path;
      } on _HttpStatusError {
        rethrow;
      } catch (_) {
        // Không biết trước cỡ tệp thì không thể biết còn thiếu bao nhiêu.
        if (reuseSize <= 0) rethrow;
      }
      final now = await target.exists() ? await target.length() : 0;
      idleTries = now > have ? 0 : idleTries + 1;
      if (idleTries >= _maxIdleTries) {
        throw const HttpException('Mạng ngắt khi đang tải bản cập nhật.');
      }
      if (idleTries > 0) await Future<void>.delayed(retryDelay * idleTries);
    }
  } finally {
    if (client == null) httpClient.close();
  }
}

class _HttpStatusError extends HttpException {
  const _HttpStatusError(super.message);
}

/// Tải từ byte thứ [have]; trả về true khi tệp đã đủ.
Future<bool> _downloadPart(
  http.Client client,
  String url,
  File target,
  int have,
  int size,
  void Function(int received, int total) onProgress,
) async {
  final req = http.Request('GET', Uri.parse(url))
    ..headers['ngrok-skip-browser-warning'] = 'true';
  if (have > 0) req.headers['Range'] = 'bytes=$have-';
  final resp = await client.send(req).timeout(_stall);
  if (resp.statusCode != 200 && resp.statusCode != 206) {
    throw _HttpStatusError('Máy chủ trả mã ${resp.statusCode} khi tải APK.');
  }
  // Máy chủ không hỗ trợ tải tiếp (trả 200): ghi lại từ đầu.
  final resumed = resp.statusCode == 206 && have > 0;
  var received = resumed ? have : 0;
  final total = size > 0 ? size : (resp.contentLength ?? 0);
  final sink = target.openWrite(
    mode: resumed ? FileMode.append : FileMode.write,
  );
  try {
    await for (final chunk in resp.stream.timeout(_stall)) {
      sink.add(chunk);
      received += chunk.length;
      onProgress(received, total);
    }
  } finally {
    // Giữ phần đã nhận kể cả khi mạng ngắt giữa chừng.
    await sink.close();
  }
  return total <= 0 || received >= total;
}
