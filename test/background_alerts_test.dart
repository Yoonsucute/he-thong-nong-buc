import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';
import 'package:he_thong_nong_buc/services/background_alerts.dart';

void main() {
  final now = DateTime.parse('2026-12-05T11:30:00+07:00');

  Reading alert(String id, double hi, {int minutesAgo = 2}) =>
      Reading.fromJson({
        'device_id': id,
        'temperature': 33.0,
        'humidity': 65.0,
        'heat_index': hi,
        'created_at': now
            .subtract(Duration(minutes: minutesAgo))
            .toIso8601String(),
      });

  Station station(String id, {bool virtual = false, String? name}) =>
      Station.fromJson({
        'device_id': id,
        'name': name ?? id,
        'is_virtual': virtual,
        'enabled': true,
      });

  final stations = [
    station('ESP32_01', name: 'Trạm Phú Hòa'),
    station('ESP32_02'),
    station('ESP32_11', virtual: true),
  ];

  test('gộp các trạm thật thành một thông báo, trạm nóng nhất đứng đầu', () {
    final decision = decideNotification(
      alerts: [alert('ESP32_02', 35.2), alert('ESP32_01', 44.9)],
      stations: stations,
      now: now,
    );
    expect(decision.level, 3); // 44,9 °C: Nguy hiểm (NOAA)
    expect(decision.notice!.title, 'Nóng bức nguy hiểm');
    expect(
      decision.notice!.body,
      'Trạm Phú Hòa: chỉ số nóng 44,9 °C · thêm 1 trạm',
    );
  });

  test('bỏ qua trạm ảo và cảnh báo cũ hơn 20 phút', () {
    final decision = decideNotification(
      alerts: [
        alert('ESP32_11', 45),
        alert('ESP32_01', 40, minutesAgo: 25),
        alert('ESP32_02', 30),
      ],
      stations: stations,
      now: now,
    );
    expect(decision.level, 0);
    expect(decision.notice, isNull);
  });

  test('không báo lại trong 60 phút nếu mức không tăng', () {
    final decision = decideNotification(
      alerts: [alert('ESP32_01', 39)],
      stations: stations,
      now: now,
      lastNotifiedAt: now.subtract(const Duration(minutes: 30)),
      lastLevel: 2,
      lastAlertAt: now.subtract(const Duration(minutes: 20)),
    );
    expect(decision.level, 2);
    expect(decision.notice, isNull);
  });

  test('báo ngay khi mức cảnh báo tăng', () {
    final decision = decideNotification(
      alerts: [alert('ESP32_01', 39)],
      stations: stations,
      now: now,
      lastNotifiedAt: now.subtract(const Duration(minutes: 10)),
      lastLevel: 1,
      lastAlertAt: now.subtract(const Duration(minutes: 15)),
    );
    expect(decision.notice, isNotNull);
  });

  test('báo lại sau 60 phút khi vẫn còn nóng và có số đo mới', () {
    final decision = decideNotification(
      alerts: [alert('ESP32_01', 34)],
      stations: stations,
      now: now,
      lastNotifiedAt: now.subtract(const Duration(minutes: 61)),
      lastLevel: 1,
      lastAlertAt: now.subtract(const Duration(minutes: 30)),
      english: true,
    );
    expect(decision.notice!.title, 'Heat: extreme caution'); // 34 °C (NOAA)
    expect(decision.notice!.body, 'Trạm Phú Hòa: heat index 34.0 °C');
  });

  test('không báo khi không có số đo mới kể từ lần trước', () {
    final latest = alert('ESP32_01', 40);
    final decision = decideNotification(
      alerts: [latest],
      stations: stations,
      now: now,
      lastNotifiedAt: now.subtract(const Duration(hours: 2)),
      lastLevel: 2,
      lastAlertAt: latest.createdAt,
    );
    expect(decision.notice, isNull);
  });
}
