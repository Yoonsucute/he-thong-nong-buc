import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/models/rain_route.dart';
import 'package:he_thong_nong_buc/services/navigation.dart';
import 'package:he_thong_nong_buc/services/user_location_service.dart';
import 'package:he_thong_nong_buc/widgets/station_map.dart';
import 'package:latlong2/latlong.dart';

// Tuyến thử: đi thẳng lên phía bắc 600 m, rẽ phải sang đông 600 m.
const lat0 = 10.77, lon0 = 106.70;
const mPerDegLat = 111320.0;
final mPerDegLon = 111320.0 * math.cos(10.7754 * math.pi / 180);

/// Điểm cách điểm đầu [north] m về bắc và [east] m về đông.
LatLng at(double north, double east) =>
    LatLng(lat0 + north / mPerDegLat, lon0 + east / mPerDegLon);

/// Điểm trên tuyến khi đã đi [along] m, lệch sang trái/phải [side] m.
LatLng along(double along, {double side = 0}) =>
    along <= 600 ? at(along, side) : at(600 - side, along - 600);

UserPosition fix(double distance, {double side = 0, double accuracy = 10}) =>
    UserPosition(along(distance, side: side), accuracy);

Map<String, Object?> step(int type, int begin, String text, [String en = '']) =>
    {'type': type, 'begin_index': begin, 'text': text, 'text_en': en};

RainRoute route({
  List<Map<String, Object?>>? steps,
  List<Map<String, Object?>>? segments,
  double eastShift = 0,
}) => RainRoute({
  'id': 'route-1',
  'distance_km': 1.2,
  'duration_seconds': 360,
  'heat_complete': true,
  'heat_risk': 'high',
  'max_heat_index': 43,
  'rain_notices': [
    {
      'station_id': 'ESP32_01',
      'text': 'Trạm 01 gần tuyến đang ghi nhận có mưa (đo lúc 10:05).',
    },
  ],
  'heat_source_percent': {'esp32': 100},
  'geometry': [
    for (var i = 0; i <= 6; i++)
      [at(i * 100, eastShift).latitude, at(i * 100, eastShift).longitude],
    for (var j = 1; j <= 6; j++)
      [
        at(600, j * 100 + eastShift).latitude,
        at(600, j * 100 + eastShift).longitude,
      ],
  ],
  'segments':
      segments ??
      [
        {'start_index': 0, 'end_index': 6, 'risk': 'low'},
        {'start_index': 6, 'end_index': 12, 'risk': 'high', 'heat_index': 43},
      ],
  'steps':
      steps ??
      [
        step(1, 0, 'Xuất phát theo Lê Lợi', 'Start on Le Loi'),
        step(10, 6, 'Rẽ phải vào Hàm Nghi', 'Turn right onto Ham Nghi'),
        step(4, 12, 'Đến nơi', 'You have arrived'),
      ],
});

NavigationSession session({RainRoute? on, bool vi = true}) => NavigationSession(
  on ?? route(),
  destination: 'chợ Bến Thành',
  vietnamese: vi,
);

void main() {
  test('first fix announces the trip, first street and the rain ahead', () {
    final nav = session();
    final first = nav.update(fix(0));
    expect(first.status, NavStatus.onRoute);
    final said = first.announcements.join(' ');
    expect(said, contains('Bắt đầu dẫn đường đến chợ Bến Thành'));
    expect(said, contains('1,2 km'));
    expect(said, contains('Xuất phát theo Lê Lợi'));
    // Chỉ báo nóng bức mức Nguy hiểm (NOAA); không còn "khả năng mưa %".
    expect(
      said,
      contains('600 mét phía trước nóng bức nguy hiểm, chỉ số 43 độ'),
    );
    expect(said, isNot(contains('khả năng mưa')));
    expect(first.nextStep?.text, 'Rẽ phải vào Hàm Nghi');
    expect(first.toNextM, closeTo(600, 5));
    expect(first.remainingM, closeTo(1200, 5));
    expect(
      first.rainNote,
      'Trạm 01 gần tuyến đang ghi nhận có mưa (đo lúc 10:05).',
    );
    expect(first.heatAhead, 43);
    // Không nhắc lại ở lần sau.
    expect(nav.update(fix(50)).announcements, isEmpty);
  });

  test('turn is announced ahead and again just before, once each', () {
    final nav = session();
    nav.update(fix(0));
    expect(nav.update(fix(250)).announcements, isEmpty); // còn 350 m
    expect(nav.update(fix(350)).announcements, [
      'Khoảng 250 mét nữa, rẽ phải vào Hàm Nghi.',
    ]);
    expect(nav.update(fix(400)).announcements, isEmpty);
    expect(nav.update(fix(560)).announcements, ['Rẽ phải vào Hàm Nghi.']);
    expect(nav.update(fix(580)).announcements, isEmpty);
    final after = nav.update(fix(700));
    expect(after.nextStep?.isArrival, isTrue);
    expect(after.remainingM, closeTo(500, 5));
    expect(after.remainingSeconds, closeTo(150, 3));
  });

  test('a big jump between fixes only gives the near notice', () {
    final nav = session();
    nav.update(fix(0));
    expect(nav.update(fix(570)).announcements, ['Rẽ phải vào Hàm Nghi.']);
  });

  test('two turns close together are read as one sentence', () {
    final nav = session(
      on: route(
        steps: [
          step(1, 0, 'Xuất phát theo Lê Lợi'),
          step(10, 6, 'Rẽ phải vào Hàm Nghi'),
          step(15, 7, 'Rẽ trái vào Pasteur'),
          step(4, 12, 'Đến nơi'),
        ],
      ),
    );
    nav.update(fix(0));
    expect(nav.update(fix(560)).announcements, [
      'Rẽ phải vào Hàm Nghi, rồi rẽ trái vào Pasteur.',
    ]);
  });

  test('one noisy GPS fix away from the route is ignored', () {
    final nav = session();
    nav.update(fix(0));
    final noisy = nav.update(fix(100, side: 150));
    expect(noisy.status, NavStatus.onRoute);
    expect(noisy.needsReroute, isFalse);
    final back = nav.update(fix(120));
    expect(back.status, NavStatus.onRoute);
    expect(back.announcements, isEmpty);
  });

  test('two fixes off the route ask for a new route, said once', () {
    final nav = session();
    nav.update(fix(0));
    nav.update(fix(100, side: 150));
    final off = nav.update(fix(120, side: 160));
    expect(off.status, NavStatus.offRoute);
    expect(off.needsReroute, isTrue);
    expect(off.announcements.single, contains('đi lệch khỏi tuyến'));
    expect(off.distanceFromRouteM, closeTo(160, 5));
    final still = nav.update(fix(130, side: 170));
    expect(still.status, NavStatus.offRoute);
    expect(still.announcements, isEmpty);
    final back = nav.update(fix(140));
    expect(back.status, NavStatus.onRoute);
    expect(back.announcements, contains('Bạn đã quay lại tuyến.'));
  });

  test('allowed distance from the route grows with GPS accuracy', () {
    final nav = session();
    nav.update(fix(0));
    // Sai số 40 m: cho phép lệch tới 80 m.
    expect(
      nav.update(fix(100, side: 70, accuracy: 40)).status,
      NavStatus.onRoute,
    );
    expect(
      nav.update(fix(110, side: 70, accuracy: 40)).status,
      NavStatus.onRoute,
    );
    // Sai số 5 m: lệch 70 m hai lần là đi sai.
    nav.update(fix(120, side: 70, accuracy: 5));
    expect(
      nav.update(fix(130, side: 70, accuracy: 5)).status,
      NavStatus.offRoute,
    );
  });

  test('weak GPS never triggers a reroute and is said once', () {
    final nav = session();
    nav.update(fix(100));
    final first = nav.update(fix(100, side: 500, accuracy: 150));
    expect(first.status, NavStatus.weakSignal);
    expect(first.announcements.single, contains('GPS yếu'));
    for (var i = 0; i < 4; i++) {
      final again = nav.update(fix(100, side: 500, accuracy: 150));
      expect(again.status, NavStatus.weakSignal);
      expect(again.needsReroute, isFalse);
      expect(again.announcements, isEmpty);
    }
    // Progress is kept from before the weak signal.
    expect(nav.last!.remainingM, closeTo(1100, 5));
    expect(nav.update(fix(110)).status, NavStatus.onRoute);
  });

  test('NaN accuracy counts as a weak signal', () {
    final nav = session();
    nav.update(fix(0));
    expect(
      nav.update(fix(100, accuracy: double.nan)).status,
      NavStatus.weakSignal,
    );
  });

  test('going back along the route says wrong way, then recovers', () {
    final nav = session();
    nav.update(fix(0));
    nav.update(fix(300));
    nav.update(fix(500));
    expect(nav.update(fix(400)).status, NavStatus.onRoute);
    final wrong = nav.update(fix(380));
    expect(wrong.status, NavStatus.wrongWay);
    expect(wrong.announcements.single, contains('ngược hướng'));
    expect(nav.update(fix(360)).announcements, isEmpty);
    // Quay đầu, đi lại về phía trước.
    expect(nav.update(fix(450)).status, NavStatus.wrongWay);
    expect(nav.update(fix(520)).status, NavStatus.onRoute);
  });

  test('going back a long way asks for a new route', () {
    final nav = session();
    nav.update(fix(0));
    nav.update(fix(500));
    nav.update(fix(300));
    final far = nav.update(fix(150));
    expect(far.status, NavStatus.offRoute);
    expect(far.needsReroute, isTrue);
    expect(far.announcements.single, contains('ngược tuyến khá xa'));
  });

  test('arrival is announced once and the session stays arrived', () {
    final nav = session();
    nav.update(fix(0));
    nav.update(fix(1000));
    final done = nav.update(fix(1190));
    expect(done.arrived, isTrue);
    expect(done.announcements, contains('Bạn đã đến chợ Bến Thành.'));
    expect(done.remainingM, 0);
    expect(done.nextStep, isNull);
    final later = nav.update(fix(600, side: 400));
    expect(later.arrived, isTrue);
    expect(later.announcements, isEmpty);
  });

  test('arriving with weak GPS near the end still counts', () {
    final nav = session();
    nav.update(fix(0));
    final done = nav.update(fix(1195, accuracy: 120));
    expect(done.arrived, isTrue);
  });

  test('a route without turn steps still tracks distance and arrival', () {
    final nav = session(
      on: route(steps: const [], segments: const []),
    );
    final first = nav.update(fix(0));
    expect(first.announcements.single, startsWith('Bắt đầu dẫn đường'));
    expect(first.nextStep, isNull);
    expect(first.heatAhead, isNull);
    expect(nav.update(fix(700)).remainingM, closeTo(500, 5));
    expect(nav.update(fix(1195)).arrived, isTrue);
  });

  test('English session speaks English', () {
    final nav = session(vi: false);
    final said = nav.update(fix(0)).announcements.join(' ');
    expect(said, contains('Starting navigation to chợ Bến Thành'));
    expect(said, contains('Start on Le Loi'));
    expect(nav.update(fix(350)).announcements, [
      'In 250 meters, turn right onto Ham Nghi.',
    ]);
  });

  test('a rerouted session says a new route is ready', () {
    final nav = NavigationSession(
      route(),
      destination: 'chợ Bến Thành',
      rerouted: true,
    );
    expect(
      nav.update(fix(0)).announcements.first,
      startsWith('Đã có đường mới. Còn 1,2 km'),
    );
  });

  test('broken routes cannot be navigated', () {
    RainRoute withPoints(List<List<double>> points) => RainRoute({
      'id': 'x',
      'distance_km': 0,
      'duration_seconds': 0,
      'geometry': points,
      'segments': const [],
    });
    expect(
      NavigationSession.canNavigate(
        withPoints([
          [10, 106],
        ]),
      ),
      isFalse,
    );
    expect(
      NavigationSession.canNavigate(
        withPoints([
          [10, 106],
          [10, 106],
        ]),
      ),
      isFalse,
    );
    expect(
      () => NavigationSession(withPoints([]), destination: ''),
      throwsArgumentError,
    );
  });

  test('bad step data from the server is skipped', () {
    final parsed = route(
      steps: [
        {'type': 'x', 'begin_index': 1, 'text': 'a'},
        {'type': 10, 'begin_index': 6},
        {'type': 10, 'begin_index': 6, 'text': ''},
        step(10, 6, 'Rẽ phải vào Hàm Nghi'),
      ],
    );
    expect(parsed.steps.map((s) => s.text), ['Rẽ phải vào Hàm Nghi']);
  });

  test('overlap tells a different road from the same road', () {
    final a = route(), shifted = route(eastShift: 500);
    expect(NavigationSession.overlap(a, a), 1);
    expect(NavigationSession.overlap(a, shifted), lessThan(.6));
    expect(NavigationSession.overlap(a, route(eastShift: 2000)), 0);
  });

  testWidgets(
    'StationMap shows A/B before start, motorcycle + green flag while navigating, and clears cleanly',
    (tester) async {
      final r1 = route();
      final plan = RainPlan({
        'recommended_route_id': 'r1',
        'shortest_route_id': 'r1',
        'lowest_risk_route_id': 'r1',
        'routes': [
          {
            'id': 'r1',
            'distance_km': r1.distanceKm,
            'duration_seconds': r1.durationSeconds,
            'geometry': [
              for (final p in r1.geometry) [p.latitude, p.longitude],
            ],
            'segments': const [],
          },
        ],
      });

      Widget buildMap({required bool navigating, RainPlan? routePlan}) =>
          MaterialApp(
            home: Scaffold(
              body: StationMap(
                stations: const [],
                onSelect: (_) {},
                loadTiles: false,
                routePlan: routePlan,
                selectedRouteId: routePlan == null ? null : 'r1',
                navigating: navigating,
                navRoute: navigating ? r1 : null,
              ),
            ),
          );

      // 1. Before start: A and B endpoint pins, no motorcycle/flag.
      await tester.pumpWidget(buildMap(navigating: false, routePlan: plan));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('route-start-a')), findsOneWidget);
      expect(find.byKey(const ValueKey('route-end-b')), findsOneWidget);
      expect(find.byKey(const ValueKey('route-moto-marker')), findsNothing);
      expect(find.byKey(const ValueKey('route-flag-marker')), findsNothing);

      // 2. Start trip: motorcycle at origin + green flag at destination.
      await tester.pumpWidget(buildMap(navigating: true, routePlan: plan));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('route-moto-marker')), findsOneWidget);
      expect(find.byKey(const ValueKey('route-flag-marker')), findsOneWidget);
      expect(find.byKey(const ValueKey('route-start-a')), findsNothing);
      expect(find.byKey(const ValueKey('route-end-b')), findsNothing);

      // 3. Stop trip: reverts to A and B cleanly.
      await tester.pumpWidget(buildMap(navigating: false, routePlan: plan));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('route-start-a')), findsOneWidget);
      expect(find.byKey(const ValueKey('route-end-b')), findsOneWidget);
      expect(find.byKey(const ValueKey('route-moto-marker')), findsNothing);

      // 4. Clear route: zero ghost markers.
      await tester.pumpWidget(buildMap(navigating: false, routePlan: null));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('route-start-a')), findsNothing);
      expect(find.byKey(const ValueKey('route-moto-marker')), findsNothing);
      expect(find.byKey(const ValueKey('route-flag-marker')), findsNothing);
    },
  );
}
