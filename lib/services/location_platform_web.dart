import 'dart:async';
import 'dart:js_interop';

import 'package:web/web.dart' as web;

const _goodAccuracy = 15.0;
const _refineTime = Duration(seconds: 12);

// Tọa độ đầu tiên của trình duyệt thường tính từ Wi-Fi/trạm sóng: nghe thêm vài
// giây, trả tọa độ có sai số nhỏ nhất. Chỉ giữ trong bộ nhớ, xong là dừng nghe.
Future<Map<String, dynamic>?> locate({
  required bool automatic,
  bool quick = false,
}) async {
  if (!web.window.isSecureContext) return {'status': 'insecure_context'};
  final geolocation = web.window.navigator.geolocation;
  final result = Completer<Map<String, dynamic>>();
  Map<String, dynamic>? best;
  Timer? refine;
  int? watchId;
  void complete(Map<String, dynamic> data) {
    if (result.isCompleted) return;
    refine?.cancel();
    final id = watchId;
    if (id != null) geolocation.clearWatch(id);
    result.complete(data);
  }

  try {
    watchId = geolocation.watchPosition(
      ((web.GeolocationPosition fix) {
        if (result.isCompleted) return;
        final accuracy = fix.coords.accuracy;
        if (best == null || accuracy <= (best!['accuracy'] as double)) {
          best = {
            'status': 'success',
            'latitude': fix.coords.latitude,
            'longitude': fix.coords.longitude,
            'accuracy': accuracy,
          };
        }
        if (accuracy <= _goodAccuracy) {
          complete(best!);
        } else {
          refine ??= Timer(
            quick ? const Duration(seconds: 2) : _refineTime,
            () => complete(best!),
          );
        }
      }).toJS,
      ((web.GeolocationPositionError error) {
        complete(
          best ??
              {
                'status': switch (error.code) {
                  1 => 'permission_denied',
                  3 => 'timeout',
                  _ => 'browser_unavailable',
                },
              },
        );
      }).toJS,
      web.PositionOptions(
        enableHighAccuracy: true,
        maximumAge: 0,
        timeout: 20000,
      ),
    );
    // Có kết quả ngay trong lúc gọi watchPosition: dừng nghe ở đây.
    if (result.isCompleted) geolocation.clearWatch(watchId);
  } catch (_) {
    return {'status': 'browser_unavailable'};
  }
  return result.future;
}

// Browser permissions must be changed through its site settings UI.
Future<void> openSettings() async {}

// Trình duyệt không chạy nền được: app tự hỏi vị trí 3 giây/lần khi mở trang.
Future<bool> startTracking(
  String title,
  String text, {
  int progress = 0,
  String stopLabel = 'THOÁT DẪN ĐƯỜNG',
}) async => false;

Stream<Map<String, dynamic>> trackedFixes() => const Stream.empty();

Future<void> updateTracking(
  String title,
  String text, {
  int progress = 0,
  String stopLabel = 'THOÁT DẪN ĐƯỜNG',
}) async {}

Future<void> stopTracking() async {}
