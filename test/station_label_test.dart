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
    expect(stationLabel('VIRTUAL_02'), 'Trạm ảo 02');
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
}
