import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';

import 'widget_test.dart' as fixtures;

/// Tên trạm hiện cho người dùng: "Trạm 01", không bao giờ ghi mã mạch
/// "ESP32_01".
void main() {
  test('board codes become station numbers, own names are kept', () {
    expect(stationLabel('ESP32_01'), 'Trạm 01');
    expect(stationLabel('esp32_15'), 'Trạm 15');
    expect(stationLabel('ESP32-7'), 'Trạm 07');
    expect(stationLabel('ESP32_100'), 'Trạm 100');
    expect(stationLabel('VIRTUAL_02'), 'Trạm mô phỏng 02');
    expect(stationLabel('Trạm Bình Dương'), 'Trạm Bình Dương');
    expect(stationLabel('Ảo 01 · Chợ Bến Thành'), 'Ảo 01 · Chợ Bến Thành');

    final unnamed = Station.fromJson({'device_id': 'ESP32_12'});
    expect(unnamed.id, 'ESP32_12', reason: 'mã vẫn dùng để gọi máy chủ');
    expect(unnamed.name, 'Trạm 12');
    expect(unnamed.code, 'Trạm 12');
    final sameAsCode = Station.fromJson({
      'device_id': 'ESP32_01',
      'name': 'ESP32_01',
    });
    expect(sameAsCode.name, 'Trạm 01');
    final named = Station.fromJson({
      'device_id': 'ESP32_01',
      'name': 'Trạm Bình Dương',
    });
    expect(named.name, 'Trạm Bình Dương');
    expect(named.code, 'Trạm 01');
  });

  test('simulated stations are always labelled, never look real', () {
    // Trạm ảo ESP32_11..18: máy chủ gắn cờ is_virtual.
    final simulated = Station.fromJson({
      'device_id': 'ESP32_12',
      'name': 'ESP32_12',
      'is_virtual': true,
    });
    expect(simulated.name, 'Trạm mô phỏng 12');
    expect(simulated.code, 'Trạm mô phỏng 12');
    expect(simulated.isVirtual, isTrue);
    final namedSimulated = Station.fromJson({
      'device_id': 'ESP32_13',
      'name': 'Chợ Bến Thành',
      'is_virtual': true,
    });
    expect(namedSimulated.name, 'Chợ Bến Thành (mô phỏng)');
    expect(stationLabel('ESP32_12', simulated: true), 'Trạm mô phỏng 12');
    expect(stationLabel('Trạm mô phỏng A', simulated: true), 'Trạm mô phỏng A');
    // Trạm thật cùng kiểu mã không bị gắn nhãn.
    expect(Station.fromJson({'device_id': 'ESP32_01'}).name, 'Trạm 01');
  });

  test('forecast and dust flags are read from the server', () {
    expect(
      Forecast.fromJson({
        'simulated': true,
        'forecast_next_5_hours': [],
      }).simulated,
      isTrue,
    );
    expect(Forecast.fromJson({}).simulated, isFalse);
    expect(
      Reading.fromJson({
        'dust_ug_m3': 40,
        'dust_calibrated': false,
      }).dustCalibrated,
      isFalse,
    );
    expect(
      Reading.fromJson({
        'dust_ug_m3': 40,
        'dust_calibrated': true,
      }).dustCalibrated,
      isTrue,
    );
    expect(
      Reading.fromJson({'dust_ug_m3': 40}).dustCalibrated,
      isFalse,
      reason: 'thiếu cờ thì coi như chưa hiệu chuẩn',
    );
  });

  testWidgets('no screen shows the board code ESP32_xx', (tester) async {
    fixtures.phoneSize(tester, const Size(390, 844));
    final api = fixtures.fixtureApi(
      devices: [
        fixtures.station('ESP32_01', 'ESP32_01'),
        fixtures.station('ESP32_15', 'ESP32_15'),
        fixtures.station('ESP32_02', 'Trạm Thủ Đức'),
      ],
    );
    addTearDown(api.close);
    await tester.pumpWidget(
      MyApp(api: api, autoRefresh: false, loadMapTiles: false),
    );
    await tester.pumpAndSettle();

    void noBoardCode(String tab) {
      expect(find.textContaining('ESP32'), findsNothing, reason: tab);
    }

    noBoardCode('Thời tiết');
    await tester.tap(find.text('Bản đồ').last);
    await tester.pumpAndSettle();
    noBoardCode('Bản đồ');
    expect(find.text('Trạm 01'), findsWidgets);
    expect(find.text('Trạm 15'), findsWidgets);
    // Trạm có tên riêng: tên riêng, kèm số trạm.
    expect(find.text('Trạm Thủ Đức'), findsWidgets);
    await tester.tap(find.text('Cảnh báo').last);
    await tester.pumpAndSettle();
    noBoardCode('Cảnh báo');
  });

  testWidgets('map tab marks the simulated station, not the real one', (
    tester,
  ) async {
    fixtures.phoneSize(tester, const Size(390, 844));
    final api = fixtures.fixtureApi(
      devices: [
        fixtures.station('ESP32_01', 'ESP32_01'),
        fixtures.station('ESP32_12', 'ESP32_12')..['is_virtual'] = true,
      ],
    );
    addTearDown(api.close);
    await tester.pumpWidget(
      MyApp(api: api, autoRefresh: false, loadMapTiles: false),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Bản đồ').last);
    await tester.pumpAndSettle();
    expect(find.text('Trạm mô phỏng 12'), findsWidgets);
    expect(
      find.text('Trạm 12'),
      findsNothing,
      reason: 'trạm mô phỏng không được trông như trạm thật',
    );
    expect(find.text('Trạm 01'), findsWidgets);
    expect(find.byKey(const ValueKey('simulated-badge')), findsWidgets);
    expect(
      find.textContaining('số liệu giả lập, không phải cảm biến thật'),
      findsWidgets,
    );
  });

  testWidgets('alert bell counts only stations that are hot now', (
    tester,
  ) async {
    // A3: không trạm nào nóng thì chuông không được hiện số bản tin cũ (tới 100).
    fixtures.phoneSize(tester, const Size(390, 844));
    final cool = fixtures.station('ESP32_01', 'ESP32_01');
    (cool['latest'] as Map)['heat_index'] = 28.0;
    final api = fixtures.fixtureApi(
      devices: [cool],
      alerts: [
        for (var i = 0; i < 100; i++)
          {
            'device_id': 'ESP32_01',
            'heat_index': 33.0,
            'temperature': 31.0,
            'humidity': 60,
            'created_at':
                '2026-10-28T10:${(i % 60).toString().padLeft(2, '0')}:00+07:00',
          },
      ],
    );
    addTearDown(api.close);
    await tester.pumpWidget(
      MyApp(api: api, autoRefresh: false, loadMapTiles: false),
    );
    await tester.pumpAndSettle();
    final bellBadges = find.descendant(
      of: find.byType(NavigationBar),
      matching: find.byType(Badge),
    );
    for (final badge in tester.widgetList<Badge>(bellBadges)) {
      expect(badge.isLabelVisible, isFalse, reason: 'không trạm nào đang nóng');
    }
  });

  testWidgets('alerts tab shows one row per heat episode with its time span', (
    tester,
  ) async {
    // A4: máy chủ gộp bản tin liên tiếp thành một đợt; app hiện khoảng thời gian và số bản tin.
    fixtures.phoneSize(tester, const Size(390, 844));
    final api = fixtures.fixtureApi(
      alerts: [
        {
          'device_id': 'ESP32_01',
          'heat_index': 36.5,
          'temperature': 32.0,
          'humidity': 60,
          'created_at': '2026-10-29T11:40:00+07:00',
          'started_at': '2026-10-29T10:05:00+07:00',
          'ended_at': '2026-10-29T11:40:00+07:00',
          'readings': 42,
        },
      ],
    );
    addTearDown(api.close);
    await tester.pumpWidget(
      MyApp(api: api, autoRefresh: false, loadMapTiles: false),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cảnh báo').last);
    await tester.pumpAndSettle();
    expect(find.textContaining('10:05 – 11:40'), findsOneWidget);
    expect(find.textContaining('42 bản tin'), findsOneWidget);
    expect(find.textContaining('cao nhất'), findsOneWidget);
  });
}
