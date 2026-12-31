import 'package:flutter/services.dart';

const _channel = MethodChannel('heatwatch/location');
const _system = MethodChannel('heatwatch/system');
const _fixes = EventChannel('heatwatch/navigation_fixes');

Future<Map<String, dynamic>?> locate({
  required bool automatic,
  bool quick = false,
}) => _channel.invokeMapMethod<String, dynamic>('locate', {
  'automatic': automatic,
  if (quick) 'quick': true,
});

Future<void> openSettings() => _channel.invokeMethod<void>('openAppSettings');

/// Bật dẫn đường nền (Android: dịch vụ chạy trước; iOS: cập nhật vị trí nền).
/// false: máy không hỗ trợ hoặc chưa có quyền, app tự hỏi vị trí 3 giây/lần.
Future<bool> startTracking(
  String title,
  String text, {
  int progress = 0,
  String stopLabel = 'THOÁT DẪN ĐƯỜNG',
}) async {
  try {
    return await _system.invokeMethod<bool>('startNavigation', {
          'title': title,
          'text': text,
          'progress': progress,
          'stopLabel': stopLabel,
        }) ??
        false;
  } on MissingPluginException {
    return false;
  } on PlatformException {
    return false;
  }
}

Stream<Map<String, dynamic>> trackedFixes() => _fixes
    .receiveBroadcastStream()
    .map((event) => Map<String, dynamic>.from(event as Map));

Future<void> updateTracking(
  String title,
  String text, {
  int progress = 0,
  String stopLabel = 'THOÁT DẪN ĐƯỜNG',
}) async {
  try {
    await _system.invokeMethod<void>('updateNavigation', {
      'title': title,
      'text': text,
      'progress': progress,
      'stopLabel': stopLabel,
    });
  } on MissingPluginException {
    // Máy không có dẫn đường nền.
  } on PlatformException {
    // Bỏ qua: chỉ là dòng chữ trên thông báo.
  }
}

Future<void> stopTracking() async {
  try {
    await _system.invokeMethod<void>('stopNavigation');
  } on MissingPluginException {
    // Không có gì để dừng.
  } on PlatformException {
    // Không có gì để dừng.
  }
}
