import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

import '../l10n/app_strings.dart';
import '../models/rain_route.dart';
import '../models/sensor.dart';
import '../services/user_location_service.dart';
import '../theme/app_theme.dart';
import 'dashboard_widgets.dart';

class StationMap extends StatefulWidget {
  const StationMap({
    super.key,
    required this.stations,
    required this.onSelect,
    this.selectedId,
    this.loadTiles = true,
    this.tileProvider,
    this.userPosition,
    this.routePlan,
    this.selectedRouteId,
    this.navigating = false,
    this.navRoute,
    this.navPosition,
    this.onLocate,
    this.locating = false,
    this.focusPoint,
    this.focusLabel,
    this.fullScreen = false,
    this.recenterSignal = 0,
    this.searchPins = const [],
    this.onSearchPinTap,
  });
  final List<Station> stations;
  final ValueChanged<Station> onSelect;
  final String? selectedId;
  final bool loadTiles;
  final TileProvider? tileProvider;
  final UserPosition? userPosition;
  final RainPlan? routePlan;
  final String? selectedRouteId;
  final bool navigating;
  final RainRoute? navRoute;
  final LatLng? navPosition;
  final VoidCallback? onLocate;
  final bool locating;
  final LatLng? focusPoint;
  final String? focusLabel;
  final bool fullScreen;
  final int recenterSignal;
  final List<({LatLng point, String label})> searchPins;
  final ValueChanged<int>? onSearchPinTap;

  @override
  State<StationMap> createState() => _StationMapState();

  /// Bán kính vùng nhiệt: tối đa 450 m nhưng không quá nửa khoảng cách tới
  /// trạm gần nhất, để các vùng không chồng lên nhau và mỗi chỗ trên bản đồ chỉ
  /// mang màu của trạm gần nó nhất.
  /// Mức nóng để tô vùng quanh trạm. Trạm mất tín hiệu (hoặc chỉ còn vị trí
  /// đã lưu) thì tô xám: số đo cũ không còn đúng với bây giờ.
  static int zoneLevel(Station station) =>
      station.online && !station.isLastKnown
      ? (station.latest?.level ?? -1)
      : -1;

  static List<double> thermalZoneRadii(
    List<LatLng> points, {
    double maxRadius = 450,
    double minRadius = 10,
  }) {
    const distance = Distance();
    return [
      for (var i = 0; i < points.length; i++)
        () {
          var nearest = double.infinity;
          for (var j = 0; j < points.length; j++) {
            if (i == j) continue;
            final meters = distance.as(LengthUnit.Meter, points[i], points[j]);
            if (meters < nearest) nearest = meters;
          }
          return (nearest / 2).clamp(minRadius, maxRadius).toDouble();
        }(),
    ];
  }
}

class _StationMapState extends State<StationMap> {
  static final _alternativePattern = StrokePattern.dashed(
    segments: const [8, 7],
  );
  static final _modeledPattern = StrokePattern.dashed(segments: const [9, 6]);
  final _controller = MapController();
  // Một kết nối và một bộ tải ảnh dùng suốt vòng đời bản đồ. Tắt hủy yêu cầu
  // giữa chừng: khi bản đồ tự thu phóng lúc mở, các ô bị hủy bị kẹt trong
  // bộ nhớ ảnh và không bao giờ hiện lại, làm nền bản đồ trống.
  final _tileClient = http.Client();
  late final _tiles = NetworkTileProvider(
    httpClient: _tileClient,
    abortObsoleteRequests: false,
  );
  bool _ready = false;
  bool _hasFittedLocations = false;
  String? _tileError;

  List<Station> get _located =>
      widget.stations.where((e) => e.hasLocation).toList();

  List<CircleMarker> _thermalZones() {
    final located = _located;
    final points = [
      for (final station in located)
        LatLng(station.mapLatitude!, station.mapLongitude!),
    ];
    final radii = StationMap.thermalZoneRadii(points);
    // Trạm mô phỏng: vùng tô rất nhạt, không có lõi đậm, để không trông như
    // số đo thật của cảm biến.
    return [
      for (var i = 0; i < located.length; i++) ...[
        CircleMarker(
          point: points[i],
          radius: radii[i],
          useRadiusInMeter: true,
          color: levelColor(
            StationMap.zoneLevel(located[i]),
          ).withValues(alpha: located[i].isVirtual ? 0.07 : 0.18),
          borderColor: levelColor(
            StationMap.zoneLevel(located[i]),
          ).withValues(alpha: located[i].isVirtual ? 0.45 : 0.7),
          borderStrokeWidth: located[i].isVirtual ? 1 : 1.5,
        ),
        if (!located[i].isVirtual)
          CircleMarker(
            point: points[i],
            radius: radii[i] * 0.4,
            useRadiusInMeter: true,
            color: levelColor(
              StationMap.zoneLevel(located[i]),
            ).withValues(alpha: 0.22),
          ),
      ],
    ];
  }

  void _focusSearch() {
    final point = widget.focusPoint;
    if (!_ready || point == null) return;
    _hasFittedLocations = true;
    _controller.move(point, 14);
  }

  void _focusUser() {
    final position = widget.userPosition;
    if (!_ready || position == null) return;
    _hasFittedLocations = true;
    _controller.move(
      position.point,
      position.accuracy > 3000
          ? 12
          : position.accuracy > 500
          ? 14
          : 16,
    );
  }

  RainRoute? _activeRoute() {
    if (widget.navRoute != null) return widget.navRoute;
    final plan = widget.routePlan;
    if (plan == null) return null;
    return plan.routeById(widget.selectedRouteId) ?? plan.primary;
  }

  void _focusRoute() {
    final plan = widget.routePlan;
    final selected = _activeRoute();
    if (!_ready || (plan == null && selected == null)) return;
    _hasFittedLocations = true;
    final points =
        selected?.geometry ??
        plan!.routes.expand((route) => route.geometry).toList();
    if (points.isEmpty) return;
    _controller.fitCamera(
      CameraFit.bounds(
        bounds: LatLngBounds.fromPoints(points),
        padding: const EdgeInsets.all(35),
        maxZoom: 16,
      ),
    );
  }

  List<Marker> _routeEndpointMarkers(AppStrings s) {
    final route = _activeRoute();
    if (route == null || route.geometry.isEmpty) return const [];
    final startPoint = widget.navigating
        ? (widget.navPosition ?? route.geometry.first)
        : route.geometry.first;
    final endPoint = route.geometry.last;
    if (widget.navigating) {
      return [
        Marker(
          point: endPoint,
          width: 44,
          height: 44,
          alignment: Alignment.center,
          child: Semantics(
            label: s.isVi ? 'Đích đến (cờ xanh)' : 'Destination flag',
            child: Container(
              key: const ValueKey('route-flag-marker'),
              width: 38,
              height: 38,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: const LinearGradient(
                  colors: [Color(0xFF16A34A), Color(0xFF15803D)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                border: Border.all(color: Colors.white, width: 3),
                boxShadow: const [
                  BoxShadow(
                    color: Color(0x6616A34A),
                    blurRadius: 10,
                    offset: Offset(0, 3),
                  ),
                ],
              ),
              child: const Icon(
                Icons.flag_rounded,
                color: Colors.white,
                size: 21,
              ),
            ),
          ),
        ),
        Marker(
          point: startPoint,
          width: 46,
          height: 46,
          alignment: Alignment.center,
          child: Semantics(
            label: s.isVi ? 'Xe máy đang đi' : 'Motorcycle on route',
            child: Container(
              key: const ValueKey('route-moto-marker'),
              width: 40,
              height: 40,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: const LinearGradient(
                  colors: [Color(0xFF155EEF), Color(0xFF0EA5A4)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                border: Border.all(color: Colors.white, width: 3),
                boxShadow: const [
                  BoxShadow(
                    color: Color(0x66155EEF),
                    blurRadius: 12,
                    spreadRadius: 2,
                  ),
                ],
              ),
              child: const Icon(
                Icons.two_wheeler_rounded,
                color: Colors.white,
                size: 22,
              ),
            ),
          ),
        ),
      ];
    }
    return [
      Marker(
        point: startPoint,
        width: 30,
        height: 30,
        alignment: Alignment.center,
        child: Container(
          key: const ValueKey('route-start-a'),
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: const Color(0xFF155EEF),
            shape: BoxShape.circle,
            border: Border.all(color: Colors.white, width: 2.5),
          ),
          child: const Text(
            'A',
            style: TextStyle(
              color: Colors.white,
              fontSize: 12,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
      ),
      Marker(
        point: endPoint,
        width: 30,
        height: 30,
        alignment: Alignment.center,
        child: Container(
          key: const ValueKey('route-end-b'),
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: const Color(0xFF0EA5A4),
            shape: BoxShape.circle,
            border: Border.all(color: Colors.white, width: 2.5),
          ),
          child: const Text(
            'B',
            style: TextStyle(
              color: Colors.white,
              fontSize: 12,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
      ),
    ];
  }

  List<Polyline> _routeLines() {
    final plan = widget.routePlan;
    final selected = _activeRoute();
    if (selected == null || selected.geometry.length < 2) return const [];
    final baseColor = selected.segments.isEmpty
        ? const Color(0xFF2563EB)
        : routeRiskColor(selected.heatRisk);
    final geomLen = selected.geometry.length;
    return [
      if (plan != null && !widget.navigating)
        for (final alternative in plan.routes)
          if (alternative.id != selected.id && alternative.geometry.length >= 2)
            Polyline(
              points: alternative.geometry,
              color: const Color(0xCC9A8AC1),
              strokeWidth: 5,
              pattern: _alternativePattern,
            ),
      // Viền trắng đậm bên ngoài giúp vạch chỉ đường luôn nổi bật trên nền vệ tinh.
      Polyline(
        points: selected.geometry,
        color: Colors.white,
        strokeWidth: widget.navigating ? 11 : 9,
      ),
      // Lớp nền màu đầy đủ toàn tuyến: đảm bảo không bao giờ bị hở hay mất vạch
      // kể cả với tuyến rất ngắn hoặc khi segments rỗng.
      Polyline(
        points: selected.geometry,
        color: baseColor,
        strokeWidth: widget.navigating ? 7 : 5.5,
      ),
      for (final segment in selected.segments)
        if (segment.start >= 0 &&
            segment.end < geomLen &&
            segment.end > segment.start)
          Polyline(
            points: selected.geometry.sublist(segment.start, segment.end + 1),
            color: routeRiskColor(segment.risk),
            strokeWidth: widget.navigating ? 7 : 5.5,
            pattern: segment.risk == RouteRisk.unknown
                ? const StrokePattern.dotted(spacingFactor: 1.8)
                : switch (segment.source) {
                    RouteHeatSource.lstm => const StrokePattern.dotted(
                      spacingFactor: 1.8,
                    ),
                    // Trạm mô phỏng: nét đứt riêng, không lẫn với trạm thật.
                    RouteHeatSource.simulated => _modeledPattern,
                    _ => const StrokePattern.solid(),
                  },
          ),
    ];
  }

  void _focus() {
    if (!_ready) return;
    final points = _located;
    if (points.isEmpty) {
      _controller.move(const LatLng(13, 109), 5);
    } else if (points.length == 1) {
      _controller.move(
        LatLng(points.first.mapLatitude!, points.first.mapLongitude!),
        12,
      );
      _hasFittedLocations = true;
    } else {
      _controller.fitCamera(
        CameraFit.bounds(
          bounds: LatLngBounds.fromPoints(
            points.map((e) => LatLng(e.mapLatitude!, e.mapLongitude!)).toList(),
          ),
          padding: const EdgeInsets.fromLTRB(64, 120, 120, 48),
          maxZoom: 13,
        ),
      );
      _hasFittedLocations = true;
    }
  }

  @override
  void didUpdateWidget(covariant StationMap oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!_ready) return;
    if (widget.recenterSignal != oldWidget.recenterSignal) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || !_ready) return;
        final pos = widget.navPosition ?? widget.userPosition?.point;
        if (pos != null) {
          _controller.move(pos, 17);
        } else {
          _focusRoute();
        }
      });
      return;
    }
    if (widget.focusPoint != null &&
        widget.focusPoint != oldWidget.focusPoint) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _focusSearch();
      });
      return;
    }
    if (widget.userPosition != null &&
        widget.userPosition != oldWidget.userPosition) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _focusUser();
      });
      return;
    }
    if ((widget.routePlan != null || widget.navRoute != null) &&
        (widget.routePlan != oldWidget.routePlan ||
            widget.selectedRouteId != oldWidget.selectedRouteId ||
            (widget.navigating && !oldWidget.navigating))) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _focusRoute();
      });
      return;
    }
    final needsInitialFit = !_hasFittedLocations && _located.isNotEmpty;
    final selectionChanged = widget.selectedId != oldWidget.selectedId;
    if (needsInitialFit || selectionChanged) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || !_ready) return;
        final match = _located.where((e) => e.id == widget.selectedId);
        if (selectionChanged && match.isNotEmpty) {
          _controller.move(
            LatLng(match.first.mapLatitude!, match.first.mapLongitude!),
            13,
          );
          _hasFittedLocations = true;
        } else if (!_hasFittedLocations && _located.isNotEmpty) {
          _focus();
        }
      });
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    _tileClient.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    final s = AppStrings.of(context);
    final mapWidget = Stack(
      children: [
        FlutterMap(
                    mapController: _controller,
                    options: MapOptions(
                      // Nền tối trong lúc ảnh vệ tinh đang tải, tránh ô xám sáng.
                      backgroundColor: const Color(0xFF0B1622),
                      initialCenter: const LatLng(13, 109),
                      initialZoom: 5,
                      minZoom: 3,
                      maxZoom: 19,
                      onMapReady: () {
                        _ready = true;
                        // Căn khung ở khung hình sau: dời bản đồ ngay trong
                        // onMapReady (lúc lớp ảnh nền đang tải lượt đầu ở mức
                        // 5) làm ô ảnh mức mới tải xong mà không được vẽ trên
                        // bản web, nền đen tới khi người dùng chạm bản đồ.
                        WidgetsBinding.instance.addPostFrameCallback((_) {
                          if (!mounted) return;
                          if (_activeRoute() != null) {
                            _focusRoute();
                          } else if (widget.focusPoint != null) {
                            _focusSearch();
                          } else if (widget.userPosition != null) {
                            _focusUser();
                          } else {
                            _focus();
                          }
                        });
                      },
                      interactionOptions: const InteractionOptions(
                        flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
                      ),
                    ),
                    children: [
                      if (widget.loadTiles)
                        TileLayer(
                          // Imagery only; do not overlay hybrid/reference labels.
                          urlTemplate:
                              'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
                          maxNativeZoom: 19,
                          tileProvider: widget.tileProvider ?? _tiles,
                          // Hiện ô ngay khi tải xong, không chạy hiệu ứng mờ dần.
                          tileDisplay: const TileDisplay.instantaneous(),
                          userAgentPackageName: 'com.example.he_thong_nong_buc',
                          errorTileCallback: (tile, error, stackTrace) {
                            if (mounted && _tileError == null) {
                              WidgetsBinding.instance.addPostFrameCallback((_) {
                                if (mounted) {
                                  setState(
                                    () => _tileError = s.isVi
                                        ? 'Không tải được ảnh nền. Kiểm tra Internet.'
                                        : 'Unable to load map tiles. Check Internet.',
                                  );
                                }
                              });
                            }
                          },
                        ),
                      if (_located.isNotEmpty)
                        CircleLayer(circles: _thermalZones()),
                      if (widget.userPosition != null)
                        CircleLayer(
                          circles: [
                            CircleMarker(
                              point: widget.userPosition!.point,
                              radius: widget.userPosition!.accuracy,
                              useRadiusInMeter: true,
                              color: const Color(0x22155EEF),
                              borderColor: const Color(0x88155EEF),
                              borderStrokeWidth: 1.5,
                            ),
                          ],
                        ),
                      // Vạch chỉ đường vẽ TRÊN vùng nhiệt để luôn hiển thị rõ, không bị che khuất.
                      PolylineLayer(polylines: _routeLines()),
                      // Labels are tied to geographic coordinates and painted
                      // underneath device pins. They never intercept taps or drags.
                      IgnorePointer(
                        child: MarkerLayer(
                          markers: [
                            _island(
                              const LatLng(16.5414, 111.6853),
                              'Hoàng Sa',
                            ),
                            _island(
                              const LatLng(8.6444, 111.9192),
                              'Trường Sa',
                            ),
                          ],
                        ),
                      ),
                      MarkerLayer(
                        markers: [
                          for (final station in _located)
                            Marker(
                              point: LatLng(
                                station.mapLatitude!,
                                station.mapLongitude!,
                              ),
                              width: 96,
                              height: 82,
                              alignment: Alignment.topCenter,
                              child: _stationMarker(context, hw, s, station),
                            ),
                        ],
                      ),
                      if (widget.searchPins.isNotEmpty && !widget.navigating)
                        MarkerLayer(
                          markers: [
                            for (var i = 0; i < widget.searchPins.length; i++)
                              Marker(
                                point: widget.searchPins[i].point,
                                width: 42,
                                height: 42,
                                alignment: Alignment.topCenter,
                                child: GestureDetector(
                                  onTap: () => widget.onSearchPinTap?.call(i),
                                  child: Tooltip(
                                    message: widget.searchPins[i].label,
                                    child: const Icon(
                                      Icons.location_on_rounded,
                                      color: Color(0xFFDC2626),
                                      size: 38,
                                      shadows: [
                                        Shadow(
                                          color: Color(0x88000000),
                                          blurRadius: 6,
                                          offset: Offset(0, 2),
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                              ),
                          ],
                        ),
                      if (widget.focusPoint != null)
                        MarkerLayer(
                          markers: [
                            Marker(
                              point: widget.focusPoint!,
                              width: 170,
                              height: 54,
                              alignment: Alignment.topCenter,
                              child: Column(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  if ((widget.focusLabel ?? '').isNotEmpty)
                                    Container(
                                      padding: const EdgeInsets.symmetric(
                                        horizontal: 8,
                                        vertical: 3,
                                      ),
                                      decoration: BoxDecoration(
                                        color: const Color(0xE60F172A),
                                        borderRadius: BorderRadius.circular(
                                          999,
                                        ),
                                        border: Border.all(
                                          color: Colors.white.withValues(
                                            alpha: 0.3,
                                          ),
                                        ),
                                      ),
                                      child: Text(
                                        widget.focusLabel!,
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: const TextStyle(
                                          color: Colors.white,
                                          fontSize: 10.5,
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                    ),
                                  const SizedBox(height: 3),
                                  Container(
                                    width: 16,
                                    height: 16,
                                    decoration: BoxDecoration(
                                      color: const Color(0xFFEA580C),
                                      shape: BoxShape.circle,
                                      border: Border.all(
                                        color: Colors.white,
                                        width: 3,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      if (widget.userPosition != null && !widget.navigating)
                        MarkerLayer(
                          markers: [
                            Marker(
                              point: widget.userPosition!.point,
                              width: 148,
                              height: 20,
                              alignment: Alignment.center,
                              child: Semantics(
                                label: s.yourLocation,
                                child: Stack(
                                  clipBehavior: Clip.none,
                                  alignment: Alignment.center,
                                  children: [
                                    Positioned(
                                      bottom: 28,
                                      left: 0,
                                      right: 0,
                                      child: Container(
                                        padding: const EdgeInsets.symmetric(
                                          horizontal: 8,
                                          vertical: 4,
                                        ),
                                        decoration: BoxDecoration(
                                          color: hw.cardSurface,
                                          border: Border.all(color: hw.blue),
                                          borderRadius: BorderRadius.circular(
                                            10,
                                          ),
                                          boxShadow: [
                                            BoxShadow(
                                              color: hw.cardShadow,
                                              blurRadius: 8,
                                            ),
                                          ],
                                        ),
                                        child: Text(
                                          s.yourLocation,
                                          textAlign: TextAlign.center,
                                          style: TextStyle(
                                            color: hw.blue,
                                            fontSize: 11,
                                            fontWeight: FontWeight.w700,
                                          ),
                                        ),
                                      ),
                                    ),
                                    Container(
                                      key: const ValueKey('user-location-dot'),
                                      width: 20,
                                      height: 20,
                                      decoration: BoxDecoration(
                                        shape: BoxShape.circle,
                                        color: const Color(0xFF155EEF),
                                        border: Border.all(
                                          color: Colors.white,
                                          width: 3,
                                        ),
                                        boxShadow: const [
                                          BoxShadow(
                                            color: Color(0x55155EEF),
                                            blurRadius: 8,
                                          ),
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ],
                        ),
                      if (_routeEndpointMarkers(s) case final routeMarkers
                          when routeMarkers.isNotEmpty)
                        MarkerLayer(markers: routeMarkers),
                    ],
                  ),
                  if (!widget.fullScreen)
                    Positioned(
                      top: 12,
                      right: 12,
                      child: Container(
                      decoration: BoxDecoration(
                        color: hw.cardSurface.withValues(alpha: 0.94),
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: hw.cardBorder),
                        boxShadow: [
                          BoxShadow(
                            color: hw.cardShadow,
                            blurRadius: 12,
                            offset: const Offset(0, 4),
                          ),
                        ],
                      ),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          if (widget.onLocate != null) ...[
                            _control(
                              hw,
                              Icons.my_location,
                              widget.locating ? s.locatingLabel : s.locateMe,
                              () {
                                if (!widget.locating) widget.onLocate!();
                              },
                              active: widget.locating,
                            ),
                            Divider(height: 1, color: hw.cardBorder),
                          ],
                          _control(
                            hw,
                            Icons.center_focus_strong,
                            s.allStationsTooltip,
                            _focus,
                          ),
                          Divider(height: 1, color: hw.cardBorder),
                          _control(
                            hw,
                            Icons.add,
                            s.zoomInTooltip,
                            () => _controller.move(
                              _controller.camera.center,
                              (_controller.camera.zoom + 1).clamp(3, 19),
                            ),
                          ),
                          Divider(height: 1, color: hw.cardBorder),
                          _control(
                            hw,
                            Icons.remove,
                            s.zoomOutTooltip,
                            () => _controller.move(
                              _controller.camera.center,
                              (_controller.camera.zoom - 1).clamp(3, 19),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              );
    if (widget.fullScreen) return mapWidget;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(22),
            border: Border.all(color: hw.cardBorder),
            boxShadow: [
              BoxShadow(
                color: hw.cardShadow,
                blurRadius: 18,
                offset: const Offset(0, 6),
              ),
            ],
          ),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(21),
            child: SizedBox(height: 370, child: mapWidget),
          ),
        ),
        const SizedBox(height: 8),
        Text(s.mapAttribution, style: TextStyle(fontSize: 10, color: hw.muted)),
        if (_tileError != null)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(
              _tileError!,
              style: TextStyle(color: hw.caution, fontSize: 12),
            ),
          ),
        if (_located.length < widget.stations.length)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              s.stationsAwaitingGps(widget.stations.length - _located.length),
              style: TextStyle(fontSize: 12, color: hw.muted),
            ),
          ),
      ],
    );
  }

  Widget _stationMarker(
    BuildContext context,
    HeatWatchColors hw,
    AppStrings s,
    Station station,
  ) {
    final activePin = station.online && !station.isLastKnown;
    final pinColor = activePin
        ? adaptiveLevelColor(context, station.latest?.level ?? -1)
        : hw.offline;
    final selected = station.id == widget.selectedId;
    return Semantics(
      key: ValueKey('device-pin-${station.id}'),
      button: true,
      label:
          '${station.name}, '
          '${station.isVirtual ? '${s.simulatedStationNote}, ' : ''}'
          '${station.online ? (s.isVi ? 'đang kết nối' : 'connected') : (s.isVi ? 'vị trí đã lưu, mất tín hiệu' : 'last known location, signal lost')}, ${s.stationLocationDescription(station)}',
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: () => widget.onSelect(station),
        child: Column(
          children: [
            // Nhãn gọn: chỉ mã thiết bị và nhiệt độ; chi tiết xem khi bấm vào.
            Container(
              height: 42,
              width: 96,
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
              decoration: BoxDecoration(
                color: hw.cardSurface,
                borderRadius: BorderRadius.circular(13),
                border: Border.all(
                  color: selected
                      ? hw.blue
                      : activePin
                      ? pinColor
                      : hw.cardBorder,
                  width: selected ? 2 : 1.3,
                ),
                boxShadow: [
                  BoxShadow(
                    color: hw.cardShadow,
                    blurRadius: 8,
                    offset: const Offset(0, 3),
                  ),
                ],
              ),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Text(
                    // Nhãn ghim hẹp: trạm mô phỏng ghi "Mô phỏng 11".
                    station.isVirtual
                        ? station.code.replaceFirst(
                            'Trạm mô phỏng',
                            s.isVi ? 'Mô phỏng' : 'Sim.',
                          )
                        : station.code,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w800,
                      fontStyle: station.isVirtual
                          ? FontStyle.italic
                          : FontStyle.normal,
                      color: station.isVirtual ? hw.muted : hw.ink,
                    ),
                  ),
                  Text(
                    station.online
                        ? measurement(station.latest?.temperature)
                        : (s.isVi ? 'Mất tín hiệu' : 'Offline'),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w800,
                      color: activePin ? pinColor : hw.offline,
                    ),
                  ),
                ],
              ),
            ),
            Icon(
              // Ghim rỗng cho trạm mô phỏng, ghim đặc cho trạm IoT thật.
              station.isVirtual
                  ? Icons.location_on_outlined
                  : Icons.location_on,
              size: 40,
              color: pinColor,
            ),
          ],
        ),
      ),
    );
  }

  Widget _control(
    HeatWatchColors hw,
    IconData icon,
    String tooltip,
    VoidCallback onTap, {
    bool active = false,
  }) => SizedBox(
    width: 42,
    height: 40,
    child: IconButton(
      onPressed: onTap,
      icon: Icon(icon, size: 20, color: active ? hw.turquoise : hw.blue),
      tooltip: tooltip,
      padding: EdgeInsets.zero,
    ),
  );

  Marker _island(LatLng point, String name) => Marker(
    point: point,
    width: 92,
    height: 32,
    child: Container(
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: const Color(0xFF0F4C81),
        border: Border.all(color: const Color(0xFFC4DCF6)),
        borderRadius: BorderRadius.circular(7),
        boxShadow: const [
          BoxShadow(
            color: Color(0x400F2942),
            blurRadius: 6,
            offset: Offset(0, 2),
          ),
        ],
      ),
      child: Text(
        name,
        style: const TextStyle(
          color: Colors.white,
          fontSize: 12,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
  );
}
