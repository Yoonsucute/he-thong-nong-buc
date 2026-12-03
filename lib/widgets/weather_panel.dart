import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../l10n/app_strings.dart';
import '../models/sensor.dart';
import '../models/weather.dart';
import '../services/api_service.dart';
import '../services/auth_controller.dart';
import '../services/user_location_service.dart';
import '../theme/app_theme.dart';
import 'dashboard_widgets.dart';

class WeatherPanel extends StatefulWidget {
  const WeatherPanel({
    super.key,
    required this.api,
    required this.stations,
    required this.onLocate,
    required this.autoRefresh,
    this.onLocationSelected,
    this.onLocationCleared,
  });

  final ApiService api;
  final List<Station> stations;
  final Future<UserPosition?> Function() onLocate;
  final bool autoRefresh;
  final void Function(LatLng point, String label)? onLocationSelected;
  final VoidCallback? onLocationCleared;

  @override
  State<WeatherPanel> createState() => _WeatherPanelState();
}

class _SavedPlace {
  const _SavedPlace({required this.label, required this.point});

  final String label;
  final LatLng point;

  String get shortLabel {
    final parts = label
        .split(',')
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .toList();
    if (parts.length <= 2) return label;
    return '${parts[0]}, ${parts[1]}';
  }

  Map<String, dynamic> toJson() => {
    'label': label,
    'lat': point.latitude,
    'lon': point.longitude,
  };

  factory _SavedPlace.fromJson(Map<String, dynamic> json) => _SavedPlace(
    label: (json['label'] ?? '').toString(),
    point: LatLng(
      (json['lat'] as num).toDouble(),
      (json['lon'] as num).toDouble(),
    ),
  );
}

class _WeatherPanelState extends State<WeatherPanel> {
  static const _city = LatLng(10.78, 106.70);
  static const _recentPlacesKey = 'heatwatch_recent_weather_places_v1';
  Timer? _timer;
  LocalWeather? _data;
  String? _stationId, _loadedKey, _error;
  String? _forecastStationId, _forecastError;
  Forecast? _forecast;
  bool _forecastLoading = false;
  int _forecastRevision = 0;
  Map<String, dynamic>? _env;

  /// Chế độ cảnh báo theo tuổi (bật trong Cài đặt, mặc định tắt).
  bool _ageMode = false;

  /// Tuổi của chính người dùng (từ năm sinh trong tài khoản).
  int? _selfAge;

  /// Xem hộ người khác: người dùng tự nhập tuổi, chỉ xem tạm, không lưu vào tài khoản.
  bool _forOther = false;
  int? _otherAge;
  String? _otherAgeError;
  final _otherAgeCtrl = TextEditingController();

  /// Tuổi gửi lên máy chủ; null = cảnh báo chuẩn.
  int? get _alertAge => _ageMode ? (_otherAge ?? _selfAge) : null;

  void _readAccountAge(AuthController? auth) {
    final user = auth?.currentUser;
    _ageMode = user?.ageAlertsEnabled ?? false;
    _selfAge = user?.age;
    if (!_ageMode) {
      _forOther = false;
      _otherAge = null;
      _otherAgeError = null;
    }
  }

  int _envRevision = 0;
  UserPosition? _user;
  final _searchCtrl = TextEditingController();
  bool _searching = false;
  String? _searchError;
  List<_SavedPlace> _searchResults = const [];
  List<_SavedPlace> _recentPlaces = const [];
  _SavedPlace? _selectedPlace;
  bool _busy = false, _locating = false, _locationFailed = false;
  int _revision = 0;

  Station? get _station {
    if (_selectedPlace != null || _user != null) {
      final target = _selectedPlace?.point ?? _user!.point;
      const dist = Distance();
      Station? nearest;
      double? bestMeters;
      for (final st in widget.stations) {
        final loc = st.location;
        if (loc == null) continue;
        final meters = dist.as(
          LengthUnit.Meter,
          target,
          LatLng(loc.latitude, loc.longitude),
        );
        if (meters <= 3000 && (bestMeters == null || meters < bestMeters)) {
          bestMeters = meters;
          nearest = st;
        }
      }
      return nearest;
    }
    return widget.stations
            .where((station) => station.id == _stationId)
            .firstOrNull ??
        widget.stations.firstOrNull;
  }

  LatLng get _point {
    if (_selectedPlace != null) return _selectedPlace!.point;
    final location = _station?.location;
    return _user?.point ??
        (location == null
            ? _city
            : LatLng(location.latitude, location.longitude));
  }

  String _locationLabel(AppStrings s) {
    if (_selectedPlace != null) return _selectedPlace!.shortLabel;
    if (_user != null) return s.yourArea;
    final station = _station;
    if (station == null || !station.hasLocation) return s.defaultCity;
    final isRawCode = station.name.toUpperCase().startsWith('ESP32');
    if (station.online) {
      return isRawCode
          ? (s.isVi ? 'Khu vực hiện tại' : 'Current area')
          : station.name;
    }
    return s.isVi ? 'Vị trí gần nhất' : 'Last known location';
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // Theo dõi tài khoản: gạt công tắc tuổi/đổi năm sinh -> tải lại cảnh báo.
    final before = _alertAge;
    _readAccountAge(AuthScope.maybeOf(context));
    if (before != _alertAge && _env != null) unawaited(_loadEnvironment());
  }

  @override
  void initState() {
    super.initState();
    _readAccountAge(AuthScope.read(context));
    unawaited(_restoreRecentPlaces());
    unawaited(_load());
    unawaited(_loadForecast());
    unawaited(_loadEnvironment());
    if (widget.autoRefresh) {
      _timer = Timer.periodic(const Duration(minutes: 10), (_) {
        unawaited(_load(force: true));
        unawaited(_loadForecast(force: true));
        unawaited(_loadEnvironment());
      });
    }
  }

  /// Địa điểm gần đây lưu riêng theo từng tài khoản (trong MySQL qua máy chủ).
  /// Không có tài khoản (chế độ chạy thử) thì lưu tạm trên máy.
  Future<void> _restoreRecentPlaces() async {
    final auth = AuthScope.read(context);
    List<dynamic>? decoded;
    if (auth?.currentUser != null) {
      decoded = auth!.currentUser!.recentPlaces;
    } else {
      try {
        final prefs = await SharedPreferences.getInstance();
        final raw = prefs.getString(_recentPlacesKey);
        if (raw != null && raw.isNotEmpty) {
          final value = jsonDecode(raw);
          if (value is List) decoded = value;
        }
      } catch (_) {}
    }
    if (decoded == null) return;
    final items = <_SavedPlace>[];
    for (final entry in decoded) {
      if (entry is Map) {
        try {
          final place = _SavedPlace.fromJson(Map<String, dynamic>.from(entry));
          if (place.label.isNotEmpty) items.add(place);
        } catch (_) {}
      }
    }
    if (mounted && items.isNotEmpty) {
      setState(() => _recentPlaces = items.take(5).toList());
    }
  }

  Future<void> _saveRecentPlaces(List<_SavedPlace> places) async {
    final encoded = places.map((p) => p.toJson()).toList();
    final auth = AuthScope.read(context);
    if (auth?.currentUser != null) {
      await auth!.saveRecentPlaces(encoded);
      return;
    }
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_recentPlacesKey, jsonEncode(encoded));
    } catch (_) {}
  }

  Future<void> _searchAddress(AppStrings s) async {
    final query = _searchCtrl.text.trim();
    if (query.length < 3) {
      setState(() {
        _searchError = s.isVi
            ? 'Nhập địa chỉ ít nhất 3 ký tự rồi bấm Tìm.'
            : 'Enter at least 3 characters to search.';
        _searchResults = const [];
      });
      return;
    }
    setState(() {
      _searching = true;
      _searchError = null;
      _searchResults = const [];
    });
    try {
      final raw = await widget.api.geocode(query);
      if (!mounted) return;
      final matches = <_SavedPlace>[];
      for (final row in raw) {
        final label = (row['label'] ?? '').toString().trim();
        final pt = row['point'];
        if (label.isNotEmpty && pt is List && pt.length >= 2) {
          matches.add(
            _SavedPlace(
              label: label,
              point: LatLng(
                (pt[0] as num).toDouble(),
                (pt[1] as num).toDouble(),
              ),
            ),
          );
        }
      }
      if (matches.isEmpty) {
        setState(() {
          _searching = false;
          _searchError = s.isVi
              ? 'Không tìm thấy địa chỉ phù hợp.'
              : 'No matching address found.';
        });
        return;
      }
      if (matches.length == 1) {
        setState(() => _searching = false);
        _selectPlace(matches.first);
        return;
      }
      setState(() {
        _searching = false;
        _searchResults = matches;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _searching = false;
        _searchError = '$error';
      });
    }
  }

  void _selectPlace(_SavedPlace place) {
    final updated = [
      place,
      ..._recentPlaces.where(
        (p) => p.label.toLowerCase() != place.label.toLowerCase(),
      ),
    ].take(5).toList();
    setState(() {
      _selectedPlace = place;
      _user = null;
      _searchResults = const [];
      _searchError = null;
      _recentPlaces = updated;
    });
    unawaited(_saveRecentPlaces(updated));
    widget.onLocationSelected?.call(place.point, place.shortLabel);
    unawaited(_load(force: true));
    unawaited(_loadForecast(force: true));
    unawaited(_loadEnvironment());
  }

  void _removeRecentPlace(_SavedPlace place) {
    final wasSelected =
        _selectedPlace?.label.toLowerCase() == place.label.toLowerCase();
    final updated = _recentPlaces
        .where((p) => p.label.toLowerCase() != place.label.toLowerCase())
        .toList();
    setState(() {
      _recentPlaces = updated;
      if (wasSelected) {
        _selectedPlace = null;
        _searchCtrl.clear();
        _searchResults = const [];
        _searchError = null;
      }
    });
    unawaited(_saveRecentPlaces(updated));
    if (wasSelected) {
      widget.onLocationCleared?.call();
      unawaited(_load(force: true));
      unawaited(_loadForecast(force: true));
      unawaited(_loadEnvironment());
    }
  }

  @override
  void didUpdateWidget(covariant WeatherPanel oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.stations != oldWidget.stations) {
      unawaited(_load());
      unawaited(_loadForecast());
      unawaited(_loadEnvironment());
    }
  }

  Future<void> _loadEnvironment() async {
    final revision = ++_envRevision;
    try {
      final env = await widget.api.environment(
        _point,
        age: _alertAge,
        heatIndex: _station?.latest?.heatIndex,
      );
      if (mounted && revision == _envRevision) {
        setState(() => _env = env);
      }
    } catch (_) {
      // Giữ im lặng nếu backend hoặc mạng chưa hỗ trợ /api/environment.
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _searchCtrl.dispose();
    _otherAgeCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadForecast({bool force = false}) async {
    final id = _station?.id;
    if (id == _forecastStationId && (!force || _forecastLoading)) return;
    final revision = ++_forecastRevision;
    setState(() {
      _forecastStationId = id;
      _forecastLoading = id != null;
      _forecastError = null;
      _forecast = null;
    });
    if (id == null) return;
    try {
      final forecast = await widget.api.forecast(id);
      if (mounted && revision == _forecastRevision) {
        setState(() {
          _forecast = forecast;
          _forecastLoading = false;
        });
      }
    } catch (error) {
      if (mounted && revision == _forecastRevision) {
        setState(() {
          _forecastError = '$error';
          _forecastLoading = false;
        });
      }
    }
  }

  Future<void> _load({bool force = false}) async {
    final point = _point;
    final key =
        '${point.latitude.toStringAsFixed(2)},${point.longitude.toStringAsFixed(2)}';
    final same = key == _loadedKey;
    if (same && (!force || _busy)) return;
    final revision = ++_revision;
    setState(() {
      if (!same) _data = null;
      _loadedKey = key;
      _busy = true;
      _error = null;
    });
    try {
      final data = await widget.api.weather(point);
      if (mounted && revision == _revision) setState(() => _data = data);
    } catch (error) {
      if (mounted && revision == _revision) setState(() => _error = '$error');
    } finally {
      if (mounted && revision == _revision) setState(() => _busy = false);
    }
  }

  Future<void> _useLocation() async {
    setState(() {
      _locating = true;
      _locationFailed = false;
    });
    final position = await widget.onLocate();
    if (!mounted) return;
    setState(() {
      _user = position;
      _selectedPlace = null;
      _searchCtrl.clear();
      _searchResults = const [];
      _searchError = null;
      _locating = false;
      _locationFailed = position == null;
    });
    widget.onLocationCleared?.call();
    await _load(force: true);
    unawaited(_loadForecast(force: true));
    unawaited(_loadEnvironment());
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    final data = _data;
    final espReading = _station?.latest;
    final locationLabel = _locationLabel(s);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Hàng tiêu đề "Thời tiết khu vực" cùng hàng với ô tìm kiếm địa chỉ
        LayoutBuilder(
          builder: (context, constraints) {
            final titleWidget = Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  s.headingForTab(0),
                  style: Theme.of(
                    context,
                  ).textTheme.headlineMedium?.copyWith(fontSize: 26),
                ),
                const SizedBox(height: 4),
                Text(
                  espReading != null
                      ? (s.isVi
                            ? 'Số đo trực tiếp từ ESP32 · Mưa & môi trường từ Open-Meteo'
                            : 'Live ESP32 sensor · Rain & environment from Open-Meteo')
                      : s.weatherHeader,
                  style: TextStyle(fontSize: 13, color: hw.muted),
                ),
              ],
            );

            final searchBar = Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _searchCtrl,
                    textInputAction: TextInputAction.search,
                    onSubmitted: (_) => _searchAddress(s),
                    decoration: InputDecoration(
                      hintText: s.isVi
                          ? 'Nhập địa chỉ cần xem thời tiết...'
                          : 'Search address for weather...',
                      prefixIcon: const Icon(Icons.search, size: 20),
                      isDense: true,
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 11,
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  height: 44,
                  child: FilledButton(
                    onPressed: _searching ? null : () => _searchAddress(s),
                    child: _searching
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: Colors.white,
                            ),
                          )
                        : Text(s.isVi ? 'Tìm' : 'Search'),
                  ),
                ),
              ],
            );

            if (constraints.maxWidth >= 680) {
              return Row(
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  Expanded(flex: 5, child: titleWidget),
                  const SizedBox(width: 16),
                  Expanded(flex: 6, child: searchBar),
                ],
              );
            }
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [titleWidget, const SizedBox(height: 12), searchBar],
            );
          },
        ),
        if (_searchError != null) ...[
          const SizedBox(height: 8),
          Text(
            _searchError!,
            style: const TextStyle(
              color: Color(0xFFDC2626),
              fontSize: 12.5,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
        if (_searchResults.isNotEmpty) ...[
          const SizedBox(height: 8),
          Container(
            decoration: elevatedCardDecoration(hw, radius: 14),
            child: Column(
              children: [
                for (int i = 0; i < _searchResults.length; i++) ...[
                  if (i > 0) Divider(height: 1, color: hw.cardBorder),
                  ListTile(
                    dense: true,
                    leading: Icon(
                      Icons.location_on_outlined,
                      size: 18,
                      color: hw.blue,
                    ),
                    title: Text(
                      _searchResults[i].label,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(fontSize: 12.5, color: hw.ink),
                    ),
                    onTap: () => _selectPlace(_searchResults[i]),
                  ),
                ],
              ],
            ),
          ),
        ],
        if (_recentPlaces.isNotEmpty) ...[
          const SizedBox(height: 10),
          Row(
            children: [
              Icon(Icons.history_rounded, size: 15, color: hw.muted),
              const SizedBox(width: 6),
              Text(
                s.isVi ? 'Vị trí gần nhất:' : 'Recent locations:',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: hw.muted,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              for (final place in _recentPlaces)
                InputChip(
                  avatar: Icon(
                    Icons.place_outlined,
                    size: 15,
                    color: _selectedPlace?.label == place.label
                        ? Colors.white
                        : hw.blue,
                  ),
                  label: Text(
                    place.shortLabel,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: _selectedPlace?.label == place.label
                          ? Colors.white
                          : hw.ink,
                    ),
                  ),
                  selected: _selectedPlace?.label == place.label,
                  selectedColor: hw.blue,
                  onPressed: () => _selectPlace(place),
                  onDeleted: () => _removeRecentPlace(place),
                ),
            ],
          ),
        ],
        const SizedBox(height: 10),
        Text(
          _locationFailed ? s.weatherLocationFailed : s.weatherLocationHelp,
          style: TextStyle(fontSize: 12, color: hw.muted),
        ),
        const SizedBox(height: 10),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            FilledButton.tonalIcon(
              onPressed: _locating
                  ? null
                  : _user == null
                  ? _useLocation
                  : () {
                      setState(() => _user = null);
                      unawaited(_load());
                    },
              icon: Icon(
                _user == null ? Icons.my_location : Icons.sensors,
                size: 18,
              ),
              label: Text(
                _locating
                    ? s.locatingLabel
                    : _user == null
                    ? s.useMyLocation
                    : s.useStationWeather,
              ),
            ),
            OutlinedButton.icon(
              onPressed: _busy
                  ? null
                  : () {
                      unawaited(_load(force: true));
                      unawaited(_loadForecast(force: true));
                    },
              icon: const Icon(Icons.refresh, size: 18),
              label: Text(s.refreshWeather),
            ),
          ],
        ),
        const SizedBox(height: 12),
        if (_busy)
          const Padding(
            padding: EdgeInsets.only(bottom: 10),
            child: LinearProgressIndicator(minHeight: 3),
          ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: MessageCard(
              title: s.weatherLoadErrorTitle(locationLabel),
              message:
                  '$_error${data == null ? '' : ' ${s.cachedWeatherNotice}'}',
              onRetry: () => _load(force: true),
            ),
          ),
        if (data == null && espReading == null)
          _forecastCard(context, hw, s)
        else
          LayoutBuilder(
            builder: (context, constraints) {
              final current = _current(
                hw,
                s,
                data?.current,
                espReading,
                locationLabel,
              );
              final hourly = _forecastCard(context, hw, s);
              if (constraints.maxWidth < 680) {
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [current, const SizedBox(height: 14), hourly],
                );
              }
              return Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: current),
                  const SizedBox(width: 14),
                  Expanded(flex: 2, child: hourly),
                ],
              );
            },
          ),
        if (_env != null) ...[
          const SizedBox(height: 14),
          _environmentAdvisoryCard(context, hw, s),
        ],
      ],
    );
  }

  Widget _current(
    HeatWatchColors hw,
    AppStrings s,
    CurrentWeather? current,
    Reading? espReading,
    String locationLabel,
  ) {
    final temp = espReading?.temperature ?? current?.temperature;
    final humidity = espReading?.humidity ?? current?.humidity;
    final heatIndex = espReading?.heatIndex;
    final iconCode = current?.icon ?? '';
    final description = current?.description.isNotEmpty == true
        ? current!.description
        : '';
    final updatedText = espReading != null
        ? (s.isVi
              ? 'Cập nhật lúc ${displayTime(espReading.createdAt, date: false)}'
              : 'Updated ${displayTime(espReading.createdAt, date: false)}')
        : s.weatherUpdatedAt(current?.time ?? '—');

    return Container(
      padding: const EdgeInsets.all(22),
      decoration: skyPanelDecoration(hw),
      child: DefaultTextStyle.merge(
        style: const TextStyle(color: Colors.white),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        s.currentLabel.toUpperCase(),
                        style: const TextStyle(
                          color: Color(0xFFCDE5FF),
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          letterSpacing: 1,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        locationLabel,
                        style: const TextStyle(
                          fontSize: 19,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ],
                  ),
                ),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Icon(
                    espReading != null && current == null
                        ? Icons.sensors
                        : _weatherIcon(iconCode),
                    size: 32,
                    color: const Color(0xFFFDE68A),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              measurement(temp),
              style: const TextStyle(
                fontSize: 48,
                fontWeight: FontWeight.w700,
                letterSpacing: -1.5,
                fontFeatures: [FontFeature.tabularFigures()],
              ),
            ),
            Text(
              description,
              style: const TextStyle(fontSize: 14, color: Color(0xFFEAF4FF)),
            ),
            const SizedBox(height: 16),
            Wrap(
              spacing: 10,
              runSpacing: 10,
              children: [
                _weatherMetric(s.humidityLabel, measurement(humidity, '%')),
                if (heatIndex != null)
                  _weatherMetric(s.heatIndexLabel, measurement(heatIndex)),
                if (current != null)
                  _weatherMetric(
                    current.rainUntil == null
                        ? s.rainChance
                        : s.rainChanceUntil(current.rainUntil!),
                    current.rainProbability == null
                        ? '—'
                        : '${current.rainProbability!.round()}%',
                  ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              updatedText,
              style: const TextStyle(fontSize: 11, color: Color(0xFFCDE5FF)),
            ),
          ],
        ),
      ),
    );
  }

  Widget _weatherMetric(String label, String value) => DecoratedBox(
    decoration: BoxDecoration(
      color: const Color(0x26FFFFFF),
      borderRadius: BorderRadius.circular(14),
      border: Border.all(color: const Color(0x2EFFFFFF)),
    ),
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: const TextStyle(fontSize: 11, color: Color(0xFFDCEBFF)),
          ),
          const SizedBox(height: 3),
          Text(
            value,
            style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16),
          ),
        ],
      ),
    ),
  );

  Widget _forecastCard(BuildContext context, HeatWatchColors hw, AppStrings s) {
    final useLstm = _station != null && _forecast != null;
    final openMeteoHours = (_data?.hourly ?? const <CurrentWeather>[])
        .map((item) {
          final hi =
              computeHeatIndex(item.temperature, item.humidity) ??
              item.temperature;
          return hi == null ? null : (time: item.time, value: hi);
        })
        .whereType<({String time, double value})>()
        .take(5)
        .toList();
    final useOpenMeteoFallback = !useLstm && openMeteoHours.isNotEmpty;

    return Container(
      decoration: elevatedCardDecoration(hw),
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      s.forecastCardTitle,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ],
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 5,
                ),
                decoration: BoxDecoration(
                  color: (useOpenMeteoFallback ? hw.blue : hw.turquoise)
                      .withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(999),
                ),
                child: Text(
                  useOpenMeteoFallback ? 'Open-Meteo' : 'LSTM',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w800,
                    color: useOpenMeteoFallback ? hw.blue : hw.turquoise,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (_forecastLoading && !useOpenMeteoFallback)
            Text(s.loadingForecast, style: TextStyle(color: hw.muted))
          else if (useOpenMeteoFallback)
            Row(
              children: [
                for (final (index, item) in openMeteoHours.indexed)
                  () {
                    final color = adaptiveLevelColor(
                      context,
                      warningLevel(item.value),
                    );
                    return Expanded(
                      child: Container(
                        margin: EdgeInsets.only(
                          right: index == openMeteoHours.length - 1 ? 0 : 6,
                        ),
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 11,
                        ),
                        decoration: BoxDecoration(
                          color: color.withValues(alpha: 0.10),
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(
                            color: color.withValues(alpha: 0.30),
                          ),
                        ),
                        child: Column(
                          children: [
                            Text(
                              item.time,
                              style: TextStyle(
                                fontSize: 11.5,
                                fontWeight: FontWeight.w700,
                                color: hw.muted,
                              ),
                            ),
                            const SizedBox(height: 6),
                            FittedBox(
                              fit: BoxFit.scaleDown,
                              child: Text(
                                '${item.value.toStringAsFixed(1)}°',
                                style: TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w800,
                                  color: color,
                                ),
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              '+${index + 1}h',
                              style: TextStyle(
                                fontSize: 10.5,
                                fontWeight: FontWeight.w600,
                                color: hw.muted,
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  }(),
              ],
            )
          else if (_forecastError != null)
            Text(
              '${s.forecastUnavailableTitle}. $_forecastError',
              style: TextStyle(color: hw.muted),
            )
          else if (_forecast case final forecast?)
            Row(
              children: [
                for (final (index, value) in forecast.values.indexed)
                  () {
                    final color = adaptiveLevelColor(
                      context,
                      warningLevel(value),
                    );
                    return Expanded(
                      child: Container(
                        margin: EdgeInsets.only(
                          right: index == forecast.values.length - 1 ? 0 : 6,
                        ),
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 11,
                        ),
                        decoration: BoxDecoration(
                          color: hw.subtleSurface,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(
                            color: color.withValues(alpha: 0.35),
                          ),
                        ),
                        child: Column(
                          children: [
                            Text(
                              index < forecast.times.length &&
                                      forecast.times[index] != null
                                  ? displayTime(
                                      forecast.times[index],
                                      date: false,
                                    )
                                  : '+${index + 1}h',
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: hw.muted,
                              ),
                            ),
                            const SizedBox(height: 5),
                            FittedBox(
                              fit: BoxFit.scaleDown,
                              child: Text(
                                '${value.toStringAsFixed(1)}°',
                                style: TextStyle(
                                  color: color,
                                  fontWeight: FontWeight.w800,
                                  fontSize: 15,
                                  fontFeatures: const [
                                    FontFeature.tabularFigures(),
                                  ],
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  }(),
              ],
            )
          else
            Text(s.noStationForForecast, style: TextStyle(color: hw.muted)),
        ],
      ),
    );
  }

  static String _groupForAge(int age, bool isVi) {
    if (age < 18) return isVi ? 'dưới 18' : 'under 18';
    if (age <= 35) return '18–35';
    if (age <= 50) return '36–50';
    if (age <= 60) return '51–60';
    return isVi ? 'trên 60' : 'over 60';
  }

  void _selectForMe() {
    if (!_forOther) return;
    setState(() {
      _forOther = false;
      _otherAge = null;
      _otherAgeError = null;
    });
    unawaited(_loadEnvironment());
  }

  void _applyOtherAge(AppStrings s) {
    final age = int.tryParse(_otherAgeCtrl.text.trim());
    if (age == null || age < 1 || age > 120) {
      setState(
        () => _otherAgeError = s.isVi
            ? 'Nhập tuổi hợp lệ từ 1 đến 120.'
            : 'Enter a valid age (1–120).',
      );
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() {
      _otherAgeError = null;
      _otherAge = age;
    });
    unawaited(_loadEnvironment());
  }

  Widget _ageModeTab(
    HeatWatchColors hw, {
    required String label,
    required IconData icon,
    required bool selected,
    required VoidCallback onTap,
  }) => Expanded(
    child: InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(vertical: 9, horizontal: 6),
        decoration: BoxDecoration(
          gradient: selected
              ? LinearGradient(colors: [hw.blue, hw.turquoise])
              : null,
          borderRadius: BorderRadius.circular(10),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 15, color: selected ? Colors.white : hw.ink),
            const SizedBox(width: 5),
            Flexible(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: selected ? Colors.white : hw.ink,
                ),
              ),
            ),
          ],
        ),
      ),
    ),
  );

  /// Khu vực chọn đối tượng cảnh báo trong khung "Môi trường & Cảnh báo cá nhân hóa".
  Widget _ageTargetSection(
    HeatWatchColors hw,
    AppStrings s,
    Map<String, dynamic> thresholds,
  ) {
    final String status;
    if (_forOther) {
      status = _otherAge == null
          ? (s.isVi
                ? 'Nhập tuổi người cần xem rồi bấm Xem.'
                : 'Enter their age, then tap View.')
          : (s.isVi
                ? 'Đang cảnh báo cho người $_otherAge tuổi (nhóm ${_groupForAge(_otherAge!, true)})'
                : 'Alerts for a $_otherAge-year-old (${_groupForAge(_otherAge!, false)})');
    } else if (_selfAge == null) {
      status = s.isVi
          ? 'Chưa có năm sinh: thêm trong Cài đặt › Sửa hồ sơ (đang dùng cảnh báo chuẩn).'
          : 'No birth year yet: add it in Settings › Edit (standard alerts).';
    } else {
      status = s.isVi
          ? 'Đang cảnh báo cho bạn: $_selfAge tuổi (nhóm ${_groupForAge(_selfAge!, true)})'
          : 'Alerts for you: $_selfAge (${_groupForAge(_selfAge!, false)})';
    }
    final showLimits =
        _alertAge != null &&
        !(_forOther && _otherAge == null) &&
        thresholds['caution'] is num &&
        thresholds['danger'] is num;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          s.isVi ? 'CẢNH BÁO CHO AI?' : 'ALERTS FOR',
          style: TextStyle(
            fontSize: 10.5,
            fontWeight: FontWeight.w800,
            letterSpacing: 0.8,
            color: hw.muted,
          ),
        ),
        const SizedBox(height: 8),
        Container(
          padding: const EdgeInsets.all(4),
          decoration: BoxDecoration(
            color: hw.subtleSurface,
            borderRadius: BorderRadius.circular(13),
            border: Border.all(color: hw.cardBorder),
          ),
          child: Row(
            children: [
              _ageModeTab(
                hw,
                label: s.isVi ? 'Cho tôi' : 'For me',
                icon: Icons.person_rounded,
                selected: !_forOther,
                onTap: _selectForMe,
              ),
              _ageModeTab(
                hw,
                label: s.isVi ? 'Xem hộ người khác' : 'Someone else',
                icon: Icons.family_restroom_rounded,
                selected: _forOther,
                onTap: () => setState(() => _forOther = true),
              ),
            ],
          ),
        ),
        if (_forOther) ...[
          const SizedBox(height: 10),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: TextField(
                  controller: _otherAgeCtrl,
                  keyboardType: TextInputType.number,
                  maxLength: 3,
                  textInputAction: TextInputAction.done,
                  onSubmitted: (_) => _applyOtherAge(s),
                  decoration: InputDecoration(
                    isDense: true,
                    counterText: '',
                    labelText: s.isVi ? 'Nhập tuổi' : 'Age',
                    hintText: s.isVi ? 'vd: 70' : 'e.g. 70',
                    prefixIcon: const Icon(Icons.cake_outlined, size: 20),
                    errorText: _otherAgeError,
                  ),
                ),
              ),
              const SizedBox(width: 8),
              SizedBox(
                height: 48,
                child: FilledButton(
                  onPressed: () => _applyOtherAge(s),
                  child: Text(s.isVi ? 'Xem' : 'View'),
                ),
              ),
            ],
          ),
        ],
        const SizedBox(height: 8),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Text(
                status,
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w700,
                  color: hw.muted,
                ),
              ),
            ),
            if (showLimits) ...[
              const SizedBox(width: 8),
              Text(
                s.isVi
                    ? 'Ngưỡng: ${(thresholds['caution'] as num).toStringAsFixed(1)}° / ${(thresholds['danger'] as num).toStringAsFixed(0)}°C'
                    : 'Limits: ${(thresholds['caution'] as num).toStringAsFixed(1)}° / ${(thresholds['danger'] as num).toStringAsFixed(0)}°C',
                style: TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.w600,
                  color: hw.muted,
                ),
              ),
            ],
          ],
        ),
      ],
    );
  }

  Widget _environmentAdvisoryCard(
    BuildContext context,
    HeatWatchColors hw,
    AppStrings s,
  ) {
    final env = _env!;
    final uv = env['uv_index'];
    final uvMap = env['uv'] is Map
        ? Map<String, dynamic>.from(env['uv'] as Map)
        : const <String, dynamic>{};
    final uvLevel = uvMap['level']?.toString() ?? 'unknown';
    final uvLabel = uvMap['label']?.toString() ?? '—';

    final pm25 = env['pm2_5'];
    final airMap = env['air_quality'] is Map
        ? Map<String, dynamic>.from(env['air_quality'] as Map)
        : const <String, dynamic>{};
    final airLevel = airMap['level']?.toString() ?? 'unknown';
    final airLabel = airMap['label']?.toString() ?? '—';

    final rainMm = env['rain_mm'];
    final rainProb = env['rain_probability'];
    final isRainingNow =
        (rainMm is num && rainMm > 0.1) || env['is_raining'] == true;
    final rainBadgeText = isRainingNow
        ? (s.isVi ? 'Đang mưa tại chỗ' : 'Raining now')
        : (s.isVi
              ? (rainProb is num
                    ? 'Xác suất ${rainProb.round()}%'
                    : 'Trời khô ráo')
              : (rainProb is num ? 'Chance ${rainProb.round()}%' : 'Dry'));

    final advisory = env['advisory'] is Map
        ? Map<String, dynamic>.from(env['advisory'] as Map)
        : const <String, dynamic>{};
    final overallLevel = advisory['overall_level']?.toString() ?? 'normal';
    final thresholds = advisory['heat_thresholds'] is Map
        ? Map<String, dynamic>.from(advisory['heat_thresholds'] as Map)
        : const <String, dynamic>{};
    final recs = (advisory['recommendations'] is List)
        ? (advisory['recommendations'] as List).map((e) => '$e').toList()
        : const <String>[];

    Color levelColor(String level) => switch (level) {
      'low' || 'good' || 'normal' => const Color(0xFF16A34A),
      'moderate' || 'caution' => const Color(0xFFD97706),
      'high' || 'sensitive' => const Color(0xFFEA580C),
      'very_high' ||
      'extreme' ||
      'unhealthy' ||
      'hazardous' ||
      'danger' => const Color(0xFFDC2626),
      _ => hw.muted,
    };

    final overallColor = levelColor(overallLevel);
    final overallText = switch (overallLevel) {
      'danger' => s.isVi ? 'Nguy hiểm' : 'Danger',
      'caution' => s.isVi ? 'Cảnh báo' : 'Caution',
      _ => s.isVi ? 'Ổn định' : 'Safe',
    };

    final uvTile = _envStatusTile(
      hw,
      icon: Icons.wb_sunny_rounded,
      title: 'CHỈ SỐ UV',
      value: uv == null ? '—' : (uv as num).toStringAsFixed(1),
      badge: uvLabel,
      accent: levelColor(uvLevel),
    );
    final pmTile = _envStatusTile(
      hw,
      icon: Icons.air_rounded,
      title: 'BỤI MỊN PM2.5',
      value: pm25 == null ? '—' : '${(pm25 as num).toStringAsFixed(1)} µg/m³',
      badge: airLabel,
      accent: levelColor(airLevel),
    );
    final rainTile = _envStatusTile(
      hw,
      icon: isRainingNow ? Icons.umbrella_rounded : Icons.water_drop_rounded,
      title: s.isVi ? 'MƯA TẠI CHỖ' : 'LOCAL RAIN',
      value: isRainingNow
          ? (s.isVi ? 'Có mưa' : 'Raining')
          : (s.isVi ? 'Không mưa' : 'No rain'),
      badge: rainBadgeText,
      accent: isRainingNow ? hw.blue : const Color(0xFF16A34A),
    );

    return Container(
      decoration: elevatedCardDecoration(hw, radius: 22),
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header gọn gàng + Badge trạng thái tổng hợp
          Row(
            children: [
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: overallColor.withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(11),
                ),
                child: Icon(
                  Icons.shield_outlined,
                  size: 20,
                  color: overallColor,
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      s.isVi
                          ? 'Môi trường & Cảnh báo cá nhân hóa'
                          : 'Environment & Personal Advisory',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 2),
                    Text(
                      s.isVi
                          ? 'Chỉ số UV, bụi mịn PM2.5 và mưa tại khu vực'
                          : 'Local UV index, PM2.5 dust and rain status',
                      style: TextStyle(fontSize: 12, color: hw.muted),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 5,
                ),
                decoration: BoxDecoration(
                  color: overallColor.withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(999),
                  border: Border.all(
                    color: overallColor.withValues(alpha: 0.35),
                  ),
                ),
                child: Text(
                  overallText,
                  style: TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w800,
                    color: overallColor,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          // Lưới 3 ô đều nhau (responsive: 3 cột rộng hoặc 2+1 trên điện thoại)
          LayoutBuilder(
            builder: (context, constraints) {
              if (constraints.maxWidth >= 460) {
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(child: uvTile),
                    const SizedBox(width: 10),
                    Expanded(child: pmTile),
                    const SizedBox(width: 10),
                    Expanded(child: rainTile),
                  ],
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(child: uvTile),
                      const SizedBox(width: 10),
                      Expanded(child: pmTile),
                    ],
                  ),
                  const SizedBox(height: 10),
                  rainTile,
                ],
              );
            },
          ),
          const SizedBox(height: 16),
          // Chỉ hiện khi người dùng đã bật "Cảnh báo theo độ tuổi" trong Cài đặt.
          if (_ageMode) _ageTargetSection(hw, s, thresholds),
          // Khung khuyến nghị sức khỏe sạch đẹp
          if (recs.isNotEmpty) ...[
            const SizedBox(height: 12),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: overallColor.withValues(alpha: 0.06),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: overallColor.withValues(alpha: 0.22)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  for (int i = 0; i < recs.length; i++)
                    Padding(
                      padding: EdgeInsets.only(
                        bottom: i == recs.length - 1 ? 0 : 7,
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Padding(
                            padding: const EdgeInsets.only(top: 5),
                            child: Container(
                              width: 6,
                              height: 6,
                              decoration: BoxDecoration(
                                color: overallColor,
                                shape: BoxShape.circle,
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              recs[i],
                              style: TextStyle(
                                fontSize: 12.5,
                                color: hw.ink,
                                height: 1.38,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _envStatusTile(
    HeatWatchColors hw, {
    required IconData icon,
    required String title,
    required String value,
    required String badge,
    required Color accent,
  }) => Container(
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(
      color: accent.withValues(alpha: 0.07),
      borderRadius: BorderRadius.circular(16),
      border: Border.all(color: accent.withValues(alpha: 0.30)),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Container(
              width: 26,
              height: 26,
              decoration: BoxDecoration(
                color: accent.withValues(alpha: 0.16),
                borderRadius: BorderRadius.circular(8),
              ),
              child: Icon(icon, size: 15, color: accent),
            ),
            const SizedBox(width: 7),
            Expanded(
              child: Text(
                title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 10.5,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.5,
                  color: hw.muted,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        Text(
          value,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: TextStyle(
            fontSize: 17,
            fontWeight: FontWeight.w800,
            color: hw.ink,
          ),
        ),
        const SizedBox(height: 6),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          decoration: BoxDecoration(
            color: accent.withValues(alpha: 0.15),
            borderRadius: BorderRadius.circular(999),
          ),
          child: Text(
            badge,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: 10.5,
              fontWeight: FontWeight.w700,
              color: accent,
            ),
          ),
        ),
      ],
    ),
  );

  IconData _weatherIcon(String icon) => switch (icon) {
    'clear' => Icons.wb_sunny_outlined,
    'night' => Icons.nightlight_outlined,
    'partly-cloudy' => Icons.wb_cloudy_outlined,
    'partly-cloudy-night' => Icons.nights_stay_outlined,
    'cloudy' => Icons.cloud_outlined,
    'fog' => Icons.foggy,
    'rain' => Icons.water_drop_outlined,
    'storm' => Icons.thunderstorm_outlined,
    'snow' => Icons.ac_unit,
    _ => Icons.help_outline,
  };
}
