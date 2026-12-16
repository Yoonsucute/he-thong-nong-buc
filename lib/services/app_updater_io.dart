import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

/// Tải tệp APK bằng streaming về `<cacheDir>/updates/<filename>` (chỉ Android/IO).
Future<String> downloadApkToCache(
  String url,
  String filename, {
  required void Function(int received, int total) onProgress,
  http.Client? client,
}) async {
  final cache = await getTemporaryDirectory();
  final dir = Directory('${cache.path}${Platform.pathSeparator}updates');
  if (!await dir.exists()) await dir.create(recursive: true);

  // Dọn các file APK cũ trong cache/updates để không chiếm bộ nhớ máy.
  await for (final entity in dir.list()) {
    if (entity is File && entity.path.endsWith('.apk')) {
      try {
        await entity.delete();
      } catch (_) {}
    }
  }

  final safeName = filename.replaceAll(RegExp(r'[^0-9A-Za-z._-]'), '_');
  final target = File('${dir.path}${Platform.pathSeparator}$safeName');
  final httpClient = client ?? http.Client();
  try {
    final req = http.Request('GET', Uri.parse(url))
      ..headers['ngrok-skip-browser-warning'] = 'true';
    final resp = await httpClient.send(req);
    if (resp.statusCode != 200) {
      throw HttpException('Máy chủ trả mã ${resp.statusCode} khi tải APK.');
    }
    final total = resp.contentLength ?? 0;
    var received = 0;
    final sink = target.openWrite();
    try {
      await for (final chunk in resp.stream) {
        sink.add(chunk);
        received += chunk.length;
        onProgress(received, total);
      }
      await sink.flush();
    } finally {
      await sink.close();
    }
    return target.path;
  } finally {
    if (client == null) httpClient.close();
  }
}
