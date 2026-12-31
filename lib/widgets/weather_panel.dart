import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../l10n/app_strings.dart';
import '../models/sensor.dart';
import '../models/weather.dart';
import '../services/api_service.dart';
import '../services/user_location_service.dart';
import '../theme/app_theme.dart';
import 'dashboard_widgets.dart';

/// Bán kính lấy số đo trạm cho một vị trí; khớp SENSOR_RADIUS_KM (3 km) của
/// backend/weather.py.
const kWeatherStationRadiusMeters = 3000;

class WeatherPanel extends StatefulWidget {
  const WeatherPanel({
    super.key,
    required this.api,
    required this.stations,
    required this.onLocate,
    required this.autoRefresh,
    this.onLocationSelected,
    this.onLocationCleared,
    this.nowProvider,
  });

  final ApiService api;
  final List<Station> stations;
  final Future<UserPosition?> Function() onLocate;
  final bool autoRefresh;
  final void Function(LatLng point, String label)? onLocationSelected;
  final VoidCallback? onLocationCleared;
  final DateTime Function()? nowProvider;

  @override
  State<WeatherPanel> createState() => WeatherPanelState();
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

class WeatherPanelState extends State<WeatherPanel> {
  static const _city = LatLng(10.78, 106.70);
  static const _recentPlacesKey = 'heatwatch_recent_weather_places_v1';
  Timer? _timer;
  Timer? _clockTimer;
  String _clockHourKey = '';
  int _selectedForecastIndex = 0;
  LocalWeather? _data;
  String? _stationId, _loadedKey, _error;
  String? _forecastStationId, _forecastError, _forecastErrorCode;
  Forecast? _forecast;
  bool _forecastLoading = false;
  int _forecastRevision = 0;
  Map<String, dynamic>? _env;

  int _envRevision = 0;
  String? _envKey;
  UserPosition? _user;
  final _searchCtrl = TextEditingController();
  bool _searching = false;
  String? _searchError;
  List<_SavedPlace> _searchResults = const [];
  List<_SavedPlace> _recentPlaces = const [];
  _SavedPlace? _selectedPlace;
  bool _busy = false, _locating = false, _locationFailed = false;
  String? _errorCode;
  int _revision = 0;

  Station? get _station {
    if (_selectedPlace != null || _user != null) {
      final target = _selectedPlace?.point ?? _user!.point;
      const dist = Distance();
      Station? nearest;
      double? bestMeters;
      // Trạm thật trong bán kính luôn được chọn trước trạm mô phỏng (giống
      // /api/weather của máy chủ).
      for (final st in widget.stations) {
        final loc = st.location;
        if (loc == null) continue;
        final meters = dist.as(
          LengthUnit.Meter,
          target,
          LatLng(loc.latitude, loc.longitude),
        );
        final better =
            nearest == null ||
            (nearest.isVirtual && !st.isVirtual) ||
            (nearest.isVirtual == st.isVirtual && meters < bestMeters!);
        if (meters <= kWeatherStationRadiusMeters && better) {
          bestMeters = meters;
          nearest = st;
        }
      }
      return nearest;
    }
    // Mặc định là trạm IoT thật; trạm mô phỏng chỉ khi chưa có trạm thật.
    return widget.stations
            .where((station) => station.id == _stationId)
            .firstOrNull ??
        widget.stations.where((station) => !station.isVirtual).firstOrNull ??
        widget.stations.firstOrNull;
  }

  /// Số đo trạm chỉ coi là "hiện tại" khi trạm đang kết nối (máy chủ báo
  /// `is_online` theo lần gửi gần nhất). Trạm mất kết nối thì số đo cũ chỉ hiện
  /// khi không có gì khác và ghi rõ là số cũ.
  Reading? get _freshReading {
    final station = _station;
    return station != null && station.online ? station.latest : null;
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
    // Trạm chưa đặt tên riêng ("Trạm 01"): ghi khu vực, không ghi tên trạm.
    // Trạm mô phỏng luôn ghi tên ("Trạm mô phỏng 11") để số liệu giả lập không
    // bị hiểu là số đo thật tại khu vực.
    final isRawCode = station.name == station.code && !station.isVirtual;
    if (station.online) {
      return isRawCode
          ? (s.isVi ? 'Khu vực hiện tại' : 'Current area')
          : station.name;
    }
    return s.isVi ? 'Vị trí gần nhất' : 'Last known location';
  }

  DateTime _now() => (widget.nowProvider ?? DateTime.now)();

  @override
  void initState() {
    super.initState();
    _clockHourKey = hourKeyOf(_now());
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
      _clockTimer = Timer.periodic(const Duration(seconds: 20), (_) {
        final nextKey = hourKeyOf(_now());
        if (nextKey != _clockHourKey) {
          _clockHourKey = nextKey;
          if (mounted) setState(() {});
          unawaited(_load(force: true));
          unawaited(_loadForecast(force: true));
        }
      });
    }
  }

  /// Địa điểm gần đây lưu trên máy của người dùng (app không cần đăng nhập).
  Future<void> _restoreRecentPlaces() async {
    List<dynamic>? decoded;
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getString(_recentPlacesKey);
      if (raw != null && raw.isNotEmpty) {
        final value = jsonDecode(raw);
        if (value is List) decoded = value;
      }
    } catch (_) {}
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
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_recentPlacesKey, jsonEncode(encoded));
    } catch (_) {}
  }

  Future<void> _searchAddress(AppStrings s, {bool autoPick = false}) async {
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
      if (matches.length == 1 || autoPick) {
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

  /// Trợ lý giọng nói: xem thời tiết ở [place] (tự chọn kết quả khớp nhất),
  /// hoặc ở chỗ người dùng khi [place] rỗng. Trả về lỗi nếu không tìm thấy.
  /// Xong thì chờ tải thời tiết xong để trợ lý đọc được kết quả ([voiceSummary]).
  Future<String?> showWeatherFor(String place) async {
    if (place.trim().isEmpty) {
      final failedText = AppStrings.of(context).locationUnavailable;
      await _useLocation();
      if (_locationFailed) return failedText;
    } else {
      _searchCtrl.text = place.trim();
      await _searchAddress(AppStrings.of(context), autoPick: true);
      if (_searchError != null) return _searchError;
    }
    final deadline = DateTime.now().add(ApiService.weatherTimeout);
    while (mounted && _busy && DateTime.now().isBefore(deadline)) {
      await Future<void>.delayed(const Duration(milliseconds: 100));
    }
    if (!mounted) return null;
    // Lần tải mới cho câu hỏi này lỗi hoặc chưa xong: báo lỗi, không đọc số
    // cũ đang hiện trên màn hình.
    if (_errorCode == 'weather_unavailable') {
      // Không có trạm đo trong bán kính: nói rõ, không đọc số của nơi khác.
      final s = AppStrings.of(context);
      final where = place.trim().isEmpty ? null : place.trim();
      return s.isVi
          ? 'Chưa có trạm đo gần ${where ?? 'chỗ bạn'}.'
          : 'There is no measuring station near ${where ?? 'you'} yet.';
    }
    if (_error != null) return _error;
    if (_busy || _data == null) {
      return AppStrings.of(context).isVi
          ? 'Máy chủ phản hồi quá lâu. Vui lòng thử lại sau ít phút.'
          : 'The server took too long. Please try again in a moment.';
    }
    return null;
  }

  /// Câu tóm tắt thời tiết đang hiện, để trợ lý đọc lên; null nếu chưa có số.
  String? voiceSummary({required bool english}) {
    final current = _data?.current;
    final reading = _freshReading;
    final temperature = reading?.temperature ?? current?.temperature;
    if (temperature == null) return null;
    // Số liệu của trạm mô phỏng: nói rõ, không để người nghe tưởng là đo thật.
    final simulated = reading != null
        ? (_station?.isVirtual ?? false)
        : (_data?.simulated ?? false);
    final speech = weatherSpeech(
      // Đọc tên ngắn ("Huế"), không đọc cả tỉnh, nước.
      place: _selectedPlace?.label.split(',').first.trim(),
      temperature: temperature,
      humidity: reading?.humidity ?? current?.humidity,
      heatIndex:
          reading?.heatIndex ??
          computeHeatIndex(current?.temperature, current?.humidity),
      rainDetected: reading?.rainDetected ?? current?.rainDetected,
      description: english
          ? null
          : skyNow(current, reading, english: false).description,
      // Giờ của số liệu: trạm ESP32 vừa đo, hoặc giờ hiện tại của mô hình.
      at: reading != null
          ? displayTime(reading.createdAt, date: false)
          : current?.time,
      english: english,
    );
    if (!simulated) return speech;
    return english
        ? '$speech These numbers come from a simulated station, not a real sensor.'
        : '$speech Số liệu theo trạm mô phỏng, không phải cảm biến thật.';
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

  /// [fresh]: người dùng vừa hỏi hoặc chọn nơi, lấy số mới từ máy chủ.
  Future<void> _loadEnvironment() async {
    final revision = ++_envRevision;
    final point = _point;
    final key =
        '${point.latitude.toStringAsFixed(2)},${point.longitude.toStringAsFixed(2)}';
    // Đổi nơi xem: bỏ số liệu môi trường của nơi cũ ngay, không để nó nằm
    // dưới tên nơi mới khi tải lỗi.
    if (key != _envKey && _env != null) setState(() => _env = null);
    try {
      final env = await widget.api.environment(
        point,
        heatIndex: _freshReading?.heatIndex,
      );
      if (mounted && revision == _envRevision) {
        setState(() {
          _env = env;
          _envKey = key;
        });
      }
    } catch (_) {
      // Giữ im lặng nếu backend hoặc mạng chưa hỗ trợ /api/environment.
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _clockTimer?.cancel();
    _searchCtrl.dispose();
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
      _forecastErrorCode = null;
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
          _forecastErrorCode = error is ApiException ? error.code : null;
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
      _errorCode = null;
    });
    try {
      final data = await widget.api.weather(point);
      if (mounted && revision == _revision) setState(() => _data = data);
    } catch (error) {
      if (mounted && revision == _revision) {
        setState(() {
          _error = '$error';
          _errorCode = error is ApiException ? error.code : null;
        });
      }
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
    final espReading = _freshReading;
    // Chưa có thời tiết từ máy chủ mà trạm chỉ có số cũ: vẫn hiện nhưng ghi rõ là số cũ.
    final shownReading = espReading ?? (data == null ? _station?.latest : null);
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
                            ? 'Số đo trực tiếp từ trạm · Mưa & môi trường theo khu vực'
                            : 'Live station sensor · Local rain & environment')
                      : s.weatherHeader,
                  style: TextStyle(fontSize: 13, color: hw.muted),
                ),
              ],
            );

            final searchBar = Row(
              children: [
                Expanded(
                  child: ValueListenableBuilder<TextEditingValue>(
                    valueListenable: _searchCtrl,
                    builder: (context, value, _) => TextField(
                      controller: _searchCtrl,
                      textInputAction: TextInputAction.search,
                      onSubmitted: (_) => _searchAddress(s),
                      decoration: InputDecoration(
                        hintText: s.isVi
                            ? 'Nhập địa chỉ cần xem thời tiết...'
                            : 'Search address for weather...',
                        prefixIcon: const Icon(Icons.search, size: 20),
                        suffixIcon: value.text.isEmpty
                            ? null
                            : IconButton(
                                key: const ValueKey('weather-search-clear'),
                                tooltip: s.isVi ? 'Xóa' : 'Clear',
                                icon: const Icon(Icons.close, size: 18),
                                onPressed: () {
                                  _searchCtrl.clear();
                                  final hadPlace = _selectedPlace != null;
                                  setState(() {
                                    _searchResults = const [];
                                    _searchError = null;
                                    if (hadPlace) _selectedPlace = null;
                                  });
                                  if (hadPlace) {
                                    widget.onLocationCleared?.call();
                                    unawaited(_load(force: true));
                                    unawaited(_loadForecast(force: true));
                                    unawaited(_loadEnvironment());
                                  }
                                },
                              ),
                        isDense: true,
                        contentPadding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 11,
                        ),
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
                      unawaited(_loadForecast());
                      unawaited(_loadEnvironment());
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
            if (widget.stations.length > 1 &&
                _selectedPlace == null &&
                _user == null)
              DropdownButtonHideUnderline(
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  decoration: BoxDecoration(
                    color: hw.cardSurface,
                    borderRadius: BorderRadius.circular(999),
                    border: Border.all(color: hw.cardBorder),
                  ),
                  child: DropdownButton<String>(
                    value: _station?.id,
                    isDense: true,
                    borderRadius: BorderRadius.circular(14),
                    items: [
                      for (final st in widget.stations)
                        DropdownMenuItem<String>(
                          value: st.id,
                          child: Text(
                            st.name,
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w600,
                              color: hw.ink,
                            ),
                          ),
                        ),
                    ],
                    onChanged: (nextId) {
                      if (nextId == null || nextId == _station?.id) return;
                      setState(() => _stationId = nextId);
                      unawaited(_load(force: true));
                      unawaited(_loadForecast(force: true));
                      unawaited(_loadEnvironment());
                    },
                  ),
                ),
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
        if (data == null && shownReading == null)
          _forecastCard(context, hw, s)
        else
          LayoutBuilder(
            builder: (context, constraints) {
              final directSimulated =
                  _selectedPlace == null &&
                  _user == null &&
                  (_station?.isVirtual ?? false);
              final current = _current(
                hw,
                s,
                // Khi người dùng chọn đích danh trạm mô phỏng từ danh sách,
                // không trộn mô tả/mưa của trạm thật từ /api/weather vào thẻ.
                directSimulated ? null : data?.current,
                shownReading,
                locationLabel,
                stale: espReading == null,
                simulated:
                    directSimulated ||
                    (espReading == null && (data?.simulated ?? false)),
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
    String locationLabel, {
    bool stale = false,
    bool simulated = false,
  }) {
    final temp = espReading?.temperature ?? current?.temperature;
    final humidity = espReading?.humidity ?? current?.humidity;
    final heatIndex =
        espReading?.heatIndex ??
        computeHeatIndex(current?.temperature, current?.humidity);
    final oldReading = stale && espReading != null;
    final rainDetected = current != null
        ? current.rainDetected
        : espReading?.rainDetected;
    final sky = skyNow(current, espReading, english: !s.isVi);
    final hour = _now().hour;
    final isNight = hour < 6 || hour >= 18;
    final iconCode = current == null && espReading != null
        ? (espReading.rainDetected == true ? 'rain' : 'clear')
        : sky.icon;
    final description = simulated && current == null
        ? (espReading?.rainDetected == true
              ? (s.isVi
                    ? 'Có mưa · ${s.simulatedStationNote}'
                    : 'Raining · ${s.simulatedStationNote}')
              : s.simulatedStationNote)
        : sky.description;
    final updatedText = oldReading
        ? s.staleReadingAt(
            _station?.name ?? '',
            displayTime(espReading.createdAt),
          )
        : espReading != null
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
                        (oldReading
                                ? s.staleReadingLabel
                                : simulated
                                ? s.simulatedBadge
                                : s.currentLabel)
                            .toUpperCase(),
                        key: const ValueKey('weather-current-label'),
                        style: TextStyle(
                          color: oldReading
                              ? const Color(0xFFFDE68A)
                              : const Color(0xFFCDE5FF),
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
                        : _weatherIcon(iconCode, isNight: isNight),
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
                if (current != null || rainDetected != null)
                  _weatherMetric(
                    s.stationRainLabel,
                    s.stationRainValue(rainDetected),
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
    final now = _now();
    final slots = buildForecastSlots(now);
    final useLstm =
        _station != null && _forecast != null && _forecast!.values.isNotEmpty;

    final todayDateKey = hourKeyOf(now).substring(0, 10);
    final items =
        <
          ({
            int offset,
            String timeLabel,
            String dateLabel,
            bool crossesMidnight,
            String timestampKey,
            double heatIndex,
          })
        >[];

    if (useLstm) {
      final forecast = _forecast!;
      final count = forecast.values.length < 5 ? forecast.values.length : 5;
      for (var i = 0; i < count; i++) {
        final dt = i < forecast.times.length ? forecast.times[i] : null;
        final key = dt != null ? hourKeyOf(dt) : slots[i].hourKey;
        final crossesMidnight = dt != null
            ? hourKeyOf(dt).substring(0, 10) != todayDateKey
            : slots[i].crossesMidnight;
        final tLabel = dt != null
            ? '${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}'
            : slots[i].timeLabel;
        final dLabel = dt != null
            ? '${dt.day.toString().padLeft(2, '0')}/${dt.month.toString().padLeft(2, '0')}'
            : slots[i].dateLabel;
        items.add((
          offset: i + 1,
          timeLabel: tLabel,
          dateLabel: dLabel,
          crossesMidnight: crossesMidnight,
          timestampKey: key,
          heatIndex: forecast.values[i],
        ));
      }
    }

    final selectedIdx = items.isEmpty
        ? 0
        : _selectedForecastIndex.clamp(0, items.length - 1);
    final selectedItem = items.isNotEmpty ? items[selectedIdx] : null;

    String levelText(int lvl) => s.warningLabel(lvl < 0 ? 0 : lvl);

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
                  color: hw.turquoise.withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(999),
                ),
                child: Text(
                  'LSTM',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w800,
                    color: hw.turquoise,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if ((_station?.isVirtual ?? false) ||
              (_forecast?.simulated ?? false)) ...[
            SimulatedNote(text: s.simulatedForecastNote),
            const SizedBox(height: 12),
          ],
          if (_forecastLoading)
            Text(s.loadingForecast, style: TextStyle(color: hw.muted))
          else if (items.isNotEmpty) ...[
            Row(
              children: [
                for (final (index, item) in items.indexed)
                  () {
                    final color = adaptiveLevelColor(
                      context,
                      warningLevel(item.heatIndex),
                    );
                    final isSelected = index == selectedIdx;
                    return Expanded(
                      child: Padding(
                        padding: EdgeInsets.only(
                          right: index == items.length - 1 ? 0 : 6,
                        ),
                        child: Material(
                          color: Colors.transparent,
                          child: InkWell(
                            key: ValueKey('forecast-hour-${item.offset}'),
                            borderRadius: BorderRadius.circular(14),
                            onTap: () =>
                                setState(() => _selectedForecastIndex = index),
                            child: AnimatedContainer(
                              duration: const Duration(milliseconds: 160),
                              padding: const EdgeInsets.symmetric(
                                horizontal: 6,
                                vertical: 10,
                              ),
                              decoration: BoxDecoration(
                                color: isSelected
                                    ? hw.blue.withValues(alpha: 0.16)
                                    : hw.subtleSurface,
                                borderRadius: BorderRadius.circular(14),
                                border: Border.all(
                                  color: isSelected
                                      ? hw.blue
                                      : color.withValues(alpha: 0.32),
                                  width: isSelected ? 2 : 1,
                                ),
                              ),
                              child: Column(
                                children: [
                                  Text(
                                    item.timeLabel,
                                    style: TextStyle(
                                      fontSize: 11.5,
                                      fontWeight: isSelected
                                          ? FontWeight.w800
                                          : FontWeight.w700,
                                      color: isSelected ? hw.blue : hw.muted,
                                    ),
                                  ),
                                  const SizedBox(height: 5),
                                  FittedBox(
                                    fit: BoxFit.scaleDown,
                                    child: Text(
                                      '${item.heatIndex.toStringAsFixed(1)}°',
                                      style: TextStyle(
                                        fontSize: 15.5,
                                        fontWeight: FontWeight.w800,
                                        color: color,
                                        fontFeatures: const [
                                          FontFeature.tabularFigures(),
                                        ],
                                      ),
                                    ),
                                  ),
                                  const SizedBox(height: 3),
                                  Text(
                                    item.crossesMidnight
                                        ? '+${item.offset}h · ${item.dateLabel}'
                                        : '+${item.offset}h',
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: TextStyle(
                                      fontSize: 10,
                                      fontWeight: isSelected
                                          ? FontWeight.w700
                                          : FontWeight.w600,
                                      color: isSelected ? hw.blue : hw.muted,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                    );
                  }(),
              ],
            ),
            if (selectedItem != null) ...[
              const SizedBox(height: 12),
              () {
                final lvl = warningLevel(selectedItem.heatIndex);
                final color = adaptiveLevelColor(context, lvl);
                final timeHeading = selectedItem.crossesMidnight
                    ? '${selectedItem.timeLabel} · ${selectedItem.dateLabel} (+${selectedItem.offset}h)'
                    : '${selectedItem.timeLabel} (+${selectedItem.offset}h)';
                return Container(
                  key: const ValueKey('forecast-selected-detail'),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: hw.subtleSurface,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: hw.cardBorder),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              s.isVi
                                  ? 'Dự báo lúc $timeHeading'
                                  : 'Forecast at $timeHeading',
                              style: const TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 9,
                              vertical: 3,
                            ),
                            decoration: BoxDecoration(
                              color: color.withValues(alpha: 0.16),
                              borderRadius: BorderRadius.circular(999),
                            ),
                            child: Text(
                              levelText(lvl),
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                color: color,
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      SizedBox(
                        width: double.infinity,
                        child: _forecastMetricTile(
                          hw,
                          label: s.isVi
                              ? 'Chỉ số nóng bức (LSTM)'
                              : 'Heat Index (LSTM)',
                          value:
                              '${selectedItem.heatIndex.toStringAsFixed(1)} °C',
                          valueColor: color,
                        ),
                      ),
                    ],
                  ),
                );
              }(),
            ],
          ] else if (_forecastError != null)
            Text(
              '${s.forecastUnavailableTitle}. ${s.forecastErrorText(_forecastErrorCode, _forecastError!)}',
              style: TextStyle(color: hw.muted),
            )
          else
            Text(s.noStationForForecast, style: TextStyle(color: hw.muted)),
        ],
      ),
    );
  }

  Widget _forecastMetricTile(
    HeatWatchColors hw, {
    required String label,
    required String value,
    Color? valueColor,
  }) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
      decoration: BoxDecoration(
        color: hw.cardSurface,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: hw.cardBorder),
      ),
      child: Column(
        children: [
          Text(label, style: TextStyle(fontSize: 10.5, color: hw.muted)),
          const SizedBox(height: 2),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              value,
              style: TextStyle(
                fontSize: 13.5,
                fontWeight: FontWeight.w800,
                color: valueColor,
                fontFeatures: const [FontFeature.tabularFigures()],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _environmentAdvisoryCard(
    BuildContext context,
    HeatWatchColors hw,
    AppStrings s,
  ) {
    final env = _env!;
    final pm25 = env['pm2_5'];
    final airMap = env['air_quality'] is Map
        ? Map<String, dynamic>.from(env['air_quality'] as Map)
        : const <String, dynamic>{};
    final airLevel = airMap['level']?.toString() ?? 'unknown';
    // Máy chủ chỉ viết nhãn tiếng Việt: tiếng Anh thì dịch theo mức.
    final airLabel = s.isVi
        ? airMap['label']?.toString() ?? '—'
        : englishAirLabel(airLevel);

    // Mưa chỉ có từ cảm biến của trạm (esp32 thật / simulated); HeatWatch
    // không dự báo mưa nên không có "xác suất" hay "trời khô ráo" đoán.
    final rainSource = env['rain_source']?.toString() ?? 'none';
    final hasRainReading = rainSource == 'esp32' || rainSource == 'simulated';
    final rainSimulated = rainSource == 'simulated';
    final isRainingNow = hasRainReading && env['is_raining'] == true;
    final rainBadgeText = !hasRainReading
        ? (s.isVi ? 'Chưa có số đo' : 'No reading')
        : rainSimulated
        ? (s.isVi ? 'Trạm mô phỏng' : 'Simulated station')
        : (s.isVi ? 'Cảm biến mưa' : 'Rain sensor');

    final advisory = env['advisory'] is Map
        ? Map<String, dynamic>.from(env['advisory'] as Map)
        : const <String, dynamic>{};
    final overallLevel = advisory['overall_level']?.toString() ?? 'normal';
    final recs = !s.isVi
        ? englishAdvice(
            heatIndex: env['heat_index'] is num
                ? env['heat_index'] as num
                : null,
            pm25: pm25 is num ? pm25 : null,
            airLevel: airLevel,
            raining: advisory['is_raining'] == true,
          )
        : (advisory['recommendations'] is List)
        ? (advisory['recommendations'] as List).map((e) => '$e').toList()
        : const <String>[];

    // Mã mức nóng của máy chủ theo thang NOAA (backend/heat_levels.py).
    const heatCodes = [
      'safe',
      'caution',
      'extreme_caution',
      'danger',
      'extreme_danger',
    ];
    Color levelColor(String level) => heatCodes.contains(level)
        ? heatLevelColor(hw, heatCodes.indexOf(level))
        : switch (level) {
            'low' || 'good' || 'normal' => const Color(0xFF16A34A),
            'moderate' => const Color(0xFFD97706),
            'high' || 'sensitive' => const Color(0xFFEA580C),
            'very_high' ||
            'extreme' ||
            'unhealthy' ||
            'hazardous' => const Color(0xFFDC2626),
            _ => hw.muted,
          };

    final overallColor = levelColor(overallLevel);
    final overallText = heatCodes.contains(overallLevel)
        ? s.warningLabel(heatCodes.indexOf(overallLevel))
        : (s.isVi ? 'Ổn định' : 'Safe');

    // Mưa lấy từ cảm biến của trạm gần đó (≤ 2 km); trạm mô phỏng thì nói rõ.
    final sensor = env['sensor'] is Map
        ? Map<String, dynamic>.from(env['sensor'] as Map)
        : null;
    final sensorName = sensor == null
        ? ''
        : stationLabel('${sensor['station_name'] ?? sensor['station_id']}');
    final sensorNote = sensor == null || !hasRainReading
        ? null
        : s.isVi
        ? 'Mưa đo tại $sensorName (cách ${sensor['distance_km']} km)'
              '${rainSimulated ? ', là trạm mô phỏng, không phải số đo thật' : ''}.'
        : 'Rain measured at $sensorName (${sensor['distance_km']} km away)'
              '${rainSimulated ? ', a simulated station, not a real reading' : ''}.';

    // Cảm biến bụi chưa hiệu chuẩn: chỉ hiện số ước tính màu xám, không xếp
    // loại chất lượng không khí.
    final dustCalibrated = env['dust_calibrated'] == true;
    final dustUncalibrated = pm25 != null && !dustCalibrated;
    final pmTile = _envStatusTile(
      hw,
      icon: Icons.air_rounded,
      title: dustUncalibrated
          ? s.dustUncalibratedTitle
          : (s.isVi ? 'BỤI MỊN PM2.5' : 'PM2.5 DUST'),
      value: pm25 == null ? '—' : '${(pm25 as num).toStringAsFixed(1)} µg/m³',
      badge: dustUncalibrated
          ? (s.isVi ? 'Chỉ tham khảo' : 'Reference only')
          : airLabel,
      accent: dustUncalibrated ? hw.muted : levelColor(airLevel),
    );
    final rainTile = KeyedSubtree(
      key: const ValueKey('env-rain-tile'),
      child: _envStatusTile(
        hw,
        icon: isRainingNow ? Icons.umbrella_rounded : Icons.water_drop_rounded,
        title: s.isVi ? 'MƯA TẠI TRẠM' : 'STATION RAIN',
        value: !hasRainReading
            ? '—'
            : isRainingNow
            ? (s.isVi ? 'Có mưa' : 'Raining')
            : (s.isVi ? 'Không mưa' : 'No rain'),
        badge: rainBadgeText,
        accent: !hasRainReading
            ? hw.muted
            : isRainingNow
            ? hw.blue
            : const Color(0xFF16A34A),
      ),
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
                          ? 'Môi trường & Cảnh báo sức khỏe'
                          : 'Environment & Health Advisory',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 2),
                    Text(
                      s.isVi
                          ? 'Bụi và mưa tại khu vực'
                          : 'Local dust and rain status',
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
          // 2 ô đều nhau: bụi mịn và mưa.
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: pmTile),
              const SizedBox(width: 10),
              Expanded(child: rainTile),
            ],
          ),
          if (dustUncalibrated) ...[
            const SizedBox(height: 10),
            Row(
              key: const ValueKey('dust-uncalibrated-note'),
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(Icons.info_outline_rounded, size: 14, color: hw.muted),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    s.dustUncalibratedNote,
                    style: TextStyle(fontSize: 11.5, color: hw.muted),
                  ),
                ),
              ],
            ),
          ],
          if (sensorNote != null) ...[
            const SizedBox(height: 10),
            Row(
              children: [
                Icon(Icons.sensors_rounded, size: 14, color: hw.muted),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    sensorNote,
                    style: TextStyle(fontSize: 11.5, color: hw.muted),
                  ),
                ),
              ],
            ),
          ],
          const SizedBox(height: 16),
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

  IconData _weatherIcon(String icon, {required bool isNight}) => switch (icon) {
    'clear' when isNight => Icons.nightlight_outlined,
    'clear' => Icons.wb_sunny_outlined,
    'night' => Icons.nightlight_outlined,
    'partly-cloudy' when isNight => Icons.nights_stay_outlined,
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

/// Câu đọc thời tiết: nhiệt độ, độ ẩm, chỉ số nóng bức, mưa đo tại trạm và
/// lời khuyên ngắn. [place] null là chỗ người dùng đang đứng.
/// Trời đang thế nào: theo dữ liệu máy chủ trả về; cảm biến mưa của trạm ESP32
/// gần đó (≤ 3 km, đang kết nối) là số đo thật nên được ưu tiên.
({String icon, String description}) skyNow(
  CurrentWeather? current,
  Reading? station, {
  required bool english,
}) {
  final icon = current?.icon ?? '';
  final description = current?.description ?? '';
  final modelRain = icon == 'rain' || icon == 'storm';
  final sensorRain = station?.rainDetected;
  if (sensorRain == false && icon == 'rain') {
    return (
      icon: 'cloudy',
      description: english
          ? 'Cloudy, no rain at the nearby station'
          : 'Nhiều mây, trạm đo gần đó không thấy mưa',
    );
  }
  if (sensorRain == true && !modelRain) {
    return (
      icon: 'rain',
      description: english
          ? 'Raining at the nearby station'
          : 'Đang mưa (trạm đo gần đó)',
    );
  }
  if (english && description.isNotEmpty) {
    if (description == 'Trạm ghi nhận có mưa') {
      return (icon: icon, description: 'Station reports rain');
    }
    if (description.startsWith('Đo tại ')) {
      return (
        icon: icon,
        description: 'Measured at ${description.substring('Đo tại '.length)}',
      );
    }
    if (description.startsWith('Có mưa, theo trạm mô phỏng ')) {
      return (
        icon: icon,
        description:
            'Raining, simulated station ${description.substring('Có mưa, theo trạm mô phỏng '.length)}',
      );
    }
    if (description.startsWith('theo trạm mô phỏng ')) {
      return (
        icon: icon,
        description:
            'Simulated station ${description.substring('theo trạm mô phỏng '.length)}',
      );
    }
  }
  return (icon: icon, description: description);
}

String weatherSpeech({
  String? place,
  required double temperature,
  double? humidity,
  double? heatIndex,
  bool? rainDetected,
  String? description,
  String? at,
  bool english = false,
}) {
  String n(double value) => value.round().toString();
  final parts = <String>[];
  final advice = <String>[];
  if (english) {
    parts.add(
      '${place == null || place.isEmpty ? 'Where you are' : 'In $place'} '
      "it's ${n(temperature)} degrees now",
    );
    if (humidity != null) parts.add('humidity ${n(humidity)}%');
    if (heatIndex != null) parts.add('heat index ${n(heatIndex)} degrees');
    var text = '${parts.join(', ')}.';
    if (rainDetected == true) text += ' The station is seeing rain.';
    if (at != null && at.isNotEmpty) text += ' Measured at $at.';
    final tip = switch (warningLevel(heatIndex)) {
      4 => 'Extremely dangerous heat, stay indoors in a cool place.',
      3 => 'Dangerous heat, avoid going out at midday.',
      2 => 'Drink plenty of water and rest in the shade.',
      _ => null,
    };
    if (tip != null) advice.add(tip);
    if (rainDetected == true) advice.add('Bring a raincoat.');
    return [text, ...advice].join(' ');
  }
  final head = place == null || place.isEmpty ? 'Chỗ bạn' : 'Ở $place';
  final sky = description == null || description.trim().isEmpty
      ? ''
      : '${description.trim()[0].toLowerCase()}${description.trim().substring(1)}, ';
  parts.add('$head bây giờ $sky${n(temperature)} độ');
  if (humidity != null) parts.add('độ ẩm ${n(humidity)}%');
  if (heatIndex != null) parts.add('chỉ số nóng bức ${n(heatIndex)} độ');
  var text = '${parts.join(', ')}.';
  if (rainDetected == true) text += ' Trạm đang ghi nhận có mưa.';
  if (at != null && at.isNotEmpty) text += ' Số liệu lúc $at.';
  // Lời khuyên theo thang NOAA (kHeatLevelThresholds), cùng thang với máy chủ.
  final tip = switch (warningLevel(heatIndex)) {
    4 => 'Nóng cực kỳ nguy hiểm, ở trong nhà nơi mát.',
    3 => 'Nóng nguy hiểm, hạn chế ra ngoài buổi trưa.',
    2 => 'Nhớ uống đủ nước và nghỉ chỗ mát.',
    _ => null,
  };
  if (tip != null) advice.add(tip);
  if (rainDetected == true) advice.add('Nhớ mang áo mưa.');
  return [text, ...advice].join(' ');
}

/// Nhãn bụi mịn PM2.5 tiếng Anh theo mức máy chủ trả về.
String englishAirLabel(String level) => switch (level) {
  'good' => 'Good air',
  'moderate' => 'Moderate PM2.5',
  'sensitive' => 'Poor for sensitive groups',
  'unhealthy' => 'Unhealthy PM2.5',
  'hazardous' => 'Hazardous PM2.5',
  _ => 'No PM2.5 data',
};

/// Lời khuyên sức khỏe tiếng Anh, cùng ý với câu tiếng Việt của máy chủ
/// (`health_advisory` trong backend/alerts_notifier.py).
List<String> englishAdvice({
  num? heatIndex,
  num? pm25,
  required String airLevel,
  required bool raining,
}) {
  final out = <String>[];
  if (heatIndex != null) {
    final hi = heatIndex.toStringAsFixed(1);
    final level = warningLevel(heatIndex.toDouble());
    final tip = switch (level) {
      4 =>
        'stay indoors as much as possible and watch for signs of heat stroke.',
      3 =>
        'avoid long sun exposure, drink water regularly and pick a cooler route.',
      2 =>
        'drink enough water, wear sun-protective clothes when riding, rest in the shade.',
      1 => 'it is hot, drink enough water.',
      _ => 'safe temperature.',
    };
    out.add(
      '${const AppStrings(AppLanguage.en).warningLabel(level)} (HI $hi °C): $tip',
    );
  }
  final airAdvice = switch (airLevel) {
    'moderate' => 'wear a regular mask when riding.',
    'sensitive' => 'wear a PM2.5 filter mask (N95/KF94).',
    'unhealthy' => 'a PM2.5 filter mask is a must; avoid long rides.',
    'hazardous' => 'stay indoors as much as possible.',
    _ => null,
  };
  if (airAdvice != null && pm25 != null) {
    out.add(
      '${englishAirLabel(airLevel)} (${pm25.toStringAsFixed(1)} µg/m³): $airAdvice',
    );
  }
  if (raining) {
    out.add('Rain at the station: bring a raincoat and slow down when riding.');
  }
  return out;
}
