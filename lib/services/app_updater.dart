import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;

import 'api_service.dart';
import 'server_routes.dart';
import 'app_updater_stub.dart'
    if (dart.library.io) 'app_updater_io.dart'
    as downloader;

class InstalledAppVersion {
  const InstalledAppVersion({required this.version, required this.build});
  final String version;
  final int build;

  String get label => 'v$version ($build)';
}

class AppReleaseInfo {
  const AppReleaseInfo({
    required this.version,
    required this.build,
    required this.filename,
    required this.sizeBytes,
    required this.sha256,
    required this.changelog,
    required this.mandatory,
    required this.downloadPath,
    this.releasedAt = '',
  });

  final String version;
  final int build;
  final String filename;
  final int sizeBytes;
  final String sha256;
  final String changelog;
  final bool mandatory;
  final String downloadPath;
  final String releasedAt;

  String get sizeLabel {
    if (sizeBytes <= 0) return '';
    final mb = sizeBytes / (1024 * 1024);
    return '${mb.toStringAsFixed(1)} MB';
  }

  static AppReleaseInfo? tryParse(Map<String, dynamic> data) {
    if (data['available'] != true) return null;
    final version = '${data['version'] ?? ''}'.trim();
    final build = (data['build'] as num?)?.toInt() ?? 0;
    if (version.isEmpty || build < 1) return null;
    return AppReleaseInfo(
      version: version,
      build: build,
      filename: '${data['filename'] ?? 'HeatWatch-v$version.apk'}',
      sizeBytes: (data['size_bytes'] as num?)?.toInt() ?? 0,
      sha256: '${data['sha256'] ?? ''}'.trim(),
      changelog: '${data['changelog'] ?? ''}'.trim(),
      mandatory: data['mandatory'] == true,
      downloadPath: '${data['download_url'] ?? '/api/app/download'}',
      releasedAt: '${data['released_at'] ?? ''}',
    );
  }
}

class InstallResult {
  const InstallResult({required this.status, this.message = ''});
  final String
  status; // 'launched' | 'permission_needed' | 'checksum_mismatch' | 'error'
  final String message;

  bool get launched => status == 'launched';
  bool get needsPermission => status == 'permission_needed';
}

/// Kiểm tra, tải xuống và kích hoạt cài đặt đè bản cập nhật OTA từ máy chủ HeatWatch.
class AppUpdater {
  static const _channel = MethodChannel('heatwatch/system');

  static bool get supported =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  /// So sánh phiên bản trên máy chủ với bản đang cài trên máy.
  static bool isNewer(AppReleaseInfo remote, InstalledAppVersion local) {
    if (remote.build != local.build) return remote.build > local.build;
    final rParts = remote.version
        .split('.')
        .map((e) => int.tryParse(e) ?? 0)
        .toList();
    final lParts = local.version
        .split('.')
        .map((e) => int.tryParse(e) ?? 0)
        .toList();
    final len = rParts.length > lParts.length ? rParts.length : lParts.length;
    for (var i = 0; i < len; i++) {
      final rv = i < rParts.length ? rParts[i] : 0;
      final lv = i < lParts.length ? lParts[i] : 0;
      if (rv != lv) return rv > lv;
    }
    return false;
  }

  /// Đọc `version.json` mà Flutter đặt cạnh bản web khi build.
  static Future<InstalledAppVersion?> webVersion({
    http.Client? client,
    Uri? base,
  }) async {
    final httpClient = client ?? http.Client();
    try {
      final resp = await httpClient
          .get((base ?? Uri.base).resolve('version.json'))
          .timeout(const Duration(seconds: 6));
      if (resp.statusCode != 200) return null;
      final data = jsonDecode(resp.body);
      if (data is! Map) return null;
      final build = int.tryParse('${data['build_number']}');
      final version = data['version'];
      if (build == null || version is! String) return null;
      return InstalledAppVersion(version: version, build: build);
    } catch (_) {
      return null;
    } finally {
      if (client == null) httpClient.close();
    }
  }

  /// Lấy phiên bản đang cài (Android) hoặc đang chạy (web).
  static Future<InstalledAppVersion> currentVersion() async {
    if (kIsWeb) {
      final web = await webVersion();
      if (web != null) return web;
    }
    if (!supported) {
      return const InstalledAppVersion(version: '1.0.0', build: 1);
    }
    try {
      final raw = await _channel.invokeMapMethod<String, dynamic>(
        'getAppVersion',
      );
      if (raw != null) {
        return InstalledAppVersion(
          version: '${raw['version'] ?? '1.0.0'}',
          build: (raw['build'] as num?)?.toInt() ?? 1,
        );
      }
    } catch (_) {}
    return const InstalledAppVersion(version: '1.0.0', build: 1);
  }

  /// Hỏi `GET /api/app/version` và trả về [AppReleaseInfo] nếu có bản mới hơn; ngược lại null.
  static Future<({InstalledAppVersion current, AppReleaseInfo? update})> check(
    ApiService api, {
    http.Client? client,
  }) async {
    final local = await currentVersion();
    final httpClient = client ?? RouteClient();
    try {
      final uri = Uri.parse('${api.baseUrl}/api/app/version');
      final resp = await httpClient
          .get(uri, headers: const {'ngrok-skip-browser-warning': 'true'})
          // Đủ để thử cả hai đường vào máy chủ.
          .timeout(const Duration(seconds: 11));
      if (resp.statusCode != 200) return (current: local, update: null);
      final data = jsonDecode(resp.body);
      if (data is! Map<String, dynamic>) return (current: local, update: null);
      final remote = AppReleaseInfo.tryParse(data);
      if (remote == null || !isNewer(remote, local)) {
        return (current: local, update: null);
      }
      return (current: local, update: remote);
    } catch (_) {
      return (current: local, update: null);
    } finally {
      if (client == null) httpClient.close();
    }
  }

  /// Tải APK từ máy chủ về thư mục cache/updates của app.
  static Future<String> download(
    ApiService api,
    AppReleaseInfo release, {
    required void Function(int received, int total) onProgress,
    bool fresh = false,
    http.Client? client,
  }) {
    final path = release.downloadPath.startsWith('http')
        ? release.downloadPath
        : '${api.baseUrl}${release.downloadPath.startsWith('/') ? '' : '/'}${release.downloadPath}';
    return downloader.downloadApkToCache(
      path,
      release.filename,
      onProgress: onProgress,
      // Đã tải đủ từ lần trước thì dùng lại, trừ khi tệp đó cài không được.
      reuseSize: fresh ? 0 : release.sizeBytes,
      client: client,
    );
  }

  /// Kiểm tra SHA-256 và mở trình cài đặt đè APK của Android.
  static Future<InstallResult> installApk(String path, String sha256) async {
    if (!supported) {
      return const InstallResult(
        status: 'error',
        message: 'Chỉ hỗ trợ cài đặt trực tiếp trên Android.',
      );
    }
    try {
      final res = await _channel.invokeMapMethod<String, dynamic>(
        'installApk',
        {'path': path, 'sha256': sha256},
      );
      return InstallResult(
        status: '${res?['status'] ?? 'error'}',
        message: '${res?['message'] ?? ''}',
      );
    } on PlatformException catch (e) {
      return InstallResult(status: 'error', message: e.message ?? '$e');
    } on MissingPluginException {
      return const InstallResult(
        status: 'error',
        message: 'Thiết bị chưa hỗ trợ cài đặt trực tiếp.',
      );
    }
  }
}
