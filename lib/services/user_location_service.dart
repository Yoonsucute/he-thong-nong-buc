import 'package:flutter/services.dart';
import 'package:latlong2/latlong.dart';
import 'location_platform_native.dart'
    if (dart.library.js_interop) 'location_platform_web.dart'
    as platform;

class UserPosition {
  const UserPosition(this.point, this.accuracy, {this.precise = true});
  final LatLng point;
  final double accuracy;

  /// false: máy chỉ cho app "Vị trí gần đúng", tọa độ bị làm lệch tới vài km.
  final bool precise;
}

class LocationOutcome {
  const LocationOutcome(this.status, [this.position]);
  final String status;
  final UserPosition? position;

  String get message => switch (status) {
    'success' when !position!.precise =>
      'Điện thoại chỉ cho HeatWatch "Vị trí gần đúng", có thể lệch vài km. Mở cài đặt quyền, bật "Vị trí chính xác" rồi bấm Định vị tôi.',
    'success' when position!.accuracy > 100 =>
      'Vị trí còn lệch tới khoảng ${position!.accuracy.round()} m vì GPS yếu. Ra chỗ thoáng rồi bấm Định vị tôi.',
    'success' =>
      'Vị trí của bạn · Độ chính xác khoảng ${position!.accuracy.round()} m',
    'permission_denied' =>
      'Bạn chưa cấp quyền vị trí. Vẫn có thể nhập điểm đi thủ công.',
    'permission_denied_forever' =>
      'Quyền vị trí đã bị chặn. Mở cài đặt quyền hoặc nhập điểm đi thủ công.',
    'services_declined' || 'deferred' =>
      'Đã để sau. Bạn vẫn xem bản đồ và nhập điểm đi thủ công được.',
    'services_unavailable' =>
      'Chưa bật được vị trí bằng hệ thống. Kiểm tra cài đặt vị trí hoặc nhập điểm đi thủ công.',
    'timeout' =>
      'Chưa nhận được tọa độ. Bấm Định vị tôi để thử lại hoặc nhập điểm đi thủ công.',
    'insecure_context' =>
      'Trình duyệt cần HTTPS để lấy vị trí trên điện thoại. Bạn vẫn có thể nhập điểm đi thủ công.',
    'browser_unavailable' =>
      'Chưa lấy được vị trí từ thiết bị. Hãy bật Vị trí trong cài đặt điện thoại rồi bấm Định vị tôi, hoặc nhập điểm đi thủ công.',
    'interrupted' =>
      'Định vị đã dừng khi rời ứng dụng. Bấm Định vị tôi khi cần.',
    _ => 'Chưa lấy được vị trí. Bạn vẫn có thể nhập điểm đi thủ công.',
  };
}

class UserLocationService {
  static const channel = MethodChannel('heatwatch/location');

  /// [quick]: đang dẫn đường, chỉ chờ GPS chính xác thêm 2 giây.
  Future<LocationOutcome> locate({
    bool automatic = false,
    bool quick = false,
  }) async {
    try {
      final data = await platform.locate(automatic: automatic, quick: quick);
      if (data?['status'] == 'success') {
        final position = parse(data!);
        return position == null
            ? const LocationOutcome('unavailable')
            : LocationOutcome('success', position);
      }
      return LocationOutcome(data?['status'] as String? ?? 'unavailable');
    } on MissingPluginException {
      return const LocationOutcome('unsupported');
    } on PlatformException {
      return const LocationOutcome('unavailable');
    }
  }

  Future<void> openSettings() => platform.openSettings();

  /// Tọa độ hợp lệ từ dữ liệu của máy, hoặc null.
  static UserPosition? parse(Map<String, dynamic> data) {
    final lat = data['latitude'], lon = data['longitude'];
    final acc = data['accuracy'];
    if (lat is! num || lon is! num || acc is! num) return null;
    final latitude = lat.toDouble(), longitude = lon.toDouble();
    final accuracy = acc.toDouble();
    if (!latitude.isFinite ||
        !longitude.isFinite ||
        !accuracy.isFinite ||
        latitude.abs() > 90 ||
        longitude.abs() > 180 ||
        accuracy < 0) {
      return null;
    }
    return UserPosition(
      LatLng(latitude, longitude),
      accuracy,
      precise: data['precise'] != false,
    );
  }

  /// Bật dẫn đường nền (vẫn nhận GPS khi tắt màn hình). false: không hỗ trợ.
  Future<bool> startTracking(
    String title,
    String text, {
    int progress = 0,
    String stopLabel = 'THOÁT DẪN ĐƯỜNG',
  }) => platform.startTracking(
    title,
    text,
    progress: progress,
    stopLabel: stopLabel,
  );

  /// Tọa độ từ dẫn đường nền, khoảng 2 giây một lần.
  /// Nếu người dùng bấm "THOÁT DẪN ĐƯỜNG" trên thông báo, [onStopFromNotification] được gọi.
  Stream<UserPosition> trackedPositions({
    void Function()? onStopFromNotification,
  }) => platform
      .trackedFixes()
      .map((event) {
        if (event['action'] == 'stop') {
          onStopFromNotification?.call();
          return null;
        }
        return parse(event);
      })
      .where((p) => p != null)
      .cast<UserPosition>();

  Future<void> updateTracking(
    String title,
    String text, {
    int progress = 0,
    String stopLabel = 'THOÁT DẪN ĐƯỜNG',
  }) => platform.updateTracking(
    title,
    text,
    progress: progress,
    stopLabel: stopLabel,
  );

  Future<void> stopTracking() => platform.stopTracking();
}
