import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/models/rain_route.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';
import 'package:he_thong_nong_buc/services/navigation.dart';
import 'package:he_thong_nong_buc/services/user_location_service.dart';
import 'package:he_thong_nong_buc/theme/app_theme.dart';
import 'package:he_thong_nong_buc/widgets/active_navigation_overlay.dart';
import 'package:he_thong_nong_buc/widgets/place_search_sheet.dart';
import 'package:he_thong_nong_buc/widgets/station_map.dart';
import 'package:latlong2/latlong.dart';

RainRoute _sampleRoute() => RainRoute({
  'id': 'r1',
  'distance_km': 2.0,
  'duration_seconds': 840, // 14 phút
  'heat_complete': true,
  'heat_risk': 'moderate',
  'max_heat_index': 42.0,
  'heat_coverage_percent': 100.0,
  'heat_source_percent': {'esp32': 100.0},
  'geometry': [
    [10.9800, 106.6700],
    [10.9850, 106.6700],
    [10.9900, 106.6700],
    [10.9900, 106.6800],
  ],
  'segments': [
    {
      'start_index': 0,
      'end_index': 3,
      'risk': 'high',
      'heat_source': 'esp32',
      'heat_index': 42.0,
    },
  ],
  'steps': [
    {'type': 1, 'begin_index': 0, 'text': 'Đi về hướng Trần Văn Ơn'},
    {'type': 10, 'begin_index': 2, 'text': 'Rẽ phải vào Mỹ Phước - Tân Vạn'},
    {'type': 4, 'begin_index': 3, 'text': 'Đến Chợ đầu mối Thủ Đức'},
  ],
});

Widget _wrap(Widget child) => MaterialApp(
  theme: AppTheme.dark(),
  home: Scaffold(body: child),
);

void main() {
  group('NavigationSession followingStep & progress', () {
    test('exposes followingStep and progress ratio along route', () {
      final session = NavigationSession(
        _sampleRoute(),
        destination: 'Chợ đầu mối Thủ Đức',
      );
      final first = session.update(
        const UserPosition(LatLng(10.9800, 106.6700), 8),
      );
      expect(first.status, NavStatus.onRoute);
      expect(first.nextStep?.text, 'Rẽ phải vào Mỹ Phước - Tân Vạn');
      expect(first.followingStep?.text, 'Đến Chợ đầu mối Thủ Đức');
      expect(first.progress, closeTo(0.0, 0.05));

      final mid = session.update(
        const UserPosition(LatLng(10.9900, 106.6700), 8),
      );
      expect(mid.progress, greaterThan(0.35));
      expect(mid.progress, lessThan(0.75));
    });
  });

  group('ActiveNavigationOverlay (Google Maps-style HUD)', () {
    testWidgets(
      'renders maneuver card, Then chip, ETA/clock, Re-center, Mute, Stop & Reroute',
      (tester) async {
        var muted = false;
        var recentered = 0;
        var stopped = 0;
        var rerouted = 0;
        final route = _sampleRoute();
        final session = NavigationSession(route, destination: 'Thủ Đức');
        final update = session.update(
          const UserPosition(LatLng(10.9850, 106.6700), 8),
        );

        await tester.pumpWidget(
          _wrap(
            StatefulBuilder(
              builder: (context, setState) => ActiveNavigationOverlay(
                map: const ColoredBox(color: Color(0xFF102030)),
                destination: 'Thủ Đức',
                update: update,
                rerouting: false,
                muted: muted,
                fallbackRoute: route,
                now: DateTime(2026, 12, 15, 2, 16),
                onToggleMute: () => setState(() => muted = !muted),
                onRecenter: () => recentered++,
                onStop: () => stopped++,
                onReroute: () => rerouted++,
              ),
            ),
          ),
        );

        expect(find.byKey(const ValueKey('navigation-banner')), findsOneWidget);
        expect(
          find.text('Rẽ phải vào Mỹ Phước - Tân Vạn'),
          findsOneWidget,
        );
        expect(find.byKey(const ValueKey('nav-then-chip')), findsOneWidget);
        expect(find.text('Sau đó'), findsOneWidget);
        expect(find.textContaining('Nóng phía trước: 42°C'), findsOneWidget);
        expect(find.byKey(const ValueKey('nav-eta')), findsOneWidget);
        expect(find.byKey(const ValueKey('nav-distance-eta')), findsOneWidget);

        await tester.tap(find.byKey(const ValueKey('nav-recenter')));
        await tester.tap(find.byKey(const ValueKey('nav-mute-toggle')));
        await tester.tap(find.byKey(const ValueKey('nav-reroute')));
        await tester.tap(find.byKey(const ValueKey('nav-stop')));
        await tester.pump();

        expect(recentered, 1);
        expect(muted, isTrue);
        expect(rerouted, 1);
        expect(stopped, 1);
      },
    );
  });

  group('PlaceSearchResultsCard & PlacePreviewCard', () {
    testWidgets('shows search results and triggers select, directions, start', (
      tester,
    ) async {
      final places = [
        MapPlaceResult.tryParse({
          'label': 'Chợ đầu mối Thủ Đức, Bình Chiểu, TP. Thủ Đức',
          'point': [10.875, 106.725],
        })!,
        MapPlaceResult.tryParse({
          'label': 'Đại học Thủ Dầu Một, 06 Trần Văn Ơn, Bình Dương',
          'point': [10.980, 106.674],
        })!,
      ];
      MapPlaceResult? selected, directed, started;

      await tester.pumpWidget(
        _wrap(
          SingleChildScrollView(
            child: PlaceSearchResultsCard(
              query: 'thủ đức',
              results: places,
              userPoint: const LatLng(10.980, 106.670),
              onSelectPlace: (p) => selected = p,
              onDirections: (p) => directed = p,
              onStart: (p) => started = p,
              onClose: () {},
            ),
          ),
        ),
      );

      expect(find.text('Chợ đầu mối Thủ Đức'), findsOneWidget);
      expect(find.text('Đại học Thủ Dầu Một'), findsOneWidget);

      await tester.tap(find.text('Chợ đầu mối Thủ Đức'));
      await tester.tap(find.text('Chỉ đường').first);
      await tester.tap(find.text('Bắt đầu').first);
      await tester.pump();

      expect(selected?.title, 'Chợ đầu mối Thủ Đức');
      expect(directed?.title, 'Chợ đầu mối Thủ Đức');
      expect(started?.title, 'Chợ đầu mối Thủ Đức');
    });

    testWidgets('PlacePreviewCard shows nearby HeatWatch station heat index', (
      tester,
    ) async {
      final place = MapPlaceResult.tryParse({
        'label': 'Chợ đầu mối Thủ Đức, TP. Hồ Chí Minh',
        'point': [10.9805, 106.6705],
      })!;
      final station = Station.fromJson({
        'device_id': 'esp32_01',
        'name': 'Trạm Thủ Dầu Một',
        'is_online': true,
        'latitude': 10.9800,
        'longitude': 106.6700,
        'latest': {
          'device_id': 'esp32_01',
          'temperature': 35.0,
          'humidity': 65.0,
          'heat_index': 43.2,
          'alert_level': 3,
        },
      });
      var directed = false;
      var started = false;

      await tester.pumpWidget(
        _wrap(
          PlacePreviewCard(
            place: place,
            userPoint: const LatLng(10.975, 106.670),
            stations: [station],
            onDirections: () => directed = true,
            onStart: () => started = true,
            onClose: () {},
          ),
        ),
      );

      expect(find.text('Chợ đầu mối Thủ Đức'), findsOneWidget);
      expect(find.textContaining('43.2 °C'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('place-preview-directions')));
      await tester.tap(find.byKey(const ValueKey('place-preview-start')));
      await tester.pump();

      expect(directed, isTrue);
      expect(started, isTrue);
    });

    testWidgets(
      'StationMap keeps drawing route polyline during navigation even when routePlan is null',
      (tester) async {
        final route = _sampleRoute();
        await tester.pumpWidget(
          _wrap(
            SizedBox(
              height: 400,
              child: StationMap(
                stations: const [],
                onSelect: (_) {},
                loadTiles: false,
                routePlan: null,
                navigating: true,
                navRoute: route,
                navPosition: route.geometry.first,
              ),
            ),
          ),
        );
        await tester.pump();
        final layer = tester.widget<PolylineLayer>(find.byType(PolylineLayer));
        expect(layer.polylines.length, greaterThanOrEqualTo(2));
        expect(layer.polylines.first.points, route.geometry);
      },
    );
  });
}
