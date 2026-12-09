import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';
import 'package:he_thong_nong_buc/widgets/station_map.dart';
import 'package:latlong2/latlong.dart';

void main() {
  const distance = Distance();

  test('thermal zones of nearby stations never overlap', () {
    final points = [
      const LatLng(10.974163, 106.678534),
      const LatLng(10.97830, 106.68018),
      const LatLng(10.97660, 106.68820),
      const LatLng(10.96330, 106.67540),
    ];
    final radii = StationMap.thermalZoneRadii(points);
    for (var i = 0; i < points.length; i++) {
      expect(radii[i], lessThanOrEqualTo(450));
      for (var j = i + 1; j < points.length; j++) {
        final gap = distance.as(LengthUnit.Meter, points[i], points[j]);
        expect(radii[i] + radii[j], lessThanOrEqualTo(gap + 0.01));
      }
    }
  });

  test('a lone station keeps the full 450 m zone', () {
    expect(StationMap.thermalZoneRadii([const LatLng(10.97, 106.68)]), [450]);
  });

  test('far-apart stations keep the full zone', () {
    final radii = StationMap.thermalZoneRadii([
      const LatLng(10.77, 106.70),
      const LatLng(10.97, 106.68),
    ]);
    expect(radii, [450, 450]);
  });

  test('a station that lost its signal is drawn grey, not red', () {
    Station station({required bool online}) => Station.fromJson({
      'device_id': 'ESP32_01',
      'is_online': online,
      'latitude': 10.97,
      'longitude': 106.68,
      'latest': {
        'device_id': 'ESP32_01',
        'temperature': 38,
        'humidity': 70,
        'heat_index': 52,
        'latitude': 10.97,
        'longitude': 106.68,
        'created_at': DateTime.now().toIso8601String(),
      },
    });
    expect(StationMap.zoneLevel(station(online: true)), greaterThan(0));
    expect(StationMap.zoneLevel(station(online: false)), -1);
  });
}
