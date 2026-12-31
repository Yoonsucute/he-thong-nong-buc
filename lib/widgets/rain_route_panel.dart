import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';

import '../l10n/app_strings.dart';
import '../models/rain_route.dart';
import '../models/sensor.dart';
import '../services/api_service.dart';
import '../services/user_location_service.dart';
import '../theme/app_theme.dart';
import 'dashboard_widgets.dart';

class RainRoutePanel extends StatefulWidget {
  const RainRoutePanel({
    super.key,
    required this.api,
    required this.onPlan,
    required this.onUseLocation,
    this.defaultOrigin,
    this.onRouteSelected,
    this.onStartNavigation,
  });
  final ApiService api;
  final ValueChanged<RainPlan?> onPlan;
  final Future<UserPosition?> Function() onUseLocation;
  final UserPosition? defaultOrigin;
  final ValueChanged<RainRoute>? onRouteSelected;

  /// Bấm "Bắt đầu dẫn đường" với tuyến đang chọn.
  final ValueChanged<RainRoute>? onStartNavigation;
  @override
  State<RainRoutePanel> createState() => RainRoutePanelState();
}

class RainRoutePanelState extends State<RainRoutePanel> {
  final _start = TextEditingController(), _end = TextEditingController();
  final _expansion = ExpansibleController();
  LatLng? _startPoint, _endPoint;
  static const String _vehicle = 'motorcycle';
  bool _busy = false, _scheduled = false;
  bool _originOverridden = false;
  int _revision = 0;
  DateTime? _departure;
  RainPlan? _plan;
  String? _selectedRouteId;
  String? _message;

  @override
  void initState() {
    super.initState();
    final position = widget.defaultOrigin;
    if (position != null) _setLocationOrigin(position);
  }

  @override
  void didUpdateWidget(covariant RainRoutePanel oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.defaultOrigin != oldWidget.defaultOrigin &&
        widget.defaultOrigin != null &&
        !_originOverridden) {
      // The phone fix can arrive after the panel's first frame. Invalidate the
      // old route outside the parent's build, and recheck manual edits then.
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted || _originOverridden || widget.defaultOrigin == null) {
          return;
        }
        final position = widget.defaultOrigin!;
        if (_startPoint == position.point && _start.text == 'Vị trí của tôi') {
          return;
        }
        setState(() {
          _invalidate();
          _setLocationOrigin(position);
        });
      });
    }
  }

  void _setLocationOrigin(UserPosition position) {
    _startPoint = position.point;
    _start.text = 'Vị trí của tôi';
    _message = null;
  }

  @override
  void dispose() {
    _revision++;
    _start.dispose();
    _end.dispose();
    _expansion.dispose();
    super.dispose();
  }

  void _invalidate() {
    _revision++;
    _busy = false;
    _plan = null;
    _message = null;
    widget.onPlan(null);
  }

  Future<LatLng?> _point(
    String text,
    bool origin,
    AppStrings s, {
    bool autoPick = false,
    LatLng? near,
  }) async {
    final chosen = origin ? _startPoint : _endPoint;
    if (chosen != null) return chosen;
    final parts = text.trim().split(',');
    if (parts.length == 2) {
      final lat = double.tryParse(parts[0].trim()),
          lon = double.tryParse(parts[1].trim());
      if (lat != null &&
          lon != null &&
          lat.isFinite &&
          lon.isFinite &&
          lat.abs() <= 90 &&
          lon.abs() <= 180) {
        return LatLng(lat, lon);
      }
    }
    if (text.trim().length < 3) {
      throw ApiException(
        s.isVi
            ? 'Nhập địa chỉ hoặc vĩ độ, kinh độ cho cả hai điểm.'
            : 'Enter an address or latitude, longitude for both points.',
      );
    }
    // Nhiều nơi trùng tên: máy chủ xếp nơi gần điểm đi lên đầu.
    final results = await widget.api.geocode(text.trim(), near: near);
    if (!mounted) return null;
    if (results.isEmpty) {
      throw ApiException(
        s.isVi
            ? 'Không tìm thấy địa chỉ. Thử nhập thêm tỉnh/thành hoặc dùng tọa độ.'
            : 'Address not found. Try adding city/province or enter coordinates.',
      );
    }
    // Lệnh giọng nói: lấy địa chỉ khớp nhất, không hỏi lại.
    final result = autoPick
        ? results.first
        : await showModalBottomSheet<Map<String, dynamic>>(
            context: context,
            useSafeArea: true,
            builder: (context) => ListView(
              shrinkWrap: true,
              children: [
                Padding(
                  padding: const EdgeInsets.all(20),
                  child: Text(
                    s.chooseExactAddress,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                for (final result in results)
                  ListTile(
                    leading: const Icon(Icons.place_outlined),
                    title: Text('${result['label']}'),
                    onTap: () => Navigator.pop(context, result),
                  ),
              ],
            ),
          );
    if (result == null || !mounted) return null;
    final point = result['point'] as List;
    return LatLng((point[0] as num).toDouble(), (point[1] as num).toDouble());
  }

  Future<void> _useLocation() async {
    final revision = ++_revision;
    final position = await widget.onUseLocation();
    if (!mounted || revision != _revision || position == null) return;
    setState(() {
      _invalidate();
      _originOverridden = false;
      _setLocationOrigin(position);
      _message = AppStrings.of(context).routeOriginDefaultMsg;
    });
  }

  Future<void> _find(AppStrings s, {bool autoPick = false}) async {
    if (_busy) return;
    if (_scheduled && _departure == null) {
      setState(() => _message = s.selectDepartureFirst);
      return;
    }
    final revision = ++_revision;
    setState(() {
      _busy = true;
      _message = s.searchingRoutesMsg;
      _plan = null;
    });
    widget.onPlan(null);
    try {
      final start = await _point(_start.text, true, s, autoPick: autoPick);
      if (!mounted || revision != _revision || start == null) return;
      final end = await _point(
        _end.text,
        false,
        s,
        autoPick: autoPick,
        near: start,
      );
      if (!mounted || revision != _revision || end == null) return;
      // Giờ đã chọn lỡ trôi qua trong lúc chờ: đi ngay.
      final departure = _scheduled && _departure!.isAfter(DateTime.now())
          ? _departure
          : null;
      final plan = await widget.api.rainRoute(start, end, _vehicle, departure);
      if (!mounted || revision != _revision) return;
      setState(() {
        _plan = plan;
        _selectedRouteId = plan.primary.id;
        _message = [
          if (plan.routes.length == 1) s.singleRouteOnly,
          ...plan.warnings,
        ].join(' ');
      });
      widget.onPlan(plan);
    } catch (error) {
      if (mounted && revision == _revision) setState(() => _message = '$error');
    } finally {
      if (mounted && revision == _revision) setState(() => _busy = false);
    }
  }

  /// Kết quả tìm đường hiện tại (null khi chưa tìm hoặc đã xóa).
  RainPlan? get plan => _plan;

  /// Tuyến đang chọn, mặc định là tuyến phù hợp nhất.
  RainRoute? get selectedRoute =>
      _plan?.routeById(_selectedRouteId) ?? _plan?.primary;

  /// Tên nơi đến như người dùng nhập hoặc nói.
  String get destinationLabel => _end.text.trim();

  /// Chọn một tuyến khác trong kết quả (lệnh "tìm đường khác").
  void selectRoute(RainRoute route) {
    if (_plan?.routeById(route.id) == null) return;
    setState(() => _selectedRouteId = route.id);
    widget.onRouteSelected?.call(route);
  }

  /// Đi sai đường: tìm lại tuyến từ [position] tới cùng nơi đến, không hỏi
  /// lại địa chỉ. Trả về kết quả mới hoặc câu báo lỗi.
  Future<({RainPlan? plan, String? problem})> rerouteFrom(
    UserPosition position,
  ) async {
    final s = AppStrings.of(context);
    if (_endPoint == null && _end.text.trim().isEmpty) {
      return (plan: null, problem: s.navNoRoute);
    }
    setState(() {
      _invalidate();
      _scheduled = false;
      _departure = null;
      _originOverridden = false;
      _setLocationOrigin(position);
    });
    await _find(s, autoPick: true);
    if (!mounted) return (plan: null, problem: null);
    if (_plan != null) return (plan: _plan, problem: null);
    return (
      plan: null,
      problem: _message?.isNotEmpty == true ? _message : s.navNoRoute,
    );
  }

  /// Chọn điểm đến từ thanh tìm kiếm địa điểm trên bản đồ và tìm tuyến ngay.
  Future<RainPlan?> planToPlace({
    required String label,
    required LatLng point,
  }) async {
    final s = AppStrings.of(context);
    if (!_expansion.isExpanded) _expansion.expand();
    setState(() {
      _invalidate();
      _scheduled = false;
      _departure = null;
      _end.text = label;
      _endPoint = point;
    });
    if (!(_startPoint != null && _start.text == 'Vị trí của tôi')) {
      final position = await widget.onUseLocation();
      if (!mounted) return null;
      if (position != null) {
        setState(() {
          _originOverridden = false;
          _setLocationOrigin(position);
        });
      }
    }
    await _find(s, autoPick: true);
    if (!mounted) return null;
    return _plan;
  }

  /// Trợ lý giọng nói: điền điểm đi, điểm đến rồi tìm đường ngay.
  /// [origin] rỗng nghĩa là xuất phát từ vị trí hiện tại của người dùng.
  /// Trả về câu báo lỗi để đọc cho người dùng, hoặc null khi đã có tuyến.
  /// [departure]: giờ khởi hành người dùng nói (trong 5 giờ tới); null = đi ngay.
  /// Lần tìm đường bằng giọng nói gần nhất dừng vì không lấy được vị trí
  /// (người dùng không nói nơi đi): trợ lý hỏi lại người dùng đang ở đâu.
  bool get missingOrigin => _missingOrigin;
  bool _missingOrigin = false;

  Future<String?> planByVoice({
    required String destination,
    String origin = '',
    DateTime? departure,
  }) async {
    final s = AppStrings.of(context);
    // Mở khung để người dùng thấy điểm đi, điểm đến và kết quả.
    if (!_expansion.isExpanded) _expansion.expand();
    _missingOrigin = false;
    setState(() {
      _invalidate();
      _scheduled = departure != null;
      _departure = departure;
      _end.text = destination.trim();
      _endPoint = null;
      if (origin.trim().isNotEmpty) {
        _start.text = origin.trim();
        _startPoint = null;
        _originOverridden = true;
      }
    });
    if (origin.trim().isEmpty &&
        !(_startPoint != null && _start.text == 'Vị trí của tôi')) {
      final position = await widget.onUseLocation();
      if (!mounted) return null;
      if (position == null) {
        setState(() {
          _message = s.locationUnavailable;
          _missingOrigin = true;
        });
        return s.locationUnavailable;
      }
      setState(() {
        _originOverridden = false;
        _setLocationOrigin(position);
      });
    }
    await _find(s, autoPick: true);
    if (!mounted || _plan != null) return null;
    return _message?.isNotEmpty == true ? _message : null;
  }

  /// Chọn giờ khởi hành: chỉ trong 5 giờ tới (dự báo LSTM có 5 giờ).
  Future<void> _pickTime() async {
    final s = AppStrings.of(context);
    final now = DateTime.now();
    final time = await showDialog<TimeOfDay>(
      context: context,
      builder: (_) => _ForecastTimePickerDialog(
        initial: TimeOfDay.fromDateTime(_departure ?? now),
      ),
    );
    if (time == null || !mounted) return;
    final picked = departureFromClock(time, DateTime.now());
    setState(() {
      if (picked == null) {
        _message = s.departureTooLate(departureLimitLabel(DateTime.now()));
        return;
      }
      _invalidate();
      _departure = picked;
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    return Container(
      decoration: elevatedCardDecoration(hw, radius: 22),
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          key: const ValueKey('rain-route-panel'),
          controller: _expansion,
          tilePadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 6),
          leading: Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(
              gradient: LinearGradient(colors: [hw.blue, hw.turquoise]),
              borderRadius: BorderRadius.circular(12),
            ),
            child: const Icon(Icons.alt_route, color: Colors.white, size: 22),
          ),
          title: Text(
            s.routePlannerTitle,
            style: TextStyle(fontWeight: FontWeight.w700, color: hw.ink),
          ),
          subtitle: Text(
            s.routePlannerSubtitle,
            style: TextStyle(fontSize: 11, color: hw.muted),
          ),
          childrenPadding: const EdgeInsets.fromLTRB(16, 4, 16, 18),
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.only(top: 16, right: 10),
                  child: Column(
                    children: [
                      _pointBadge('A', hw.blue),
                      Container(width: 2, height: 42, color: hw.cardBorder),
                      _pointBadge('B', hw.turquoise),
                    ],
                  ),
                ),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      TextField(
                        key: const ValueKey('route-start'),
                        controller: _start,
                        decoration: InputDecoration(
                          labelText: s.routeOriginLabel,
                          hintText: s.routeCoordHint,
                        ),
                        onChanged: (_) => setState(() {
                          _originOverridden = true;
                          _startPoint = null;
                          _invalidate();
                        }),
                      ),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton.icon(
                          onPressed: _useLocation,
                          icon: const Icon(Icons.my_location, size: 17),
                          label: Text(s.useMyLocation),
                        ),
                      ),
                      TextField(
                        key: const ValueKey('route-end'),
                        controller: _end,
                        decoration: InputDecoration(
                          labelText: s.routeDestLabel,
                          hintText: s.routeCoordHint,
                        ),
                        onChanged: (_) => setState(() {
                          _endPoint = null;
                          _invalidate();
                        }),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 12),
              decoration: BoxDecoration(
                color: hw.subtleSurface,
                borderRadius: BorderRadius.circular(13),
                border: Border.all(color: hw.cardBorder),
              ),
              child: Row(
                children: [
                  Icon(Icons.two_wheeler, size: 18, color: hw.blue),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      '${s.vehicleLabel}: ${s.motorcycle}',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                        color: hw.ink,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.all(4),
              decoration: BoxDecoration(
                color: hw.subtleSurface,
                borderRadius: BorderRadius.circular(13),
                border: Border.all(color: hw.cardBorder),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: _segmentTab(
                      hw,
                      label: s.leaveNow,
                      selected: !_scheduled,
                      onTap: () => setState(() {
                        _invalidate();
                        _scheduled = false;
                      }),
                    ),
                  ),
                  Expanded(
                    child: _segmentTab(
                      hw,
                      label: s.pickDepartureTitle,
                      selected: _scheduled,
                      onTap: () => setState(() {
                        _invalidate();
                        _scheduled = true;
                      }),
                    ),
                  ),
                ],
              ),
            ),
            if (_scheduled)
              Padding(
                padding: const EdgeInsets.only(top: 10),
                child: SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: _pickTime,
                    icon: const Icon(Icons.schedule, size: 18),
                    label: Text(
                      _departure == null
                          ? s.chooseDateTime
                          : '${_departure!.day}/${_departure!.month} ${_departure!.hour.toString().padLeft(2, '0')}:${_departure!.minute.toString().padLeft(2, '0')}',
                    ),
                  ),
                ),
              ),
            if (_scheduled)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(
                  s.departureWithin5h,
                  key: const ValueKey('departure-limit'),
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        colors: _busy
                            ? [hw.offline, hw.offline]
                            : [hw.blue, hw.turquoise],
                      ),
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: _busy
                          ? null
                          : [
                              BoxShadow(
                                color: hw.blue.withValues(alpha: 0.28),
                                blurRadius: 14,
                                offset: const Offset(0, 5),
                              ),
                            ],
                    ),
                    child: FilledButton.icon(
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.transparent,
                        shadowColor: Colors.transparent,
                        foregroundColor: Colors.white,
                      ),
                      onPressed: _busy ? null : () => _find(s),
                      icon: Icon(
                        _busy ? Icons.hourglass_top : Icons.arrow_forward,
                        size: 18,
                      ),
                      label: Text(_busy ? s.findingRoute : s.findRoute),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                OutlinedButton(
                  onPressed: () => setState(_invalidate),
                  child: Text(s.clearRoute),
                ),
              ],
            ),
            if (_message?.isNotEmpty == true)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 9,
                  ),
                  decoration: BoxDecoration(
                    color: hw.subtleSurface,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: hw.cardBorder),
                  ),
                  child: Text(
                    _message!,
                    style: TextStyle(fontSize: 12, color: hw.ink),
                  ),
                ),
              ),
            if (_plan != null) ...[
              const SizedBox(height: 10),
              _routeCard(
                hw,
                s,
                s.routeRecommended,
                'recommended',
                _plan!.recommended,
                hw.blue,
              ),
              _routeCard(
                hw,
                s,
                s.routeShortest,
                'shortest',
                _plan!.shortest,
                const Color(0xFF6366F1),
              ),
              _routeCard(
                hw,
                s,
                s.routeLowestRisk,
                'lowest_risk',
                _plan!.lowestRisk,
                hw.turquoise,
              ),
              if (_plan!.otherRoutes.isNotEmpty)
                _otherRoutes(hw, s, _plan!.otherRoutes),
              if (widget.onStartNavigation != null &&
                  selectedRoute != null) ...[
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    key: const ValueKey('start-navigation'),
                    onPressed: () => widget.onStartNavigation!(selectedRoute!),
                    icon: const Icon(Icons.two_wheeler_rounded),
                    label: Text(s.navStart),
                  ),
                ),
              ],
              const SizedBox(height: 8),
              Text(
                s.routeLegendColorNote,
                style: TextStyle(fontSize: 11, color: hw.muted),
              ),
              const SizedBox(height: 5),
              Text(
                s.routeLegendSourceNote,
                style: TextStyle(fontSize: 11, color: hw.muted),
              ),
              if (_plan!.routeById(_selectedRouteId) case final route?)
                _segmentDetails(hw, s, route),
            ],
          ],
        ),
      ),
    );
  }

  Widget _pointBadge(String text, Color color) => Container(
    width: 24,
    height: 24,
    alignment: Alignment.center,
    decoration: BoxDecoration(color: color, shape: BoxShape.circle),
    child: Text(
      text,
      style: const TextStyle(
        color: Colors.white,
        fontSize: 12,
        fontWeight: FontWeight.w800,
      ),
    ),
  );

  Widget _segmentTab(
    HeatWatchColors hw, {
    required String label,
    required bool selected,
    required VoidCallback onTap,
  }) => InkWell(
    borderRadius: BorderRadius.circular(10),
    onTap: onTap,
    child: AnimatedContainer(
      duration: const Duration(milliseconds: 180),
      padding: const EdgeInsets.symmetric(vertical: 9, horizontal: 8),
      decoration: BoxDecoration(
        color: selected ? hw.cardSurface : Colors.transparent,
        borderRadius: BorderRadius.circular(10),
        border: selected ? Border.all(color: hw.cardBorder) : null,
      ),
      child: Text(
        label,
        textAlign: TextAlign.center,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: TextStyle(
          fontSize: 12,
          fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
          color: selected ? hw.turquoise : hw.muted,
        ),
      ),
    ),
  );

  Widget _routeCard(
    HeatWatchColors hw,
    AppStrings s,
    String label,
    String role,
    RainRoute? route,
    Color color,
  ) {
    final isSelected = route != null && _selectedRouteId == route.id;
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.symmetric(vertical: 6),
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: isSelected ? color.withValues(alpha: 0.12) : hw.subtleSurface,
        border: Border.all(
          color: isSelected ? color : hw.cardBorder,
          width: isSelected ? 1.8 : 1,
        ),
        borderRadius: BorderRadius.circular(16),
      ),
      child: InkWell(
        onTap: route == null
            ? null
            : () {
                setState(() => _selectedRouteId = route.id);
                widget.onRouteSelected?.call(route);
              },
        child: Container(
          decoration: BoxDecoration(
            border: Border(left: BorderSide(color: color, width: 4)),
          ),
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Align(
                      alignment: Alignment.centerLeft,
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 9,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: color.withValues(alpha: 0.15),
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text(
                          label,
                          style: TextStyle(
                            color: color,
                            fontWeight: FontWeight.w800,
                            fontSize: 11,
                          ),
                        ),
                      ),
                    ),
                  ),
                  if (route != null) ...[
                    const SizedBox(width: 8),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        Text(
                          _duration(route.durationSeconds, s),
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w800,
                            color: color,
                          ),
                        ),
                        Text(
                          '${route.distanceKm.toStringAsFixed(1)} km',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: hw.muted,
                          ),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
              if (route == null) ...[
                const SizedBox(height: 8),
                Text(
                  s.routeUnavailable,
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: hw.muted,
                  ),
                ),
                // Nói rõ vì sao chưa xếp hạng và bao nhiêu phần tuyến có dữ liệu.
                const SizedBox(height: 4),
                Text(
                  s.routeUnrankedReason(
                    _plan!.routes
                        .map((r) => r.heatCoverage ?? 0)
                        .reduce(math.min),
                  ),
                  key: const ValueKey('route-unranked-reason'),
                  style: TextStyle(fontSize: 12, color: hw.muted),
                ),
              ] else ...[
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: hw.cardSurface,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: hw.cardBorder),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              s.isVi ? 'MỨC CHỊU NHIỆT' : 'HEAT EXPOSURE',
                              style: TextStyle(
                                fontSize: 9.5,
                                fontWeight: FontWeight.w700,
                                color: hw.muted,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              s.isVi
                                  ? 'Nóng bức ${s.routeRiskLabel(route.heatRisk)} · Đỉnh ${measurement(route.peakHeat)}'
                                  : 'Heat ${s.routeRiskLabel(route.heatRisk)} · Peak ${measurement(route.peakHeat)}',
                              style: TextStyle(
                                color: routeRiskColor(route.heatRisk),
                                fontWeight: FontWeight.w700,
                                fontSize: 11.5,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: hw.cardSurface,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: hw.cardBorder),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            // Cảm biến mưa của trạm THẬT gần tuyến: chỉ thông
                            // báo, không dự báo, không dùng để xếp hạng.
                            Text(
                              s.isVi
                                  ? 'MƯA TẠI TRẠM GẦN TUYẾN'
                                  : 'RAIN AT NEARBY STATIONS',
                              style: TextStyle(
                                fontSize: 9.5,
                                fontWeight: FontWeight.w700,
                                color: hw.muted,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              route.rainNotes.isNotEmpty
                                  ? (s.isVi
                                        ? route.rainNotes.join(' ')
                                        : s.rainNoticeTitle)
                                  : (s.isVi
                                        ? 'Chưa có trạm thật gần tuyến báo mưa'
                                        : 'No real station near the route reports rain'),
                              style: TextStyle(
                                fontSize: 11.5,
                                fontWeight: FontWeight.w600,
                                color: route.rainNotes.isNotEmpty
                                    ? hw.blue
                                    : hw.ink,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                _coverageBar(route, hw),
                const SizedBox(height: 6),
                Text(
                  s.isVi
                      ? 'Theo thời gian tuyến: trạm thật ${_percentage(route.heatSources[RouteHeatSource.esp32], digits: 1)} · '
                            'LSTM ${_percentage(route.heatSources[RouteHeatSource.lstm], digits: 1)}'
                            '${(route.heatSources[RouteHeatSource.simulated] ?? 0) > 0 ? ' · trạm mô phỏng ${_percentage(route.heatSources[RouteHeatSource.simulated], digits: 1)}' : ''}'
                      : 'Route share: real station ${_percentage(route.heatSources[RouteHeatSource.esp32], digits: 1)} · '
                            'LSTM ${_percentage(route.heatSources[RouteHeatSource.lstm], digits: 1)}'
                            '${(route.heatSources[RouteHeatSource.simulated] ?? 0) > 0 ? ' · simulated ${_percentage(route.heatSources[RouteHeatSource.simulated], digits: 1)}' : ''}',
                  style: TextStyle(fontSize: 11, color: hw.muted),
                ),
                if (!route.heatComplete)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(
                      s.routeUnrankedReason(route.heatCoverage),
                      style: TextStyle(fontSize: 11, color: hw.muted),
                    ),
                  ),
                if (_plan!.reasons[role] case final reason?)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(
                      reason,
                      style: TextStyle(fontSize: 12, color: hw.ink),
                    ),
                  ),
                if (role != 'recommended' && route.id == _plan!.recommendedId)
                  Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: Text(
                      s.sameAsRecommended,
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        color: hw.blue,
                      ),
                    ),
                  ),
                const SizedBox(height: 6),
                TextButton.icon(
                  onPressed: () {
                    setState(() => _selectedRouteId = route.id);
                    widget.onRouteSelected?.call(route);
                  },
                  icon: Icon(
                    isSelected ? Icons.check_circle : Icons.map_outlined,
                    size: 18,
                  ),
                  label: Text(isSelected ? s.viewingOnMap : s.viewOnMap),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _coverageBar(RainRoute route, HeatWatchColors hw) {
    final esp = (route.heatSources[RouteHeatSource.esp32] ?? 0).clamp(
      0.0,
      100.0,
    );
    final lstm = (route.heatSources[RouteHeatSource.lstm] ?? 0).clamp(
      0.0,
      100.0,
    );
    final total = esp + lstm;
    if (total <= 0) return const SizedBox.shrink();
    return ClipRRect(
      borderRadius: BorderRadius.circular(999),
      child: SizedBox(
        height: 6,
        child: Row(
          children: [
            if (esp > 0)
              Expanded(
                flex: (esp * 10).round().clamp(1, 1000),
                child: Container(color: hw.turquoise),
              ),
            if (lstm > 0)
              Expanded(
                flex: (lstm * 10).round().clamp(1, 1000),
                child: Container(color: const Color(0xFF6366F1)),
              ),
          ],
        ),
      ),
    );
  }

  String _duration(double seconds, AppStrings s) {
    final minutes = (seconds / 60).round().clamp(1, 100000);
    if (s.isVi) {
      return minutes < 60
          ? '$minutes phút'
          : '${minutes ~/ 60} giờ ${minutes % 60} phút';
    }
    return minutes < 60 ? '${minutes}m' : '${minutes ~/ 60}h ${minutes % 60}m';
  }

  String _percentage(double? value, {int digits = 0}) =>
      value == null ? '—' : '${value.toStringAsFixed(digits)}%';

  Widget _otherRoutes(
    HeatWatchColors hw,
    AppStrings s,
    List<RainRoute> routes,
  ) => ExpansionTile(
    tilePadding: EdgeInsets.zero,
    title: Text(
      s.otherRoutesLabel(routes.length),
      style: TextStyle(fontWeight: FontWeight.w700, color: hw.blue),
    ),
    children: [
      for (final (index, route) in routes.indexed)
        _routeCard(
          hw,
          s,
          s.isVi ? 'Tuyến khác ${index + 1}' : 'Alternative ${index + 1}',
          route.id,
          route,
          hw.offline,
        ),
    ],
  );

  Widget _segmentDetails(
    HeatWatchColors hw,
    AppStrings s,
    RainRoute route,
  ) => ExpansionTile(
    key: ValueKey('segments-${route.id}'),
    tilePadding: EdgeInsets.zero,
    title: Text(
      s.segmentDetailsTitle,
      style: TextStyle(
        fontSize: 13,
        fontWeight: FontWeight.w700,
        color: hw.ink,
      ),
    ),
    children: [
      for (final (index, segment) in route.segments.indexed)
        ListTile(
          contentPadding: EdgeInsets.zero,
          leading: CircleAvatar(
            radius: 13,
            backgroundColor: routeRiskColor(
              segment.risk,
            ).withValues(alpha: 0.14),
            child: Icon(
              Icons.circle,
              size: 10,
              color: routeRiskColor(segment.risk),
            ),
          ),
          title: Text(
            '${s.isVi ? 'Đoạn' : 'Seg'} ${index + 1} · ${displayTime(segment.passedAt, date: false)} · ${s.routeRiskLabel(segment.risk)}',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: hw.ink,
            ),
          ),
          subtitle: Text(
            [
              '${s.isVi ? 'Nóng bức' : 'Heat'} ${measurement(segment.heatIndex)} · ${s.routeHeatSourceLabel(segment.source)}',
              if (segment.stationName != null)
                '${segment.stationName} · ${s.isVi ? 'Cách điểm đánh giá' : 'Distance'} ${measurement(segment.stationDistanceKm, 'km')}',
              if (segment.measuredAt != null)
                '${s.isVi ? 'Đo lúc' : 'Measured'} ${displayTime(segment.measuredAt, date: false)}',
              if (segment.temperature != null)
                '${s.temperatureLabel} ${measurement(segment.temperature)} · ${s.humidityLabel} ${measurement(segment.humidity, '%')}',
            ].join('\n'),
            style: TextStyle(fontSize: 12, color: hw.muted),
          ),
        ),
    ],
  );
}

/// Mô hình LSTM dự báo 5 giờ tới: giờ khởi hành chỉ chọn trong khoảng này.
const maxDepartureAhead = Duration(hours: 5);

/// Giờ [time] gần nhất kể từ [now] (đã qua hôm nay thì là ngày mai), hoặc
/// null nếu quá 5 giờ tới.
DateTime? departureFromClock(TimeOfDay time, DateTime now) {
  var at = DateTime(now.year, now.month, now.day, time.hour, time.minute);
  if (at.isBefore(now.subtract(const Duration(minutes: 1)))) {
    at = DateTime(now.year, now.month, now.day + 1, time.hour, time.minute);
  }
  if (at.isAfter(now.add(maxDepartureAhead + const Duration(minutes: 1)))) {
    return null;
  }
  return at.isBefore(now) ? now : at;
}

/// Giờ muộn nhất chọn được, dạng HH:MM.
String departureLimitLabel(DateTime now) {
  final limit = now.add(maxDepartureAhead);
  return '${limit.hour.toString().padLeft(2, '0')}:'
      '${limit.minute.toString().padLeft(2, '0')}';
}

/// Đồng hồ chọn giờ khởi hành theo thời gian thực: chỉ các giờ/phút nằm trong
/// cửa sổ dự báo 5 giờ tới mới sáng lên và bấm được; ngoài 5 giờ sẽ tối/mờ.
class _ForecastTimePickerDialog extends StatefulWidget {
  const _ForecastTimePickerDialog({required this.initial});

  final TimeOfDay initial;

  @override
  State<_ForecastTimePickerDialog> createState() =>
      _ForecastTimePickerDialogState();
}

class _ForecastTimePickerDialogState extends State<_ForecastTimePickerDialog> {
  late DateTime _now = DateTime.now();
  late Timer _ticker;
  late int _hour24 = widget.initial.hour;
  late int _minute = widget.initial.minute;
  bool _pickingMinute = false;
  bool _userTouched = false;

  @override
  void initState() {
    super.initState();
    _clampToWindow();
    _ticker = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      setState(() {
        _now = DateTime.now();
        if (!_userTouched) {
          _hour24 = _now.hour;
          _minute = _now.minute;
        } else {
          _clampToWindow();
        }
      });
    });
  }

  @override
  void dispose() {
    _ticker.cancel();
    super.dispose();
  }

  bool get _isPm => _hour24 >= 12;

  void _clampToWindow() {
    final picked = departureFromClock(
      TimeOfDay(hour: _hour24, minute: _minute),
      _now,
    );
    if (picked == null) {
      _hour24 = _now.hour;
      _minute = _now.minute;
    }
  }

  /// Giờ (0..23) có ít nhất một phút nằm trong [now, now + 5h] không.
  bool _hourHasForecast(int hour24) {
    final end = _now.add(maxDepartureAhead);
    for (var m = 0; m < 60; m += 5) {
      final t = departureFromClock(TimeOfDay(hour: hour24, minute: m), _now);
      if (t != null && !t.isAfter(end)) return true;
    }
    return false;
  }

  /// Phút (0..55) của [_hour24] có nằm trong [now, now + 5h] không.
  bool _minuteHasForecast(int minute) =>
      departureFromClock(TimeOfDay(hour: _hour24, minute: minute), _now) !=
      null;

  int _to24Hour(int hour12, bool pm) {
    final h = hour12 % 12;
    return pm ? h + 12 : h;
  }

  /// Tìm giờ 24h (SA hoặc CH) tương ứng với số [hour12] trên mặt đồng hồ nằm
  /// trong cửa sổ dự báo 5 giờ tới, hoặc null nếu ngoài 5 giờ.
  int? _matchingHour24(int hour12) {
    final am = _to24Hour(hour12, false);
    if (_hourHasForecast(am)) return am;
    final pm = _to24Hour(hour12, true);
    if (_hourHasForecast(pm)) return pm;
    return null;
  }

  void _selectHour12(int hour12) {
    final candidate = _matchingHour24(hour12);
    if (candidate == null) return;
    setState(() {
      _userTouched = true;
      _hour24 = candidate;
      if (!_minuteHasForecast(_minute)) {
        for (var m = 0; m < 60; m += 5) {
          if (_minuteHasForecast(m)) {
            _minute = m;
            break;
          }
        }
      }
      _pickingMinute = true;
    });
  }

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final limit = _now.add(maxDepartureAhead);
    final nowLabel =
        '${_now.hour.toString().padLeft(2, '0')}:${_now.minute.toString().padLeft(2, '0')}';
    final limitLabel =
        '${limit.hour.toString().padLeft(2, '0')}:${limit.minute.toString().padLeft(2, '0')}';

    final displayHour12 = _hour24 % 12 == 0 ? 12 : _hour24 % 12;
    final selectedDialValue = _pickingMinute ? _minute : displayHour12;
    final selectedAngle = _pickingMinute
        ? (_minute / 60.0) * 2 * math.pi - math.pi / 2
        : ((displayHour12 % 12) / 12.0) * 2 * math.pi - math.pi / 2;

    final dialBg = isDark ? const Color(0xFF2B2E35) : const Color(0xFFE9EEF5);
    final enabledText = isDark ? Colors.white : const Color(0xFF111827);
    final disabledText = isDark ? Colors.white24 : Colors.black26;

    return AlertDialog(
      titlePadding: const EdgeInsets.fromLTRB(20, 18, 20, 6),
      contentPadding: const EdgeInsets.fromLTRB(20, 4, 20, 12),
      title: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Chọn giờ khởi hành (5 giờ tới)',
            style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 4),
          Text(
            'Hiện tại $nowLabel · Có dự báo: $nowLabel – $limitLabel',
            style: TextStyle(fontSize: 12.5, color: hw.turquoise),
          ),
        ],
      ),
      content: SizedBox(
        width: 280,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                _TimeBox(
                  value: displayHour12.toString().padLeft(2, '0'),
                  active: !_pickingMinute,
                  accent: hw.blue,
                  onTap: () => setState(() => _pickingMinute = false),
                ),
                const Padding(
                  padding: EdgeInsets.symmetric(horizontal: 6),
                  child: Text(
                    ':',
                    style: TextStyle(fontSize: 28, fontWeight: FontWeight.w700),
                  ),
                ),
                _TimeBox(
                  value: _minute.toString().padLeft(2, '0'),
                  active: _pickingMinute,
                  accent: hw.blue,
                  onTap: () => setState(() => _pickingMinute = true),
                ),
                const SizedBox(width: 10),
                Column(
                  children: [
                    _PeriodChip(
                      label: 'SA',
                      selected: !_isPm,
                      enabled: !_isPm,
                      accent: hw.blue,
                    ),
                    const SizedBox(height: 4),
                    _PeriodChip(
                      label: 'CH',
                      selected: _isPm,
                      enabled: _isPm,
                      accent: hw.blue,
                    ),
                  ],
                ),
              ],
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: 244,
              height: 244,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  Container(
                    width: 244,
                    height: 244,
                    decoration: BoxDecoration(
                      color: dialBg,
                      shape: BoxShape.circle,
                    ),
                  ),
                  CustomPaint(
                    size: const Size(244, 244),
                    painter: _DialHandPainter(
                      angle: selectedAngle,
                      color: hw.blue,
                    ),
                  ),
                  for (var i = 0; i < 12; i++)
                    Builder(
                      builder: (context) {
                        final number = _pickingMinute
                            ? i * 5
                            : (i == 0 ? 12 : i);
                        final angle = (i / 12.0) * 2 * math.pi - math.pi / 2;
                        const radius = 92.0;
                        final dx = math.cos(angle) * radius;
                        final dy = math.sin(angle) * radius;
                        final enabled = _pickingMinute
                            ? _minuteHasForecast(number)
                            : _matchingHour24(number) != null;
                        final isSelected = number == selectedDialValue;
                        return Transform.translate(
                          offset: Offset(dx, dy),
                          child: InkWell(
                            borderRadius: BorderRadius.circular(20),
                            onTap: enabled
                                ? () {
                                    if (_pickingMinute) {
                                      setState(() {
                                        _userTouched = true;
                                        _minute = number;
                                      });
                                    } else {
                                      _selectHour12(number);
                                    }
                                  }
                                : null,
                            child: Container(
                              width: 38,
                              height: 38,
                              alignment: Alignment.center,
                              decoration: BoxDecoration(
                                color: isSelected
                                    ? hw.blue
                                    : Colors.transparent,
                                shape: BoxShape.circle,
                              ),
                              child: Text(
                                _pickingMinute
                                    ? number.toString().padLeft(2, '0')
                                    : '$number',
                                style: TextStyle(
                                  fontSize: 15,
                                  fontWeight: enabled
                                      ? FontWeight.w700
                                      : FontWeight.w400,
                                  color: isSelected
                                      ? Colors.white
                                      : (enabled ? enabledText : disabledText),
                                ),
                              ),
                            ),
                          ),
                        );
                      },
                    ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Giờ sáng là giờ có dự báo; giờ mờ là ngoài 5 giờ tới.',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 11.5, color: hw.muted),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Hủy'),
        ),
        FilledButton(
          onPressed: () => Navigator.of(
            context,
          ).pop(TimeOfDay(hour: _hour24, minute: _minute)),
          child: const Text('Chọn'),
        ),
      ],
    );
  }
}

class _TimeBox extends StatelessWidget {
  const _TimeBox({
    required this.value,
    required this.active,
    required this.accent,
    required this.onTap,
  });

  final String value;
  final bool active;
  final Color accent;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
          color: active ? accent.withValues(alpha: 0.2) : Colors.transparent,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: active ? accent : Colors.white24),
        ),
        child: Text(
          value,
          style: TextStyle(
            fontSize: 28,
            fontWeight: FontWeight.w700,
            color: active ? accent : null,
          ),
        ),
      ),
    );
  }
}

class _PeriodChip extends StatelessWidget {
  const _PeriodChip({
    required this.label,
    required this.selected,
    required this.enabled,
    required this.accent,
  });

  final String label;
  final bool selected;
  final bool enabled;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: selected ? accent : Colors.transparent,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: selected
              ? accent
              : (enabled ? Colors.white24 : Colors.white10),
        ),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w700,
          color: selected
              ? Colors.white
              : (enabled ? Colors.white70 : Colors.white24),
        ),
      ),
    );
  }
}

class _DialHandPainter extends CustomPainter {
  _DialHandPainter({required this.angle, required this.color});

  final double angle;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final target = Offset(
      center.dx + math.cos(angle) * 92,
      center.dy + math.sin(angle) * 92,
    );
    final paint = Paint()
      ..color = color
      ..strokeWidth = 2.5
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(center, target, paint);
    canvas.drawCircle(center, 4, Paint()..color = color);
  }

  @override
  bool shouldRepaint(covariant _DialHandPainter oldDelegate) =>
      oldDelegate.angle != angle || oldDelegate.color != color;
}
