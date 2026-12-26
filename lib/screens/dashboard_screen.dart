import 'dart:async';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../l10n/app_strings.dart';
import '../models/assistant.dart';
import '../models/rain_route.dart';
import '../models/sensor.dart';
import '../services/account_session.dart';
import '../services/api_service.dart';
import '../services/background_alerts.dart';
import '../services/navigation.dart';
import '../services/notify_links.dart';
import '../services/server_routes.dart';
import '../services/user_location_service.dart';
import '../services/voice_io.dart';
import '../theme/app_theme.dart';
import '../widgets/account_sheet.dart';
import '../widgets/active_navigation_overlay.dart';
import '../widgets/assistant_avatar.dart';
import '../widgets/dashboard_widgets.dart';
import '../widgets/notify_consent.dart';
import '../widgets/place_search_sheet.dart';
import '../widgets/rain_route_panel.dart';
import '../services/live_mic_stub.dart'
    if (dart.library.io) '../services/live_mic_native.dart'
    show allowWakeMicPrompt;
import '../services/wake_word.dart';
import '../services/wake_word_service.dart';
import '../widgets/settings_panel.dart';
import '../widgets/station_map.dart';
import '../widgets/update_dialog.dart';
import '../widgets/voice_assistant.dart';
import '../widgets/weather_panel.dart';
import 'station_detail_screen.dart';

enum _StationFilter { all, online, warning }

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({
    super.key,
    this.api,
    this.autoRefresh = true,
    this.loadMapTiles = true,
    this.mapTileProvider,
    this.voice,
    this.navigationPositions,
    this.askNotifyOnStart = true,
    this.wakeWord = false,
    this.account,
  });
  final ApiService? api;

  /// Phiên đăng nhập (test truyền bản riêng); mặc định đọc token đã lưu.
  final AccountSession? account;
  final bool autoRefresh, loadMapTiles;
  final TileProvider? mapTileProvider;

  /// Micro và giọng đọc của trợ lý; mặc định dùng của thiết bị.
  final VoiceIO? voice;

  /// Tọa độ liên tục khi dẫn đường; mặc định hỏi GPS mỗi 3 giây.
  final Stream<UserPosition> Function()? navigationPositions;

  /// Hỏi nhận cảnh báo qua Telegram/Zalo khi mở app (tắt trong một số test).
  final bool askNotifyOnStart;

  /// Nghe câu gọi "Xin chào trợ lý AI" khi app đang mở (app thật bật, test
  /// mặc định tắt).
  final bool wakeWord;
  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen>
    with WidgetsBindingObserver {
  late ApiService _api;
  late bool _ownsApi;
  late final AccountSession _account;
  Timer? _timer;
  StreamSubscription<Reading>? _alertSub;
  Timer? _sseRetryTimer;
  List<Station> _stations = [];
  final _stationsSignal = ValueNotifier<List<Station>>([]);
  List<Reading> _alerts = [];
  String? _error, _alertError, _selectedId;
  String _query = '';
  _StationFilter _filter = _StationFilter.all;
  final _searchController = TextEditingController();
  final _placeSearchController = TextEditingController();
  bool _placeSearching = false;
  String _placeQuery = '';
  List<MapPlaceResult> _placeResults = const [];
  MapPlaceResult? _selectedPlace;
  String? _placeSearchError;
  bool _navMuted = false;
  int _recenterSignal = 0;
  int _tab = 0, _revision = 0;
  bool _loading = true, _refreshing = false, _active = true;
  DateTime? _syncedAt;
  final _locations = UserLocationService();
  UserPosition? _userPosition;
  DateTime? _userPositionAt;
  Future<UserPosition?>? _locateTask;
  LatLng? _searchedPoint;
  String? _searchedLabel;
  LocationOutcome? _locationOutcome;
  RainPlan? _rainPlan;
  String? _selectedRouteId;
  LatLng? _previewedPlacePoint;
  int _previewRouteToken = 0;
  final _routeMapKey = GlobalKey();
  // Trợ lý giọng nói điều khiển hai khung này qua key; đổi máy chủ thì tạo key mới.
  var _routePanelKey = GlobalKey<RainRoutePanelState>();
  var _weatherPanelKey = GlobalKey<WeatherPanelState>();
  VoiceIO get _voice => widget.voice ?? DeviceVoiceIO.instance;
  bool _locating = false;

  // Trò chuyện với trợ lý và dẫn đường từng bước.
  final _conversation = AssistantConversation();
  bool _assistantOpen = false;

  /// Trò chuyện liên tục ở khung nhỏ: trợ lý làm lệnh xong (mở thời tiết, tìm
  /// đường…) thì thu nhỏ lại để người dùng xem màn hình, vẫn nghe tiếp; chỉ
  /// còn nút X nhỏ ở giữa dưới cùng, bấm X mới tắt trợ lý.
  bool _live = false;
  int _liveRun = 0;
  _LivePhase _livePhase = _LivePhase.listening;
  String _liveText = '';
  bool _liveListening = false;

  /// App vừa đọc chen vào lúc micro đang nghe (lời dẫn đường…): bỏ chữ của
  /// lượt nghe đó, kẻo micro nghe lẫn giọng của chính app.
  Completer<String?>? _liveTurn;
  Timer? _liveRest;
  Completer<void>? _liveRestDone;

  /// Đếm [assistantIdleClose] người dùng im lặng ở khung nhỏ; hết giờ thì tắt
  /// trợ lý (câu gọi "Xin chào trợ lý AI" nghe lại).
  Timer? _liveIdle;

  /// Câu app đang đọc (câu mới nhất), để chờ đọc xong rồi mới nghe.
  Future<void> _speechDone = Future.value();
  bool _playingSpeech = false;

  /// Tiếng người dùng nói với trợ lý lần gần nhất (null: chưa nói). Lời dẫn
  /// đường và câu hỏi tiếp theo dùng tiếng này, không theo ngôn ngữ của app.
  bool? _spokenEnglish;
  AppStrings get _speech => _spokenEnglish == null
      ? AppStrings.of(context)
      : AppStrings(_spokenEnglish! ? AppLanguage.en : AppLanguage.vi);

  /// Câu gọi "Xin chào trợ lý AI": người dùng bật/tắt trong Cài đặt. Bộ
  /// nghe dùng chung cho cả app (theo vòng đời app, tự nghe lại).
  final WakeWordService _wakeService = WakeWordService.instance;
  bool _wakeEnabled = false;
  bool get _wakeAllowed => widget.wakeWord;
  WakeListenState _wakeState = WakeListenState.idle;
  NavigationSession? _nav;
  NavUpdate? _navUpdate;
  StreamSubscription<UserPosition>? _navSub;
  bool _rerouting = false;

  /// Đang nhận GPS từ dẫn đường nền (Android/iOS), có thông báo "Đang dẫn đường".
  bool _tracking = false;
  String? _lastNotice;
  DateTime? _lastReroute;
  final _navBannerKey = GlobalKey();

  /// Đi sai liên tục thì cách nhau ít nhất chừng này mới tìm lại đường.
  static const _rerouteCooldown = Duration(seconds: 20);

  bool _wasSignedIn = false;
  bool _restoreDone = false;
  bool _telegramPromptedThisLogin = false;

  @override
  void initState() {
    super.initState();
    _api = widget.api ?? ApiService();
    _account = widget.account ?? AccountSession();
    _wasSignedIn = _account.signedIn;
    _account.addListener(_onAccountChanged);
    // Trình duyệt/điện thoại không có giọng tiếng Việt thì máy chủ đọc/nghe thay.
    DeviceVoiceIO.instance.cloudVoiceUrl = (text, language) =>
        _api.voiceUrl(text, language);
    DeviceVoiceIO.instance.cloudSttUrl = () => _api.sttUrl();
    _ownsApi = widget.api == null;
    WidgetsBinding.instance.addObserver(this);
    _load();
    if (widget.api == null) unawaited(_restoreServerUrl());
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      // Như lúc cài app: xin quyền vị trí trước, xong rồi mới hỏi nhận
      // cảnh báo qua Zalo/Telegram để hai hộp không chồng lên nhau.
      // Xong hai hộp đó mới bật nghe câu gọi trợ lý (trình duyệt hỏi quyền
      // micro), để các hộp xin quyền không chồng lên nhau.
      unawaited(() async {
        // Chờ GPS có thể hơn 10 giây: hiện đúng công tắc câu gọi ngay từ đầu.
        final wakeEnabled = _wakeAllowed && await WakeWordPrefs.enabled();
        if (!mounted) return;
        setState(() => _wakeEnabled = wakeEnabled);
        try {
          await _locate(automatic: true);
        } catch (_) {
          // Máy không lấy được vị trí: vẫn hỏi tiếp các bước sau.
        }
        if (mounted && BackgroundAlerts.supported) {
          await BackgroundAlerts.requestPermission();
        }
        if (mounted) await _loadWakeWord();
        if (mounted && !_account.restored) await _account.restore(_api);
        if (mounted) await _askNotifyChannels();
      }());
    });
    if (widget.autoRefresh) {
      _timer = Timer.periodic(const Duration(seconds: 15), (_) {
        if (_active) _load();
      });
      _connectAlertStream();
    }
  }

  void _connectAlertStream() {
    if (!widget.autoRefresh || !mounted) return;
    _sseRetryTimer?.cancel();
    _alertSub?.cancel();
    _alertSub = _api.alertStream().listen(
      _onRealtimeAlert,
      onError: (_) => _scheduleSseReconnect(),
      onDone: _scheduleSseReconnect,
    );
  }

  void _scheduleSseReconnect() {
    if (!mounted || !widget.autoRefresh) return;
    _sseRetryTimer?.cancel();
    _sseRetryTimer = Timer(const Duration(seconds: 8), () {
      if (mounted && _active) _connectAlertStream();
    });
  }

  void _onRealtimeAlert(Reading reading) {
    if (!mounted) return;
    // Máy chủ gộp bản tin liên tiếp thành đợt nóng: tải lại danh sách thay vì
    // chèn từng bản tin thành một dòng. Không bật thanh thông báo.
    unawaited(_load());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    _active = state == AppLifecycleState.resumed;
    if (_active) {
      _load();
      if (_account.signedIn) unawaited(_account.refresh(_api));
      if (widget.autoRefresh) _connectAlertStream();
      // Câu gọi tự nghe lại: WakeWordService theo vòng đời app.
    } else {
      // App ẩn thì tắt khung trò chuyện nhỏ (micro không chạy ngầm); câu gọi
      // do WakeWordService tự tạm dừng.
      if (_live) unawaited(_stopLive(resumeWake: false, quiet: false));
    }
  }

  @override
  void dispose() {
    _revision++;
    WidgetsBinding.instance.removeObserver(this);
    _timer?.cancel();
    _liveIdle?.cancel();
    _sseRetryTimer?.cancel();
    _alertSub?.cancel();
    _navSub?.cancel();
    _wakeService.state.removeListener(_onWakeState);
    _wakeService.detach(this);
    _liveRun++;
    _endLiveRest();
    if (_tracking) unawaited(_locations.stopTracking());
    _conversation.dispose();
    _stationsSignal.dispose();
    _searchController.dispose();
    _placeSearchController.dispose();
    UpdateGate.paused = false;
    _account.removeListener(_onAccountChanged);
    if (widget.account == null) _account.dispose();
    if (_ownsApi) _api.close();
    super.dispose();
  }

  void _onAccountChanged() {
    final nowSignedIn = _account.signedIn;
    if (!_restoreDone && _account.restored) {
      _restoreDone = true;
      _wasSignedIn = nowSignedIn;
      return;
    }
    if (!nowSignedIn) {
      _wasSignedIn = false;
      _telegramPromptedThisLogin = false;
      return;
    }
    if (!_wasSignedIn && nowSignedIn) {
      _wasSignedIn = true;
      // Chỉ tự bật popup sau khi người dùng chủ động đăng nhập/đăng ký (lúc mở app đã có _askNotifyChannels).
      if (_restoreDone &&
          (ModalRoute.of(context)?.isCurrent ?? false) &&
          !_telegramPromptedThisLogin &&
          _account.user?.telegramChatId == null &&
          !(_account.user?.mustChangePassword ?? false)) {
        _telegramPromptedThisLogin = true;
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted) unawaited(_promptTelegramAfterLogin());
        });
      }
    }
  }

  Future<void> _promptTelegramAfterLogin() async {
    final token = _account.token;
    if (token == null || !mounted || !widget.askNotifyOnStart) return;
    try {
      final channels = await _api.notifyChannels(token);
      final tg = channels.where((c) => c.id == 'telegram').firstOrNull;
      if (tg == null || !tg.available || tg.linked || !mounted) return;
      await connectNotifyChannel(context, api: _api, token: token, channel: tg);
    } catch (_) {}
  }

  Future<void> _load() async {
    if (_refreshing) return;
    final revision = ++_revision;
    setState(() => _refreshing = true);
    final api = _api;
    // Cảnh báo lỗi độc lập để điểm đo vẫn dùng được khi một API gặp lỗi.
    final results = await Future.wait<Object>([
      api.devices().then<Object>((value) => value).catchError((Object e) => e),
      api.alerts().then<Object>((value) => value).catchError((Object e) => e),
    ]);
    if (!mounted || revision != _revision) return;
    setState(() {
      if (results[0] is List<Station>) {
        _stations = results[0] as List<Station>;
        _stationsSignal.value = _stations;
        _error = null;
        _syncedAt = DateTime.now();
      } else {
        _error = '${results[0]}';
      }
      if (results[1] is List<Reading>) {
        _alerts = results[1] as List<Reading>;
        _alertError = null;
      } else {
        _alertError = '${results[1]}';
      }
      _loading = false;
      _refreshing = false;
    });
    // Không tải được (ví dụ vừa rời Wi-Fi nhà): dò lại máy chủ, đổi sang link
    // công khai nếu địa chỉ trong mạng nhà không còn vào được.
    if (results[0] is! List<Station>) unawaited(_reselectServer());
  }

  DateTime? _lastReselect;

  Future<void> _reselectServer() async {
    if (widget.api != null) return;
    final now = DateTime.now();
    final last = _lastReselect;
    if (last != null && now.difference(last) < const Duration(seconds: 20)) {
      return;
    }
    _lastReselect = now;
    await _restoreServerUrl();
  }

  /// Hỏi một lần: có muốn nhận cảnh báo qua Telegram/Zalo không. Máy chủ chưa
  /// cài bot nào thì chưa hỏi (để khi cài xong sẽ hỏi). Chọn kênh mà chưa đăng
  /// nhập thì mở màn đăng ký/đăng nhập trước, xong quay lại bước kết nối.
  Future<void> _askNotifyChannels() async {
    if (!widget.askNotifyOnStart) return;
    // Bản web xem không cần đăng nhập: không tự mở hộp dẫn tới đăng nhập.
    if (kIsWeb && !_account.signedIn) return;
    try {
      if (await NotifyPrefs.asked()) return;
      final token = _account.token;
      final channels = token == null
          ? await _api.accountConfig()
          : await _api.notifyChannels(token);
      final open = [
        for (final c in channels)
          if (c.available) c,
      ];
      if (open.isEmpty || !mounted) return;
      await NotifyPrefs.markAsked();
      if (open.any((c) => c.linked) || !mounted) return;
      final choice = await showNotifyConsent(context, open);
      if (choice == null || !mounted) return;
      final signed = await ensureSignedIn(
        context,
        api: _api,
        session: _account,
      );
      if (signed == null || !mounted) return;
      // Tài khoản cũ có thể đã kết nối kênh này từ máy khác.
      final current = await _api.notifyChannels(signed);
      if (current.any((c) => c.id == choice && c.linked) || !mounted) return;
      await connectNotifyChannel(
        context,
        api: _api,
        token: signed,
        channel: open.firstWhere((c) => c.id == choice),
      );
    } catch (error) {
      // Máy chủ cũ chưa có API này hoặc mất mạng: lần mở sau hỏi lại.
      await _account.handleError(error);
    }
  }

  /// Vị trí vừa lấy trong 1 phút và đủ chính xác thì dùng lại; không thì định vị
  /// lại, vì người dùng có thể đã đi chỗ khác từ lúc mở app. Không lấy được mới
  /// dùng vị trí cũ.
  Future<UserPosition?> _freshPosition({bool automatic = false}) async {
    final known = _userPosition, at = _userPositionAt;
    if (known != null &&
        at != null &&
        known.accuracy <= 100 &&
        DateTime.now().difference(at) < const Duration(minutes: 1)) {
      return known;
    }
    return await _locate(automatic: automatic) ?? _userPosition;
  }

  /// Đang định vị dở thì chờ chung kết quả, không hỏi máy lần nữa.
  Future<UserPosition?> _locate({bool automatic = false}) => _locateTask ??=
      _runLocate(automatic: automatic).whenComplete(() => _locateTask = null);

  Future<UserPosition?> _runLocate({required bool automatic}) async {
    setState(() => _locating = true);
    final outcome = await _locations.locate(automatic: automatic);
    if (!mounted) return null;
    setState(() {
      _locating = false;
      if (outcome.position != null) {
        _userPosition = outcome.position;
        _userPositionAt = DateTime.now();
      }
      _locationOutcome = outcome.status == 'unsupported' && automatic
          ? null
          : outcome;
    });
    return outcome.position;
  }

  Future<void> _settings() async {
    final s = AppStrings.of(context);
    var inputUrl = _api.baseUrl;
    final formKey = GlobalKey<FormState>();
    final newUrl = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(s.serverSettingsTitle),
        content: Form(
          key: formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(s.serverSettingsSubtitle),
              const SizedBox(height: 16),
              TextFormField(
                initialValue: inputUrl,
                onChanged: (value) => inputUrl = value,
                keyboardType: TextInputType.url,
                autocorrect: false,
                decoration: InputDecoration(
                  labelText: s.serverUrlLabel,
                  hintText: 'http://192.168.1.10:5000',
                ),
                validator: (value) {
                  try {
                    ApiService.normalizeUrl(value ?? '');
                    return null;
                  } catch (error) {
                    return '$error';
                  }
                },
              ),
              const SizedBox(height: 12),
              Text(s.serverSessionHint, style: const TextStyle(fontSize: 12)),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(s.cancel),
          ),
          FilledButton(
            onPressed: () {
              if (formKey.currentState!.validate()) {
                Navigator.pop(context, ApiService.normalizeUrl(inputUrl));
              }
            },
            child: Text(s.connect),
          ),
        ],
      ),
    );
    // Dialog route finishes its closing animation after the future resolves.
    if (!mounted || newUrl == null || newUrl == _api.configuredUrl) return;
    // Lưu lại để lần mở sau và tác vụ thông báo nền dùng đúng máy chủ.
    unawaited(BackgroundAlerts.saveServerUrl(newUrl).catchError((Object _) {}));
    await _switchServer(newUrl);
  }

  /// Địa chỉ máy chủ đã lưu trên máy (nếu có) thay cho địa chỉ mặc định.
  Future<void> _restoreServerUrl() async {
    String? saved;
    try {
      saved = await BackgroundAlerts.savedServerUrl();
    } catch (_) {
      saved = null; // Không đọc được bộ nhớ máy: dùng địa chỉ mặc định.
    }
    // Thử lần lượt: địa chỉ người dùng tự nhập (nếu còn vào được), địa chỉ mặc
    // định (bản phát hành là link công khai), rồi địa chỉ dự phòng nếu có. Địa chỉ
    // cũ không còn vào được (ví dụ IP Wi-Fi nhà) thì bỏ qua.
    final defaultUrl = ApiService.defaultBaseUrl;
    final fallback = ApiService.fallbackBaseUrl;
    final candidates = <String>[
      if (saved != null && saved != defaultUrl && saved != fallback) saved,
      defaultUrl,
      if (fallback.isNotEmpty && fallback != defaultUrl) fallback,
    ];
    for (final url in candidates) {
      if (await ApiService.reachable(
        url,
        timeout: const Duration(seconds: 9),
      )) {
        if (!mounted) return;
        if (!ServerRoutes.shared.same(url, _api.configuredUrl)) {
          await _switchServer(url);
        }
        unawaited(
          BackgroundAlerts.saveServerUrl(url).catchError((Object _) {}),
        );
        return;
      }
      if (!mounted) return;
    }
    // Không cái nào trả lời: dùng địa chỉ mặc định để app tự thử lại sau.
    if (mounted && !ServerRoutes.shared.same(defaultUrl, _api.configuredUrl)) {
      await _switchServer(defaultUrl);
    }
  }

  Future<void> _switchServer(String newUrl) async {
    _revision++;
    if (_ownsApi) _api.close();
    setState(() {
      _api = ApiService(baseUrl: newUrl);
      _ownsApi = true;
      _stations = [];
      _alerts = [];
      _error = null;
      _alertError = null;
      _syncedAt = null;
      _loading = true;
      _refreshing = false;
      _rainPlan = null;
      _selectedRouteId = null;
      _stopNavigationState();
      _routePanelKey = GlobalKey<RainRoutePanelState>();
      _weatherPanelKey = GlobalKey<WeatherPanelState>();
    });
    // Token thuộc máy chủ cũ: hỏi máy chủ mới, không hợp lệ thì đăng xuất.
    unawaited(_account.restore(_api));
    await _load();
  }

  Map<String, dynamic> _assistantContext() {
    final selectedRoute = _routePanelKey.currentState?.selectedRoute;
    final hasPendingRoute =
        _nav == null && (selectedRoute != null || _rainPlan != null);
    final awaiting = _conversation.awaiting == 'confirm_nav' && !hasPendingRoute
        ? ''
        : _conversation.awaiting;
    return {
      'tab': const ['weather', 'map', 'alerts', 'settings'][_tab],
      // Trợ lý nói rõ cần đăng nhập khi được nhờ bật cảnh báo Zalo/Telegram.
      'signed_in': _account.signedIn,
      if (awaiting.isNotEmpty) 'awaiting': awaiting,
      'trip': ?_conversation.trip,
      'last_place': ?_conversation.lastPlace,
      'history': _conversation.history(),
      if (_nav != null)
        'nav': _navContext()
      else if (selectedRoute case final route?)
        'route': {
          'destination': _routePanelKey.currentState!.destinationLabel,
          'distance_km': route.distanceKm,
          'duration_min': route.durationSeconds / 60,
          if (route.rainNotes.isNotEmpty)
            'rain_note': route.rainNotes.join(' '),
          'peak_heat': ?route.peakHeat,
        },
      if (_userPosition != null)
        'location':
            '${_userPosition!.point.latitude.toStringAsFixed(4)},'
            '${_userPosition!.point.longitude.toStringAsFixed(4)}',
      'stations': [
        for (final station in _stations.take(12))
          {
            'id': station.id,
            'online': station.online,
            'temperature': ?station.latest?.temperature,
            'humidity': ?station.latest?.humidity,
            'heat_index': ?station.latest?.heatIndex,
            'distance_km': ?_distanceKm(station),
            'age_min': ?_ageMinutes(station),
          },
      ],
    };
  }

  /// Số đo mới nhất của trạm cách đây bao nhiêu phút, để trợ lý báo số đo cũ.
  int? _ageMinutes(Station station) {
    final at = station.latest?.createdAt ?? station.lastSeen;
    if (at == null) return null;
    final minutes = DateTime.now().difference(at).inMinutes;
    return minutes < 0 ? 0 : minutes;
  }

  /// Khoảng cách từ người dùng tới trạm, để trợ lý đọc số của trạm gần nhất.
  double? _distanceKm(Station station) {
    final user = _userPosition?.point, loc = station.location;
    if (user == null || loc == null) return null;
    final km = const Distance().as(
      LengthUnit.Meter,
      user,
      LatLng(loc.latitude, loc.longitude),
    );
    return double.parse((km / 1000).toStringAsFixed(2));
  }

  Map<String, dynamic> _navContext() {
    final update = _navUpdate, session = _nav!;
    final step = update?.nextStep;
    return {
      'active': true,
      'destination': session.destination,
      'remaining_km': (update?.remainingM ?? session.totalM) / 1000,
      'remaining_min':
          (update?.remainingSeconds ?? session.route.durationSeconds) / 60,
      if (step != null) 'next': step.text,
      'next_m': ?update?.toNextM,
      'rain_note':
          ?(update?.rainNote ??
          (session.route.rainNotes.isEmpty
              ? null
              : session.route.rainNotes.join(' '))),
      'heat_ahead': ?update?.heatAhead,
      'off_route': update?.status == NavStatus.offRoute,
    };
  }

  Future<void> _loadWakeWord() async {
    if (!_wakeAllowed) return;
    final enabled = await WakeWordPrefs.enabled();
    if (!mounted) return;
    setState(() => _wakeEnabled = enabled);
    _wakeService
      ..attach(
        this,
        voice: _voice,
        onWake: _onWakeWord,
        // Đang trò chuyện hoặc app đang đọc: chưa chờ câu gọi.
        busy: () => _assistantOpen || _live || _playingSpeech,
      )
      ..state.removeListener(_onWakeState)
      ..state.addListener(_onWakeState)
      ..setEnabled(enabled);
  }

  void _onWakeState() {
    if (mounted) setState(() => _wakeState = _wakeService.state.value);
  }

  /// Về chế độ chờ câu gọi (sau một nhịp ngắn) nếu được phép.
  void _resumeWake() {
    if (!mounted || !_wakeAllowed) return;
    _wakeService.resume();
  }

  Future<void> _pauseWake() => _wakeService.pause();

  Future<void> _setWakeWord(bool enabled) async {
    setState(() => _wakeEnabled = enabled);
    await WakeWordPrefs.setEnabled(enabled);
    if (enabled) await allowWakeMicPrompt();
    _wakeService.setEnabled(enabled);
  }

  /// "Thử lại" khi micro bị chặn: hỏi quyền micro lại và nghe tiếp.
  void _retryWake({bool ask = true}) {
    setState(() => _wakeState = WakeListenState.listening);
    unawaited(_wakeService.retry(ask: ask));
  }

  /// Nghe được "Xin chào trợ lý AI": trợ lý tự bật lên. Nói kèm câu hỏi thì
  /// trả lời luôn, chỉ gọi thì chào ngắn rồi nghe.
  void _onWakeWord(String rest) {
    if (!mounted || _assistantOpen) {
      // Không mở được trợ lý lúc này: về chờ câu gọi, không để micro "chết".
      _wakeService.endCommand();
      return;
    }
    final voice = _voice;
    // Chờ câu hỏi sau lời chào để bắt đầu lượt hội thoại trên Android.
    final question = voice is DeviceVoiceIO && voice.usesGeminiConversation
        ? ''
        : rest;
    unawaited(_openVoiceAssistant(wakeQuestion: question));
  }

  /// Mở trợ lý. [wakeQuestion]: mở bằng câu gọi "Xin chào trợ lý AI"; là
  /// phần nói sau câu gọi (rỗng nếu chỉ gọi).
  Future<void> _openVoiceAssistant({String? wakeQuestion}) async {
    if (_assistantOpen) return;
    // Đang trò chuyện ở khung nhỏ: mở khung lớn (xem lại cả cuộc trò chuyện).
    final wasLiveSpeaking = _live && _livePhase == _LivePhase.speaking;
    if (_live) await _stopLive(resumeWake: false, quiet: false);
    _assistantOpen = true;
    // Micro dành cho trợ lý: sang chế độ nghe lệnh, thôi chờ câu gọi.
    await _wakeService.beginCommand();
    await _voice.stopSpeaking();
    if (!mounted) {
      _wakeService.endCommand();
      return;
    }
    _conversation.refresh();
    // Bấm nút thì trợ lý chủ động nói trước: chào, hoặc nhắc lại câu hỏi đang
    // chờ.
    // Chào bằng tiếng người dùng vừa nói (lần đầu: theo ngôn ngữ của app).
    final s = _speech;
    String? greeting, reminder, question;
    if (wakeQuestion != null) {
      if (wakeQuestion.isEmpty) {
        greeting = s.assistantWakeReply;
      } else {
        question = wakeQuestion;
      }
    } else {
      final pending = _conversation.awaiting.isNotEmpty
          ? _conversation.turns.lastWhere(
              (t) => !t.fromUser,
              orElse: () => const ChatTurn.assistant(''),
            )
          : null;
      if (pending != null && pending.text.isNotEmpty) {
        reminder = pending.text;
      } else if (_nav != null) {
        greeting = s.assistantGreetingNav(_nav!.destination);
      } else if (_conversation.turns.isEmpty) {
        greeting = s.assistantGreeting(DateTime.now());
      } else if (!wasLiveSpeaking) {
        greeting = s.assistantAgain;
      }
    }
    final command = await showVoiceAssistant(
      context,
      voice: _voice,
      conversation: _conversation,
      greeting: greeting,
      reminder: reminder,
      question: question,
      calledByVoice: wakeQuestion != null,
      ask: (text) => _api.assistant(
        text,
        context: _assistantContext(),
        session: _conversation.sessionId,
      ),
    );
    _assistantOpen = false;
    // Xong lượt lệnh chính: về chế độ chờ câu gọi (chờ thêm nếu còn trò
    // chuyện ở khung nhỏ hoặc đang đọc).
    _wakeService.endCommand();
    if (command == null || !mounted) return;
    // Làm lệnh rồi trò chuyện tiếp ở khung nhỏ: người dùng thấy màn hình và
    // nói tiếp luôn, không phải bấm trợ lý lại.
    _enterLive(command.reply);
    // Hỏi thời tiết: app tự đọc số liệu trạm ngay sau đó, không đọc thêm câu
    // trả lời của AI (hai câu gần như trùng nhau, phải chờ lâu gấp đôi).
    final spoken =
        command.reply.isEmpty || command.action == AssistantAction.weatherAt
        ? Future<void>.value()
        : _say(command.reply);
    await _runAssistantCommand(command);
    await spoken;
    _runLive();
  }

  // ---------------------------------------------------------------------------
  // Trò chuyện liên tục ở khung nhỏ
  // ---------------------------------------------------------------------------

  /// Mọi câu app đọc đi qua đây. Đang nghe ở khung nhỏ thì tắt micro trước
  /// (không nghe lẫn giọng app); chữ hiện ở khung nhỏ.
  Future<void> _say(String text) {
    if (_live && mounted) {
      // App đang nói: đếm lại giờ im lặng sau khi nói xong.
      _stopLiveIdle();
      if (_liveListening) {
        final turn = _liveTurn;
        if (turn != null && !turn.isCompleted) turn.complete('');
      }
      setState(() {
        _liveText = text;
        _livePhase = _LivePhase.speaking;
      });
    }
    _playingSpeech = true;
    final spoken = _playDashboardSpeech(text);
    _speechDone = spoken;
    return spoken.whenComplete(() {
      if (!identical(_speechDone, spoken)) return;
      _playingSpeech = false;
      _resumeWake();
    });
  }

  Future<void> _playDashboardSpeech(String text) async {
    await _pauseWake();
    await _voice.stopListening();
    // Đang dẫn đường thì vẫn đọc chỗ rẽ khi app chạy nền (tắt màn hình).
    if (mounted && (_active || _nav != null)) await _voice.speak(text);
  }

  /// Chờ app đọc xong mọi câu (kể cả câu vừa chen vào).
  Future<void> _quiet() async {
    Future<void> current;
    do {
      current = _speechDone;
      await current;
    } while (!identical(current, _speechDone));
  }

  bool _liveOn(int run) =>
      mounted && _live && run == _liveRun && !_assistantOpen;

  /// Bật khung nhỏ (chưa nghe): câu hỏi tiếp theo của lệnh đang làm (ví dụ
  /// "Bắt đầu dẫn đường không?") cũng ở khung nhỏ.
  void _enterLive([String text = '']) {
    if (!mounted) return;
    if (!_live) _liveRun++;
    setState(() {
      _live = true;
      _liveText = text;
      _livePhase = _LivePhase.speaking;
    });
  }

  /// Nghe liên tục tới khi người dùng bấm X.
  void _runLive() {
    if (!_live || !mounted) return;
    unawaited(_liveLoop(_liveRun));
  }

  /// Bấm X (hoặc app ẩn): tắt trợ lý, thôi nghe; [quiet]: thôi đọc luôn.
  Future<void> _stopLive({bool resumeWake = true, bool quiet = true}) async {
    if (!_live) return;
    _liveRun++;
    _endLiveRest();
    _stopLiveIdle();
    if (mounted) {
      setState(() {
        _live = false;
        _liveText = '';
      });
    }
    _liveListening = false;
    final turn = _liveTurn;
    if (turn != null && !turn.isCompleted) turn.complete('');
    await _voice.stopListening();
    if (quiet) await _voice.stopSpeaking();
    if (resumeWake) _resumeWake();
  }

  Future<void> _liveLoop(int run) async {
    var errors = 0;
    while (_liveOn(run)) {
      await _quiet();
      if (!_liveOn(run)) return;
      if (_livePhase != _LivePhase.listening) {
        setState(() => _livePhase = _LivePhase.listening);
      }
      // Bắt đầu đếm giờ im lặng (lượt im lặng trước đó không đếm lại).
      _liveIdle ??= Timer(assistantIdleClose, () {
        _liveIdle = null;
        if (_liveOn(run) && _livePhase == _LivePhase.listening) {
          unawaited(_stopLive());
        }
      });
      final began = DateTime.now();
      final heard = await _liveHear(run);
      if (!_liveOn(run)) return;
      if (heard != null && heard.trim().isNotEmpty) _stopLiveIdle();
      if (heard == null) {
        // Micro hỏng hoặc bị chặn: thử lại vài lần rồi thôi, không lặp mãi.
        errors++;
        if (errors >= 3) {
          await _stopLive();
          if (mounted) _reportProblem(AppStrings.of(context).voiceMicBlocked);
          return;
        }
        await _restLive(const Duration(seconds: 1));
        continue;
      }
      errors = 0;
      if (heard.trim().isEmpty) {
        final voice = _voice;
        if (voice is DeviceVoiceIO &&
            voice.usesGeminiConversation &&
            _livePhase == _LivePhase.listening) {
          await _stopLive();
          return;
        }
        // Im lặng: nghe tiếp, không làm phiền. Lượt kết thúc quá nhanh (máy
        // báo xong ngay) thì nghỉ một chút để không quay vòng liên tục.
        if (DateTime.now().difference(began) < const Duration(seconds: 1)) {
          await _restLive(const Duration(milliseconds: 600));
        }
        continue;
      }
      // Đang trò chuyện mà vẫn gọi "Xin chào trợ lý AI": chỉ gọi thì đáp lời,
      // có câu hỏi kèm theo thì hỏi phần sau câu gọi.
      final rest = matchWakePhrase(heard);
      if (rest != null && rest.isEmpty) {
        await _say(_speech.assistantWakeReply);
        continue;
      }
      await _liveAsk((rest ?? heard).trim(), run);
    }
  }

  /// Một lượt nghe. Trả về chữ nghe được ('' nếu im lặng hoặc bị bỏ vì app
  /// vừa đọc chen vào), null nếu micro lỗi.
  Future<String?> _liveHear(int run) async {
    final turn = _liveTurn = Completer<String?>();
    _liveListening = true;
    final started = await _voice.listen(
      onWords: (words, done) {
        if (run != _liveRun || turn.isCompleted) return;
        if (done) {
          turn.complete(words);
        } else if (words.trim().isNotEmpty && mounted) {
          // Người dùng đang nói: thôi đếm giờ im lặng.
          _stopLiveIdle();
          setState(() => _liveText = words);
        }
      },
      onError: (error) {
        if (turn.isCompleted) return;
        turn.complete(null);
        if (error == DeviceVoiceIO.serverSttUnavailable && _liveOn(run)) {
          unawaited(
            _stopLive().then((_) {
              if (!mounted) return;
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text(AppStrings.of(context).voiceServerUnavailable),
                ),
              );
            }),
          );
        }
      },
    );
    if (!started && !turn.isCompleted) {
      _finishLiveTurn(turn);
      if (_liveOn(run)) {
        await _stopLive();
        if (mounted) _reportProblem(AppStrings.of(context).voiceUnavailable);
      }
      return '';
    }
    final words = await turn.future;
    _finishLiveTurn(turn);
    return words;
  }

  void _finishLiveTurn(Completer<String?> turn) {
    if (!identical(_liveTurn, turn)) return;
    _liveTurn = null;
    _liveListening = false;
  }

  Future<void> _liveAsk(String text, int run) async {
    _conversation.addUser(text);
    setState(() {
      _liveText = text;
      _livePhase = _LivePhase.thinking;
    });
    final AssistantCommand command;
    try {
      command = await _api.assistant(
        text,
        context: _assistantContext(),
        session: _conversation.sessionId,
      );
    } catch (error) {
      _conversation.removePendingUser(text);
      if (!_liveOn(run)) return;
      await _say('$error');
      return;
    }
    if (!_liveOn(run)) return;
    _conversation.addAssistant(
      command.reply,
      awaiting: command.awaiting,
      trip: command.pendingTrip,
      place: command.mentionedPlace,
    );
    // Hỏi thời tiết: app tự đọc số liệu trạm ngay sau đó, không đọc thêm câu
    // trả lời của AI (hai câu gần như trùng nhau, phải chờ lâu gấp đôi).
    final spoken =
        command.reply.isEmpty || command.action == AssistantAction.weatherAt
        ? Future<void>.value()
        : _say(command.reply);
    if (!command.isConversation) await _runAssistantCommand(command);
    await spoken;
  }

  /// Nghỉ giữa hai lượt nghe; tắt trợ lý thì thôi nghỉ ngay.
  Future<void> _restLive(Duration duration) {
    _endLiveRest();
    final done = _liveRestDone = Completer<void>();
    _liveRest = Timer(duration, () {
      if (!done.isCompleted) done.complete();
    });
    return done.future;
  }

  void _stopLiveIdle() {
    _liveIdle?.cancel();
    _liveIdle = null;
  }

  void _endLiveRest() {
    _liveRest?.cancel();
    _liveRest = null;
    final done = _liveRestDone;
    if (done != null && !done.isCompleted) done.complete();
  }

  /// Trợ lý hỏi một câu (đọc lên rồi mở khung để nghe câu trả lời).
  Future<void> _askFollowUp(
    String question,
    String awaiting, {
    Map<String, String>? trip,
  }) async {
    _conversation.addAssistant(question, awaiting: awaiting, trip: trip);
    if (_assistantOpen) return;
    // Hỏi ở khung nhỏ: người dùng vẫn thấy tuyến đường trên màn hình, chỉ
    // cần nói câu trả lời.
    final wasLive = _live;
    _enterLive(question);
    await _say(question);
    if (!wasLive) _runLive();
  }

  // ---------------------------------------------------------------------------
  // Dẫn đường từng bước
  // ---------------------------------------------------------------------------

  Stream<UserPosition> _pollPositions() async* {
    var warned = false;
    while (mounted && _nav != null) {
      final outcome = await _locations.locate(quick: true);
      if (!mounted || _nav == null) return;
      if (outcome.position != null) yield outcome.position!;
      // Bị chặn quyền vị trí: báo một lần bằng giọng, không chờ im lặng mãi.
      if (outcome.position == null &&
          !warned &&
          outcome.status.startsWith('permission_denied')) {
        warned = true;
        _reportProblem(_speech.locationUnavailable);
      }
      await Future<void>.delayed(const Duration(seconds: 3));
    }
  }

  /// Bắt đầu dẫn đường theo [route] (mặc định tuyến đang chọn).
  void _startNavigation([RainRoute? route, String? destinationOverride]) {
    final s = _speech;
    final panel = _routePanelKey.currentState;
    final chosen = route ?? panel?.selectedRoute ?? _rainPlan?.primary;
    if (chosen == null || !NavigationSession.canNavigate(chosen)) {
      _reportProblem(s.navNoRoute);
      return;
    }
    final dest = (destinationOverride?.trim().isNotEmpty == true)
        ? destinationOverride!.trim()
        : (panel?.destinationLabel ?? _searchedLabel ?? '');
    _beginSession(chosen, dest);
  }

  void _beginSession(
    RainRoute route,
    String destination, {
    bool rerouted = false,
    UserPosition? firstFix,
  }) {
    final s = _speech;
    setState(() {
      _nav = NavigationSession(
        route,
        destination: destination,
        vietnamese: s.isVi,
        rerouted: rerouted,
      );
      _navUpdate = null;
      _tab = 1;
      _selectedRouteId = route.id;
    });
    _conversation.clearAwaiting();
    // Cuộn lên thanh dẫn đường (trang có thể đang ở khung tìm đường).
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final banner = _navBannerKey.currentContext;
      if (banner != null && banner.mounted) {
        unawaited(
          Scrollable.ensureVisible(
            banner,
            duration: const Duration(milliseconds: 300),
          ),
        );
      }
    });
    if (firstFix != null) _onNavFix(firstFix);
    // Tìm lại đường thì giữ luồng GPS đang chạy: app có thể đang ở nền, lúc đó
    // Android không cho bật lại dịch vụ dẫn đường.
    if (_navSub != null) return;
    final positions = widget.navigationPositions ?? _livePositions;
    _navSub = positions().listen(
      _onNavFix,
      onError: (Object _) {
        // Dẫn đường nền lỗi (mất quyền…): chuyển sang hỏi vị trí 3 giây/lần.
        if (_nav == null || !_tracking) return;
        _tracking = false;
        unawaited(_navSub?.cancel());
        unawaited(_locations.stopTracking());
        _navSub = _pollPositions().listen(_onNavFix);
      },
    );
  }

  /// GPS khi dẫn đường: dịch vụ nền nếu máy hỗ trợ (vẫn chạy khi tắt màn
  /// hình), không thì hỏi vị trí 3 giây/lần.
  Stream<UserPosition> _livePositions() async* {
    final session = _nav;
    if (session == null) return;
    final s = AppStrings.of(context);
    final stopLabel = s.isVi ? 'THOÁT DẪN ĐƯỜNG' : 'EXIT NAVIGATION';
    final started = await _locations.startTracking(
      s.navNotificationTitle(session.destination),
      s.navWaitingGps,
      progress: 0,
      stopLabel: stopLabel,
    );
    if (!mounted || _nav == null) {
      if (started) unawaited(_locations.stopTracking());
      return;
    }
    if (started) {
      _tracking = true;
      _lastNotice = null;
      yield* _locations.trackedPositions(
        onStopFromNotification: () {
          if (mounted) _stopNavigation();
        },
      );
    } else {
      yield* _pollPositions();
    }
  }

  /// Dòng chữ trên thông báo dẫn đường nền.
  String _navNotice(NavUpdate update, AppStrings s) {
    final step = update.nextStep;
    final head = _rerouting
        ? s.navRerouting
        : switch (update.status) {
            NavStatus.offRoute => s.navOffRoute,
            NavStatus.wrongWay => s.navWrongWay,
            NavStatus.weakSignal => s.navWeakGps,
            NavStatus.arrived => s.navArrivedAt(_nav?.destination ?? ''),
            NavStatus.onRoute =>
              step == null
                  ? s.navKeepGoing
                  : '${update.toNextM == null ? '' : '${s.navDistance(update.toNextM!)} · '}'
                        '${s.isVi || step.textEn.isEmpty ? step.text : step.textEn}',
          };
    return '$head\n${s.navRemaining(update.remainingM, update.remainingSeconds)}';
  }

  void _onNavFix(UserPosition fix) {
    final session = _nav;
    if (session == null || !mounted) return;
    final update = session.update(fix);
    setState(() {
      _navUpdate = update;
      _userPosition = fix;
      _userPositionAt = DateTime.now();
    });
    if (_tracking) {
      final s = AppStrings.of(context);
      final arrival = ActiveNavigationOverlay.formatArrivalClock(
        DateTime.now(),
        update.remainingSeconds,
      );
      final baseNotice = _navNotice(update, s);
      final notice = s.isVi
          ? '$baseNotice • Đến lúc $arrival'
          : '$baseNotice • Arrive $arrival';
      final progressPct = (update.progress * 100).round().clamp(0, 100);
      final title = s.navNotificationTitle(session.destination);
      final noticeKey = '$title|$notice|$progressPct';
      if (noticeKey != _lastNotice) {
        _lastNotice = noticeKey;
        unawaited(
          _locations.updateTracking(
            title,
            notice,
            progress: progressPct,
            stopLabel: s.isVi ? 'THOÁT DẪN ĐƯỜNG' : 'EXIT NAVIGATION',
          ),
        );
      }
    }
    // Đang trò chuyện hoặc đã tắt loa dẫn đường thì không đọc chen.
    if (update.announcements.isNotEmpty && !_assistantOpen && !_navMuted) {
      unawaited(_say(update.announcements.join(' ')));
    }
    if (update.arrived) {
      final s = AppStrings.of(context);
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(
          SnackBar(content: Text(s.navArrivedAt(session.destination))),
        );
      _stopNavigation(speak: false);
      return;
    }
    if (update.needsReroute) unawaited(_reroute(fix));
  }

  void _stopNavigationState() {
    _navSub?.cancel();
    _navSub = null;
    if (_tracking) unawaited(_locations.stopTracking());
    _tracking = false;
    _lastNotice = null;
    _nav = null;
    _navUpdate = null;
    _rerouting = false;
    _navMuted = false;
  }

  Future<void> _searchPlaces(String raw) async {
    final query = raw.trim();
    if (query.length < 2) return;
    setState(() {
      _placeSearching = true;
      _placeQuery = query;
      _placeSearchError = null;
      _selectedPlace = null;
    });
    try {
      final rawList = await _api.geocode(query, near: _userPosition?.point);
      if (!mounted) return;
      final parsed = [
        for (final item in rawList) ?MapPlaceResult.tryParse(item),
      ];
      setState(() {
        _placeSearching = false;
        _placeResults = parsed;
        if (parsed.isEmpty) {
          _placeSearchError = AppStrings.of(context).isVi
              ? 'Không tìm thấy địa điểm khớp "$query".'
              : 'No places found for "$query".';
        } else if (parsed.length == 1) {
          _selectedPlace = parsed.first;
          _searchedPoint = parsed.first.point;
          _searchedLabel = parsed.first.title;
        } else {
          _searchedPoint = parsed.first.point;
          _searchedLabel = parsed.first.title;
        }
      });
      if (parsed.length == 1) {
        unawaited(_previewRouteToPlace(parsed.first));
      }
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _placeSearching = false;
        _placeSearchError = '$error';
      });
    }
  }

  void _clearPlaceSearch() {
    _placeSearchController.clear();
    setState(() {
      _placeSearching = false;
      _placeQuery = '';
      _placeResults = const [];
      _selectedPlace = null;
      _placeSearchError = null;
      _searchedPoint = null;
      _searchedLabel = null;
    });
  }

  void _selectPlace(MapPlaceResult place) {
    setState(() {
      _selectedPlace = place;
      _searchedPoint = place.point;
      _searchedLabel = place.title;
    });
    unawaited(_previewRouteToPlace(place));
  }

  /// Vẽ ngay vạch chỉ đường xem trước trên bản đồ khi người dùng vừa chọn điểm đến.
  Future<void> _previewRouteToPlace(MapPlaceResult place) async {
    final token = ++_previewRouteToken;
    final origin = await _freshPosition(automatic: true);
    if (!mounted || token != _previewRouteToken || origin == null) return;
    try {
      final plan = await _api.rainRoute(
        origin.point,
        place.point,
        'motorcycle',
        null,
      );
      if (!mounted || token != _previewRouteToken) return;
      setState(() {
        _rainPlan = plan;
        _selectedRouteId = plan.primary.id;
        _previewedPlacePoint = place.point;
      });
    } catch (_) {
      // Lỗi mạng/routing tạm thời: vẫn giữ ghim điểm đến, người dùng có thể bấm Chỉ đường để thử lại.
    }
  }

  Future<void> _directionsToPlace(
    MapPlaceResult place, {
    bool startNow = false,
  }) async {
    // Nếu đã vẽ sẵn tuyến xem trước cho đúng điểm đến này và người dùng bấm Bắt đầu:
    // vào dẫn đường ngay lập tức để vạch chỉ đường không bị nhấp nháy hay mất.
    final cachedPlan = _rainPlan;
    if (startNow && cachedPlan != null && _previewedPlacePoint == place.point) {
      setState(() {
        _selectedPlace = null;
        _placeResults = const [];
        _searchedPoint = place.point;
        _searchedLabel = place.title;
      });
      _startNavigation(cachedPlan.primary, place.title);
      return;
    }
    final panel = await _onTab(1, _routePanelKey);
    if (panel == null || !mounted) return;
    setState(() {
      _selectedPlace = null;
      _placeResults = const [];
      _searchedPoint = place.point;
      _searchedLabel = place.title;
    });
    final plan = await panel.planToPlace(
      label: place.label,
      point: place.point,
    );
    if (!mounted) return;
    if (plan != null) {
      setState(() {
        _rainPlan = plan;
        _selectedRouteId = plan.primary.id;
        _previewedPlacePoint = place.point;
      });
    }
    if (startNow && plan != null) {
      _startNavigation(plan.primary, place.title);
    } else if (plan != null) {
      final ctx = _routeMapKey.currentContext;
      if (ctx != null && ctx.mounted) {
        unawaited(
          Scrollable.ensureVisible(
            ctx,
            duration: const Duration(milliseconds: 250),
            alignment: 0.05,
          ),
        );
      }
    }
  }

  void _stopNavigation({bool speak = true}) {
    if (_nav == null) return;
    setState(_stopNavigationState);
    if (speak) unawaited(_voice.stopSpeaking());
  }

  /// Đi sai đường: tìm lại tuyến từ [fix] tới cùng nơi đến rồi dẫn tiếp.
  /// [manual]: người dùng bảo "tìm đường khác" — bỏ qua thời gian chờ và
  /// ưu tiên tuyến khác hẳn tuyến đang đi.
  Future<void> _reroute(UserPosition fix, {bool manual = false}) async {
    if (_rerouting) return;
    final now = DateTime.now();
    if (!manual &&
        _lastReroute != null &&
        now.difference(_lastReroute!) < _rerouteCooldown) {
      return;
    }
    final old = _nav;
    final destination =
        old?.destination ?? _routePanelKey.currentState?.destinationLabel ?? '';
    setState(() {
      _rerouting = true;
      _lastReroute = now;
    });
    final panel = _nav == null
        ? await _onTab(1, _routePanelKey)
        : _routePanelKey.currentState;
    RainPlan? plan;
    String? problem;
    if (panel != null) {
      final result = await panel.rerouteFrom(fix);
      plan = result.plan;
      problem = result.problem;
    } else if (old != null && old.route.geometry.isNotEmpty) {
      try {
        plan = await _api.rainRoute(
          fix.point,
          old.route.geometry.last,
          'motorcycle',
          null,
        );
      } catch (error) {
        problem = '$error';
      }
    }
    if (!mounted) return;
    setState(() => _rerouting = false);
    if (plan == null) {
      _reportProblem(problem);
      return;
    }
    var route = plan.primary;
    if (manual && old != null) {
      // Chọn tuyến trùng ít nhất với tuyến đang đi.
      final ranked = [...plan.routes]
        ..sort(
          (a, b) => NavigationSession.overlap(
            a,
            old.route,
          ).compareTo(NavigationSession.overlap(b, old.route)),
        );
      route = ranked.first;
      if (NavigationSession.overlap(route, old.route) > .9) {
        _reportProblem(_speech.navNoAlternative);
      }
      panel?.selectRoute(route);
    }
    if (old != null || _nav != null) {
      setState(() {
        _rainPlan = plan;
        _selectedRouteId = route.id;
      });
      _beginSession(route, destination, rerouted: true, firstFix: fix);
    } else {
      await _askFollowUp(_speech.navAskStart(route), 'confirm_nav');
    }
  }

  /// "Tìm đường khác" khi chưa dẫn đường: đổi sang tuyến khác trong kết quả.
  Future<void> _alternativeRoute() async {
    final s = _speech;
    final panel = await _onTab(1, _routePanelKey);
    final plan = panel?.plan, current = panel?.selectedRoute;
    if (panel == null || plan == null || current == null) {
      _reportProblem(s.navNoRoute);
      return;
    }
    final others = plan.routes.where((r) => r.id != current.id).toList()
      ..sort(
        (a, b) => NavigationSession.overlap(
          a,
          current,
        ).compareTo(NavigationSession.overlap(b, current)),
      );
    if (others.isEmpty ||
        NavigationSession.overlap(others.first, current) > .9) {
      _reportProblem(s.navNoAlternative);
      return;
    }
    panel.selectRoute(others.first);
    await _askFollowUp(
      '${s.navAlternative(others.first)} ${s.isVi ? 'Bạn muốn bắt đầu dẫn đường không?' : 'Start navigation?'}',
      'confirm_nav',
    );
  }

  /// Chuyển tab rồi chờ khung mới dựng xong để gọi vào nó.
  Future<T?> _onTab<T extends State>(int tab, GlobalKey<T> key) async {
    if (_tab != tab) setState(() => _tab = tab);
    for (var i = 0; i < 10 && key.currentState == null; i++) {
      await WidgetsBinding.instance.endOfFrame;
      if (!mounted) return null;
    }
    return key.currentState;
  }

  /// Lệnh giọng nói không làm được: hiện và đọc lý do.
  void _reportProblem(String? problem, {bool english = false}) {
    if (problem == null || problem.isEmpty || !mounted) return;
    // Người dùng nói tiếng Anh: báo lỗi bằng tiếng Anh.
    if (english) problem = problemInEnglish(problem);
    // Lưu cả câu báo lỗi vào cuộc trò chuyện: mở lại khung vẫn thấy.
    _conversation.addAssistant(problem);
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(problem)));
    unawaited(_say(problem));
  }

  Future<void> _runAssistantCommand(AssistantCommand command) async {
    // Trả lời bằng tiếng người dùng vừa nói, không theo ngôn ngữ của app.
    final english = looksEnglish(command.reply);
    _spokenEnglish = english;
    final speech = _speech;
    switch (command.action) {
      case AssistantAction.rainRoute:
        final panel = await _onTab(1, _routePanelKey);
        if (panel == null) return;
        final panelContext = _routePanelKey.currentContext;
        if (panelContext != null && panelContext.mounted) {
          unawaited(
            Scrollable.ensureVisible(
              panelContext,
              duration: const Duration(milliseconds: 300),
              alignment: .05,
            ),
          );
        }
        // Trợ lý tự chọn giờ khởi hành người dùng nói rồi tự tìm đường:
        // người dùng không phải bấm gì thêm.
        final departure = command.departureFrom(DateTime.now());
        final problem = await panel.planByVoice(
          origin: command.origin,
          destination: command.destination,
          departure: departure,
        );
        if (!mounted) return;
        if (problem != null && panel.missingOrigin) {
          // Không lấy được GPS: hỏi người dùng đang ở đâu, nhớ nơi đến và giờ
          // đi, người dùng chỉ cần nói tên nơi là tìm đường tiếp.
          await _askFollowUp(
            speech.assistantAskOrigin(command.destination),
            'origin',
            trip: {
              'origin': '',
              'destination': command.destination,
              'depart_minutes': '${command.departMinutes}',
            },
          );
        } else if (problem != null) {
          _reportProblem(problem, english: english);
        } else if (panel.selectedRoute case final route?) {
          if (_nav != null) _stopNavigation(speak: false);
          final s = speech;
          if (departure == null) {
            // Tìm được tuyến: tóm tắt rồi hỏi có dẫn đường không.
            await _askFollowUp(s.navAskStart(route), 'confirm_nav');
          } else {
            // Đi sau: tóm tắt tuyến theo dự báo lúc khởi hành, đến giờ mới dẫn đường.
            final summary = s.navScheduled(route, departure);
            _conversation.addAssistant(summary);
            await _say(summary);
          }
        }
      case AssistantAction.weatherAt:
        final panel = await _onTab(0, _weatherPanelKey);
        final problem = await panel?.showWeatherFor(command.place);
        if (!mounted || panel == null) return;
        if (problem != null) {
          _reportProblem(problem, english: english);
          return;
        }
        // Đọc luôn kết quả: người dùng không phải nhìn màn hình.
        final summary = panel.voiceSummary(english: english);
        if (summary != null) {
          _conversation.addAssistant(summary);
          await _say(summary);
        }
      case AssistantAction.openTab:
        final index = const {
          'weather': 0,
          'map': 1,
          'alerts': 2,
          'settings': 3,
        }[command.tab];
        if (index != null) setState(() => _tab = index);
      case AssistantAction.locateMe:
        setState(() => _tab = 1);
        final fix = await _locate();
        // Hỏi bằng giọng thì báo bằng giọng khi không định vị được.
        if (fix == null && mounted && _locationOutcome?.position == null) {
          _reportProblem(speech.locationUnavailable);
        }
      case AssistantAction.answer:
        break;
      case AssistantAction.navStart:
        if (_nav == null) _startNavigation();
      case AssistantAction.navStop:
        _stopNavigation(speak: false);
      case AssistantAction.reroute:
        if (_nav != null) {
          final fix = _navUpdate?.position ?? await _freshPosition();
          if (fix == null) {
            if (mounted) {
              _reportProblem(speech.locationUnavailable);
            }
            return;
          }
          await _reroute(fix, manual: true);
        } else {
          await _alternativeRoute();
        }
    }
  }

  Future<void> _openStation(Station station) async {
    await Navigator.push(
      context,
      MaterialPageRoute<void>(
        builder: (_) => StationDetailScreen(
          station: station,
          api: _api,
          autoRefresh: widget.autoRefresh,
        ),
      ),
    );
  }

  Future<void> _previewStation(Station station) async {
    setState(() => _selectedId = station.id);
    final chosen = await showModalBottomSheet<Station>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (sheetContext) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: .76,
        minChildSize: .45,
        maxChildSize: .94,
        builder: (_, controller) => SingleChildScrollView(
          controller: controller,
          padding: const EdgeInsets.fromLTRB(22, 0, 22, 28),
          child: ValueListenableBuilder<List<Station>>(
            valueListenable: _stationsSignal,
            builder: (_, devices, _) {
              final matches = devices.where((e) => e.id == station.id);
              final current = matches.isEmpty ? station : matches.first;
              return StationQuickView(
                station: current,
                onDetails: () => Navigator.pop(sheetContext, current),
              );
            },
          ),
        ),
      ),
    );
    if (mounted && chosen != null) await _openStation(chosen);
  }

  @override
  Widget build(BuildContext context) {
    // Đang dẫn đường thì không chen màn hình cập nhật vào giữa chừng.
    UpdateGate.paused = _nav != null;
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    final disableAnimations = MediaQuery.disableAnimationsOf(context);
    final online = _stations.where((e) => e.online).length;
    // Trạm "đang nóng": còn gửi số đo và mức cảnh báo > an toàn (trạm đã tắt không tính).
    final hot = _stations
        // Chỉ trạm thật, khớp danh sách cảnh báo (máy chủ bỏ trạm mô phỏng).
        .where(
          (e) =>
              !e.isVirtual &&
              e.online &&
              (e.latest?.level ?? -1) >= kAlertLevel,
        )
        .length;

    final fullScreenNav = _nav != null && _tab == 1;

    return Listener(
      behavior: HitTestBehavior.translucent,
      onPointerDown: (_) {
        if (_wakeAllowed &&
            _wakeEnabled &&
            _wakeState == WakeListenState.blocked) {
          // Chạm bất kỳ đâu: nghe lại nếu đã có quyền, không hỏi quyền nữa.
          _retryWake(ask: false);
        }
      },
      child: Scaffold(
        appBar: fullScreenNav
            ? null
            : AppBar(
                titleSpacing: 14,
                title: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      padding: const EdgeInsets.all(7),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                          colors: [hw.blue, hw.turquoise],
                        ),
                        borderRadius: BorderRadius.circular(11),
                        boxShadow: [
                          BoxShadow(
                            color: hw.blue.withValues(alpha: 0.28),
                            blurRadius: 10,
                            offset: const Offset(0, 3),
                          ),
                        ],
                      ),
                      child: const Icon(
                        Icons.wb_sunny_outlined,
                        color: Colors.white,
                        size: 19,
                      ),
                    ),
                    const SizedBox(width: 9),
                    Flexible(
                      child: Text(
                        'HeatWatch',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          fontWeight: FontWeight.w800,
                          fontSize: 20,
                          color: hw.ink,
                        ),
                      ),
                    ),
                  ],
                ),
                actions: [
                  IconButton(
                    constraints: const BoxConstraints(
                      minWidth: 36,
                      minHeight: 36,
                    ),
                    padding: EdgeInsets.zero,
                    onPressed: _refreshing ? null : _load,
                    icon: const Icon(Icons.refresh, size: 21),
                    tooltip: s.refreshDataTooltip,
                  ),
                  const SizedBox(width: 4),
                ],
              ),
        body: Stack(
          fit: StackFit.expand,
          children: [
            Offstage(
              offstage: fullScreenNav,
              child: SkyBackdrop(
                child: SafeArea(
                  child: Column(
                    children: [
                      SizedBox(
                        height: 2,
                        child: _refreshing && !_loading
                            ? const LinearProgressIndicator(minHeight: 2)
                            : null,
                      ),
                      Expanded(
                        child: RefreshIndicator(
                          onRefresh: _load,
                          child: SingleChildScrollView(
                            // Mỗi tab có thanh cuộn riêng: chuyển tab là mở tab mới từ
                            // đầu trang, không theo vị trí cuộn của tab cũ.
                            key: ValueKey('tab-$_tab'),
                            physics: const AlwaysScrollableScrollPhysics(),
                            // Chừa chỗ dưới cùng cho nút trợ lý nổi (56 + lề 16) để
                            // nút không che nội dung cuối trang (thẻ tuyến đường).
                            padding: const EdgeInsets.fromLTRB(18, 12, 18, 96),
                            child: Center(
                              child: ConstrainedBox(
                                constraints: const BoxConstraints(
                                  maxWidth: 1000,
                                ),
                                child: AnimatedSwitcher(
                                  duration: disableAnimations
                                      ? Duration.zero
                                      : const Duration(milliseconds: 220),
                                  switchInCurve: Curves.easeOutCubic,
                                  child: Column(
                                    key: ValueKey(_tab),
                                    crossAxisAlignment:
                                        CrossAxisAlignment.stretch,
                                    children: [
                                      // Tab Thời tiết và Cài đặt không có tiêu đề trang.
                                      if (_tab != 0 && _tab != 3) ...[
                                        Text(
                                          s.headingForTab(_tab),
                                          style: Theme.of(context)
                                              .textTheme
                                              .headlineMedium
                                              ?.copyWith(fontSize: 26),
                                        ),
                                        const SizedBox(height: 4),
                                        Text(
                                          s.subtitleForTab(_tab),
                                          style: TextStyle(
                                            fontSize: 13,
                                            color: hw.muted,
                                          ),
                                        ),
                                        const SizedBox(height: 18),
                                      ],
                                      if (_error != null &&
                                          _tab != 3 &&
                                          (_tab != 0 || _stations.isEmpty))
                                        Padding(
                                          padding: const EdgeInsets.only(
                                            bottom: 14,
                                          ),
                                          child: MessageCard(
                                            title: s.serverConnectFailedTitle,
                                            message: _error!,
                                            onRetry: _load,
                                          ),
                                        ),
                                      if (_tab == 0)
                                        WeatherPanel(
                                          key: _weatherPanelKey,
                                          api: _api,
                                          stations: _stations,
                                          onLocate: _freshPosition,
                                          autoRefresh: widget.autoRefresh,
                                          onLocationSelected: (point, label) {
                                            setState(() {
                                              _searchedPoint = point;
                                              _searchedLabel = label;
                                            });
                                          },
                                          onLocationCleared: () {
                                            setState(() {
                                              _searchedPoint = null;
                                              _searchedLabel = null;
                                            });
                                          },
                                        )
                                      else if (_tab == 3)
                                        SettingsPanel(
                                          serverUrl: _api.baseUrl,
                                          onOpenServerSettings: _settings,
                                          api: _api,
                                          account: _account,
                                          wakeWord: _wakeAllowed
                                              ? _wakeEnabled
                                              : null,
                                          onWakeWordChanged: _setWakeWord,
                                          wakeState: _wakeState,
                                          onRetryWake: _retryWake,
                                        )
                                      else if (_tab == 1)
                                        _mapSummary(hw, s, online, hot)
                                      else
                                        _summary(hw, s, online, hot),
                                      if (_syncedAt != null &&
                                          _tab != 3 &&
                                          _tab != 0)
                                        Padding(
                                          padding: const EdgeInsets.only(
                                            top: 10,
                                          ),
                                          child: Row(
                                            children: [
                                              Icon(
                                                Icons.sync,
                                                size: 13,
                                                color: hw.muted,
                                              ),
                                              const SizedBox(width: 5),
                                              Expanded(
                                                child: Text(
                                                  s.syncedLabel(
                                                    _syncedAt,
                                                    _error != null,
                                                  ),
                                                  style: TextStyle(
                                                    fontSize: 11,
                                                    color: hw.muted,
                                                  ),
                                                ),
                                              ),
                                            ],
                                          ),
                                        ),
                                      if (_tab == 0 || _tab == 3)
                                        const SizedBox.shrink()
                                      else if (_loading)
                                        const Padding(
                                          padding: EdgeInsets.all(48),
                                          child: Center(
                                            child: CircularProgressIndicator(),
                                          ),
                                        )
                                      else if (_tab == 1)
                                        ..._mapContent(hw, s)
                                      else
                                        ..._alertContent(hw, s),
                                    ],
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            if (fullScreenNav)
              Positioned.fill(
                child: ActiveNavigationOverlay(
                  key: _navBannerKey,
                  destination: _nav!.destination,
                  update: _navUpdate,
                  rerouting: _rerouting,
                  muted: _navMuted,
                  fallbackRoute: _nav!.route,
                  onToggleMute: () {
                    setState(() => _navMuted = !_navMuted);
                    if (_navMuted) unawaited(_voice.stopSpeaking());
                  },
                  onRecenter: () => setState(() => _recenterSignal++),
                  onStop: _stopNavigation,
                  onReroute: () async {
                    final fix = _navUpdate?.position ?? await _freshPosition();
                    if (fix != null && mounted) {
                      await _reroute(fix, manual: true);
                    }
                  },
                  map: StationMap(
                    stations: _stations,
                    selectedId: _selectedId,
                    loadTiles: widget.loadMapTiles,
                    tileProvider: widget.mapTileProvider,
                    onSelect: _previewStation,
                    userPosition: _userPosition,
                    routePlan: _rainPlan,
                    selectedRouteId: _selectedRouteId,
                    navigating: true,
                    navRoute: _nav!.route,
                    navPosition: _navUpdate?.position.point,
                    fullScreen: true,
                    recenterSignal: _recenterSignal,
                  ),
                ),
              ),
          ],
        ),
        floatingActionButtonLocation: _live
            ? FloatingActionButtonLocation.centerFloat
            : FloatingActionButtonLocation.endFloat,
        floatingActionButton: Padding(
          padding: EdgeInsets.only(bottom: fullScreenNav ? 86 : 0),
          child: _live
              ? _LiveBar(
                  phase: _livePhase,
                  text: _liveText,
                  strings: s,
                  onOpen: _openVoiceAssistant,
                  onClose: () => unawaited(_stopLive()),
                )
              : FloatingActionButton(
                  key: const ValueKey('voice-assistant'),
                  tooltip: _wakeEnabled && _wakeState == WakeListenState.blocked
                      ? s.wakeBlocked
                      : s.voiceTooltip,
                  onPressed: _openVoiceAssistant,
                  shape: const CircleBorder(),
                  backgroundColor: Colors.transparent,
                  foregroundColor: Colors.white,
                  elevation: 6,
                  // Câu gọi bị chặn micro: dấu micro gạch trên nút trợ lý.
                  child: Badge(
                    key: const ValueKey('wake-blocked-badge'),
                    isLabelVisible:
                        _wakeEnabled && _wakeState == WakeListenState.blocked,
                    label: const Icon(
                      Icons.mic_off,
                      size: 10,
                      color: Colors.white,
                    ),
                    child: const AssistantAvatar(showMic: true),
                  ),
                ),
        ),
        bottomNavigationBar: fullScreenNav
            ? null
            : Container(
                decoration: BoxDecoration(
                  border: Border(top: BorderSide(color: hw.cardBorder)),
                ),
                child: NavigationBar(
                  selectedIndex: _tab,
                  onDestinationSelected: (value) =>
                      setState(() => _tab = value),
                  destinations: [
                    NavigationDestination(
                      icon: const Icon(Icons.wb_cloudy_outlined),
                      selectedIcon: const Icon(Icons.wb_cloudy),
                      label: s.tabWeather,
                    ),
                    NavigationDestination(
                      icon: const Icon(Icons.map_outlined),
                      selectedIcon: const Icon(Icons.map),
                      label: s.tabMap,
                    ),
                    NavigationDestination(
                      icon: Badge(
                        // Chỉ đếm trạm đang nóng, không đếm số bản tin cũ trong danh sách.
                        isLabelVisible: hot > 0,
                        label: Text('$hot'),
                        child: const Icon(Icons.notifications_outlined),
                      ),
                      selectedIcon: Badge(
                        // Chỉ đếm trạm đang nóng, không đếm số bản tin cũ trong danh sách.
                        isLabelVisible: hot > 0,
                        label: Text('$hot'),
                        child: const Icon(Icons.notifications),
                      ),
                      label: s.tabAlerts,
                    ),
                    NavigationDestination(
                      icon: const Icon(Icons.settings_outlined),
                      selectedIcon: const Icon(Icons.settings),
                      label: s.tabSettings,
                    ),
                  ],
                ),
              ),
      ),
    );
  }

  Widget _summary(HeatWatchColors hw, AppStrings s, int online, int hot) =>
      Container(
        padding: const EdgeInsets.all(22),
        decoration: skyPanelDecoration(hw),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(7),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: const Icon(
                    Icons.hub_outlined,
                    color: Color(0xFF99F6E4),
                    size: 18,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: Text(
                    s.networkBannerLabel(_loading, _error != null),
                    style: const TextStyle(
                      color: Color(0xFFE5F0FF),
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 1,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Text(
              s.stationCountHeadline(
                _stations.length,
                _loading,
                _error != null && _stations.isEmpty,
              ),
              style: const TextStyle(
                color: Colors.white,
                fontSize: 40,
                fontWeight: FontWeight.w700,
                letterSpacing: -1.4,
              ),
            ),
            const SizedBox(height: 14),
            Wrap(
              spacing: 10,
              runSpacing: 8,
              children: [
                _heroChip(
                  '●  ${s.activeCountText(online)}',
                  const Color(0xFF99F6E4),
                ),
                _heroChip(
                  '●  ${s.warningCountText(hot)}',
                  const Color(0xFFFDE68A),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              s.autoSyncNote,
              style: const TextStyle(color: Color(0xFFD5E9FF), fontSize: 11),
            ),
          ],
        ),
      );

  Widget _heroChip(String text, Color color) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 6),
    decoration: BoxDecoration(
      color: Colors.white.withValues(alpha: 0.14),
      borderRadius: BorderRadius.circular(999),
    ),
    child: Text(
      text,
      style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w700),
    ),
  );

  Widget _mapSummary(HeatWatchColors hw, AppStrings s, int online, int hot) =>
      Wrap(
        spacing: 8,
        runSpacing: 8,
        children: [
          Chip(
            visualDensity: VisualDensity.compact,
            avatar: Icon(Icons.memory, size: 16, color: hw.blue),
            label: Text(s.devicesCountChip(_stations.length, _loading)),
          ),
          Chip(
            visualDensity: VisualDensity.compact,
            avatar: Icon(Icons.wifi, size: 16, color: hw.safe),
            label: Text(s.onlineChip(online)),
          ),
          if (hot > 0)
            Chip(
              visualDensity: VisualDensity.compact,
              avatar: Icon(
                Icons.warning_amber_rounded,
                size: 16,
                color: hw.caution,
              ),
              label: Text(s.warningCountText(hot)),
            ),
        ],
      );

  /// Lọc danh sách điểm đo theo tên/mã thiết bị và trạng thái.
  List<Station> _filteredStations() => _stations.where((e) {
    final matchesQuery = '${e.name} ${e.id}'.toLowerCase().contains(
      _query.trim().toLowerCase(),
    );
    final matchesFilter = switch (_filter) {
      _StationFilter.all => true,
      _StationFilter.online => e.online,
      _StationFilter.warning => (e.latest?.level ?? -1) >= kAlertLevel,
    };
    return matchesQuery && matchesFilter;
  }).toList();

  /// Ô tìm điểm đo theo tên hoặc mã thiết bị và bộ lọc trạng thái.
  List<Widget> _stationSearch(AppStrings s) => [
    TextField(
      controller: _searchController,
      onChanged: (value) => setState(() => _query = value),
      decoration: InputDecoration(
        prefixIcon: const Icon(Icons.search),
        labelText: s.searchStationsLabel,
        suffixIcon: _query.isNotEmpty
            ? IconButton(
                tooltip: s.isVi ? 'Xóa tìm kiếm' : 'Clear search',
                onPressed: () {
                  _searchController.clear();
                  setState(() => _query = '');
                },
                icon: const Icon(Icons.close, size: 18),
              )
            : null,
      ),
    ),
    const SizedBox(height: 10),
    Wrap(
      spacing: 8,
      runSpacing: 6,
      children: [
        for (final (filter, label) in [
          (_StationFilter.all, s.filterAll),
          (_StationFilter.online, s.filterOnline),
          (_StationFilter.warning, s.filterWarning),
        ])
          ChoiceChip(
            label: Text(label),
            selected: _filter == filter,
            onSelected: (_) => setState(() => _filter = filter),
          ),
      ],
    ),
    const SizedBox(height: 12),
  ];

  Widget _miniPill(
    HeatWatchColors hw,
    IconData icon,
    String text,
    Color iconColor,
  ) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
    decoration: BoxDecoration(
      color: hw.subtleSurface,
      borderRadius: BorderRadius.circular(10),
      border: Border.all(color: hw.cardBorder),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 14, color: iconColor),
        const SizedBox(width: 5),
        Text(
          text,
          style: TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: hw.ink,
          ),
        ),
      ],
    ),
  );

  Widget _quickRouteBar(HeatWatchColors hw, AppStrings s, RainPlan plan) {
    final selected = plan.routeById(_selectedRouteId) ?? plan.primary;
    final canStart = NavigationSession.canNavigate(selected);
    String fmtDuration(double seconds) {
      final mins = (seconds / 60).round();
      if (mins < 60) return s.isVi ? '$mins phút' : '$mins min';
      final h = mins ~/ 60;
      final m = mins % 60;
      return s.isVi ? '${h}g ${m}p' : '${h}h ${m}m';
    }

    String fmtDistance(double km) =>
        km < 1 ? '${(km * 1000).round()} m' : '${km.toStringAsFixed(1)} km';

    return Container(
      key: const ValueKey('quick-route-bar'),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: hw.subtleSurface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: hw.cardBorder),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.08),
            blurRadius: 12,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (plan.routes.length > 1) ...[
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  for (var i = 0; i < plan.routes.length; i++)
                    Padding(
                      padding: EdgeInsets.only(
                        right: i + 1 < plan.routes.length ? 8 : 0,
                      ),
                      child: ChoiceChip(
                        selected: plan.routes[i].id == selected.id,
                        showCheckmark: false,
                        avatar: Container(
                          width: 10,
                          height: 10,
                          decoration: BoxDecoration(
                            color: routeRiskColor(plan.routes[i].heatRisk),
                            shape: BoxShape.circle,
                          ),
                        ),
                        label: Text(
                          '${s.isVi ? 'Tuyến' : 'Route'} ${i + 1} · ${fmtDuration(plan.routes[i].durationSeconds)} (${fmtDistance(plan.routes[i].distanceKm)})',
                          style: const TextStyle(
                            fontSize: 12.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        onSelected: (_) {
                          setState(() => _selectedRouteId = plan.routes[i].id);
                          _routePanelKey.currentState?.selectRoute(
                            plan.routes[i],
                          );
                        },
                      ),
                    ),
                ],
              ),
            ),
            const SizedBox(height: 10),
          ],
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '${fmtDuration(selected.durationSeconds)} · ${fmtDistance(selected.distanceKm)}',
                      style: TextStyle(
                        fontSize: 15.5,
                        fontWeight: FontWeight.w800,
                        color: hw.ink,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      selected.peakHeat != null
                          ? (s.isVi
                                ? 'Nóng nhất tuyến: ${selected.peakHeat!.toStringAsFixed(1)} °C'
                                : 'Peak heat: ${selected.peakHeat!.toStringAsFixed(1)} °C')
                          : (s.isVi
                                ? 'Sẵn sàng dẫn đường'
                                : 'Ready to navigate'),
                      style: TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                        color: routeRiskColor(selected.heatRisk),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 10),
              FilledButton.icon(
                key: const ValueKey('quick-route-start-btn'),
                onPressed: canStart
                    ? () => _startNavigation(selected, _searchedLabel)
                    : null,
                icon: const Icon(Icons.navigation_rounded, size: 18),
                label: Text(
                  s.isVi ? 'Bắt đầu' : 'Start',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFF0F766E),
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 18,
                    vertical: 12,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  List<Widget> _mapContent(HeatWatchColors hw, AppStrings s) => [
    const SizedBox(height: 12),
    MapPlaceSearchBar(
      controller: _placeSearchController,
      searching: _placeSearching,
      onSubmitted: _searchPlaces,
      onClear: _clearPlaceSearch,
    ),
    if (_placeSearchError != null)
      Padding(
        padding: const EdgeInsets.only(top: 8),
        child: Text(
          _placeSearchError!,
          style: TextStyle(fontSize: 12.5, color: hw.danger),
        ),
      ),
    const SizedBox(height: 10),
    StationMap(
      key: _routeMapKey,
      stations: _stations,
      selectedId: _selectedId,
      loadTiles: widget.loadMapTiles,
      tileProvider: widget.mapTileProvider,
      onSelect: _previewStation,
      userPosition: _userPosition,
      focusPoint: _searchedPoint,
      focusLabel: _searchedLabel,
      searchPins: [
        for (final p in _placeResults) (point: p.point, label: p.title),
      ],
      onSearchPinTap: (index) {
        if (index >= 0 && index < _placeResults.length) {
          _selectPlace(_placeResults[index]);
        }
      },
      routePlan: _rainPlan,
      selectedRouteId: _selectedRouteId,
      navigating: _nav != null,
      navRoute: _nav?.route,
      navPosition: _navUpdate?.position.point,
      locating: _locating,
      onLocate: () {
        unawaited(_locate());
      },
    ),
    if (_selectedPlace != null)
      Padding(
        padding: const EdgeInsets.only(top: 10),
        child: PlacePreviewCard(
          place: _selectedPlace!,
          userPoint: _userPosition?.point,
          stations: _stations,
          onDirections: () =>
              unawaited(_directionsToPlace(_selectedPlace!, startNow: false)),
          onStart: () =>
              unawaited(_directionsToPlace(_selectedPlace!, startNow: true)),
          onClose: _clearPlaceSearch,
          onBackToResults: _placeResults.length > 1
              ? () => setState(() => _selectedPlace = null)
              : null,
        ),
      )
    else if (_placeResults.isNotEmpty)
      Padding(
        padding: const EdgeInsets.only(top: 10),
        child: PlaceSearchResultsCard(
          query: _placeQuery,
          results: _placeResults,
          userPoint: _userPosition?.point,
          onSelectPlace: _selectPlace,
          onDirections: (p) =>
              unawaited(_directionsToPlace(p, startNow: false)),
          onStart: (p) => unawaited(_directionsToPlace(p, startNow: true)),
          onClose: _clearPlaceSearch,
        ),
      )
    else if (_rainPlan != null && _nav == null)
      Padding(
        padding: const EdgeInsets.only(top: 10),
        child: _quickRouteBar(hw, s, _rainPlan!),
      ),
    if (_locating || _locationOutcome != null)
      Padding(
        padding: const EdgeInsets.symmetric(vertical: 10),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
          decoration: BoxDecoration(
            color: hw.subtleSurface,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: hw.cardBorder),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                _locating
                    ? s.locatingStatus
                    : s.locationOutcomeMessage(_locationOutcome!),
                style: TextStyle(fontSize: 12, color: hw.ink),
              ),
              if (_locationOutcome?.status == 'permission_denied_forever' ||
                  _locationOutcome?.position?.precise == false)
                TextButton(
                  onPressed: _locations.openSettings,
                  child: Text(s.openLocationSettings),
                ),
            ],
          ),
        ),
      ),
    const SizedBox(height: 12),
    RainRoutePanel(
      key: _routePanelKey,
      api: _api,
      defaultOrigin: _userPosition,
      onPlan: (plan) {
        if (plan == null && _nav != null) return;
        setState(() {
          _rainPlan = plan;
          _selectedRouteId = plan?.primary.id;
        });
        if (plan == null &&
            _nav == null &&
            _conversation.awaiting == 'confirm_nav') {
          _conversation.clearAwaiting();
        }
      },
      onRouteSelected: (route) {
        setState(() => _selectedRouteId = route.id);
        final mapContext = _routeMapKey.currentContext;
        if (mapContext != null) {
          unawaited(
            Scrollable.ensureVisible(
              mapContext,
              duration: const Duration(milliseconds: 300),
              alignment: .1,
            ),
          );
        }
      },
      onUseLocation: _freshPosition,
      onStartNavigation: _startNavigation,
    ),
    Padding(
      padding: const EdgeInsets.only(top: 10),
      child: Text(
        s.mapLegendSummary,
        style: TextStyle(fontSize: 11, color: hw.muted),
      ),
    ),
    SectionTitle(s.devicesOnMapTitle, subtitle: s.devicesOnMapSubtitle),
    if (_stations.isEmpty)
      MessageCard(
        title: s.noStationsOnMapTitle,
        message: s.noStationsOnMapSubtitle,
      )
    else ...[
      ..._stationSearch(s),
      if (_filteredStations().isEmpty)
        MessageCard(
          title: s.noSearchResultsTitle,
          message: s.noSearchResultsMessage,
        ),
    ],
    for (final station in _filteredStations())
      Padding(
        padding: const EdgeInsets.only(bottom: 10),
        child: Container(
          decoration: elevatedCardDecoration(hw, radius: 18),
          child: ListTile(
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 14,
              vertical: 6,
            ),
            leading: CircleAvatar(
              backgroundColor: adaptiveLevelColor(
                context,
                station.latest?.level ?? -1,
              ).withValues(alpha: 0.14),
              child: Icon(
                station.isVirtual
                    ? Icons.science_outlined
                    : Icons.place_outlined,
                color: adaptiveLevelColor(context, station.latest?.level ?? -1),
              ),
            ),
            title: Row(
              children: [
                Flexible(
                  child: Text(
                    station.name,
                    style: TextStyle(
                      fontWeight: FontWeight.w700,
                      color: hw.ink,
                    ),
                  ),
                ),
                if (station.isVirtual) ...[
                  const SizedBox(width: 6),
                  const SimulatedBadge(fontSize: 10, semanticNote: false),
                ],
              ],
            ),
            subtitle: Text(
              '${station.isVirtual ? '${s.simulatedStationNote}\n' : ''}${station.code != station.name ? '${station.code}\n' : ''}${s.stationLocationDescription(station)}\n${s.heatIndexLabel} ${measurement(station.latest?.heatIndex)} · '
              '${station.hasLocation ? (station.online ? s.stationConnected : s.stationLostSignal) : s.stationAwaitingCoords}',
              style: TextStyle(fontSize: 12, color: hw.muted),
            ),
            trailing: Icon(Icons.chevron_right, color: hw.muted),
            onTap: () {
              if (station.hasLocation) setState(() => _selectedId = station.id);
              _openStation(station);
            },
          ),
        ),
      ),
  ];

  List<Widget> _alertContent(HeatWatchColors hw, AppStrings s) => [
    Container(
      padding: const EdgeInsets.all(14),
      decoration: elevatedCardDecoration(hw, radius: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Danh sách cảnh báo tính từ mức "Rất thận trọng" (thang NOAA).
          Row(
            children: [
              for (var level = kAlertLevel; level <= 4; level++) ...[
                if (level > kAlertLevel) const SizedBox(width: 8),
                _scaleItem(
                  heatLevelColor(hw, level),
                  s.thresholdScaleItem(level),
                ),
              ],
            ],
          ),
          const SizedBox(height: 6),
          Text(
            s.thresholdScaleSource,
            style: TextStyle(fontSize: 11, color: hw.muted),
          ),
        ],
      ),
    ),
    SectionTitle(s.alertLogTitle, subtitle: s.alertLogSubtitle),
    if (_alertError != null)
      MessageCard(
        title: s.alertLoadErrorTitle,
        message: _alertError!,
        onRetry: _load,
      ),
    if (_alerts.isEmpty && _alertError == null)
      MessageCard(
        title: s.noAlertsTitle,
        message: s.noAlertsMessage,
        icon: Icons.check_circle_outline,
      ),
    if (_alertError != null && _alerts.isNotEmpty)
      Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Text(s.cachedAlertsNotice, style: TextStyle(color: hw.muted)),
      ),
    for (final alert in _alerts)
      Padding(
        padding: const EdgeInsets.only(bottom: 10),
        child: Container(
          decoration: elevatedCardDecoration(hw, radius: 18),
          clipBehavior: Clip.antiAlias,
          child: Container(
            decoration: BoxDecoration(
              border: Border(
                left: BorderSide(
                  color: adaptiveLevelColor(context, alert.level),
                  width: 4,
                ),
              ),
            ),
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: adaptiveLevelColor(
                          context,
                          alert.level,
                        ).withValues(alpha: 0.14),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Icon(
                        Icons.warning_amber_rounded,
                        color: adaptiveLevelColor(context, alert.level),
                        size: 20,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        _stationName(alert.deviceId),
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                    ),
                    Text(
                      measurement(alert.heatIndex),
                      style: TextStyle(
                        color: adaptiveLevelColor(context, alert.level),
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                        fontFeatures: const [FontFeature.tabularFigures()],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    StatusBadge(level: alert.level),
                    if (alert.temperature != null)
                      _miniPill(
                        hw,
                        Icons.thermostat,
                        measurement(alert.temperature),
                        const Color(0xFFF59E0B),
                      ),
                    if (alert.humidity != null)
                      _miniPill(
                        hw,
                        Icons.water_drop_outlined,
                        measurement(alert.humidity, '%'),
                        hw.turquoise,
                      ),
                  ],
                ),
                const SizedBox(height: 8),
                Text(
                  alert.isAlertEpisode
                      ? s.alertEpisodeSpan(
                          displayTime(alert.startedAt, date: false),
                          displayTime(alert.endedAt),
                          alert.alertReadings ?? 1,
                        )
                      : displayTime(alert.createdAt),
                  style: TextStyle(fontSize: 12, color: hw.muted),
                ),
              ],
            ),
          ),
        ),
      ),
  ];

  Widget _scaleItem(Color color, String label) => Expanded(
    child: Container(
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(10),
        border: Border(top: BorderSide(color: color, width: 3)),
      ),
      child: Text(
        label,
        textAlign: TextAlign.center,
        style: TextStyle(
          fontSize: 10,
          fontWeight: FontWeight.w700,
          color: color,
        ),
      ),
    ),
  );

  String _stationName(String id) {
    final match = _stations.where((e) => e.id == id);
    return match.isEmpty ? stationLabel(id) : match.first.name;
  }
}

enum _LivePhase { listening, thinking, speaking }

/// Khung trò chuyện thu nhỏ ở giữa dưới cùng: một dòng chữ (đang nghe gì,
/// trợ lý vừa nói gì; chạm để mở cả cuộc trò chuyện) và nút X tắt trợ lý.
/// Vòng sáng quanh nút X sáng lên khi đang nghe (không nhấp nháy liên tục,
/// đỡ tốn pin).
class _LiveBar extends StatelessWidget {
  const _LiveBar({
    required this.phase,
    required this.text,
    required this.strings,
    required this.onOpen,
    required this.onClose,
  });

  final _LivePhase phase;
  final String text;
  final AppStrings strings;
  final VoidCallback onOpen;
  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    final s = strings;
    final listening = phase == _LivePhase.listening;
    // Đang nghe: vẫn giữ câu trợ lý vừa nói (đọc lại được), thêm dòng nhỏ
    // "Đang nghe…".
    final caption = switch (phase) {
      _LivePhase.listening => text.isNotEmpty ? text : s.liveListening,
      _LivePhase.thinking => text.isNotEmpty ? text : s.voiceThinkingShort,
      _LivePhase.speaking => text,
    };
    final hint = listening && text.isNotEmpty ? s.liveListening : null;
    return Column(
      key: const ValueKey('live-assistant'),
      mainAxisSize: MainAxisSize.min,
      children: [
        if (caption.isNotEmpty)
          GestureDetector(
            key: const ValueKey('live-caption'),
            onTap: onOpen,
            child: Container(
              constraints: const BoxConstraints(maxWidth: 340),
              margin: const EdgeInsets.symmetric(horizontal: 24),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              decoration: BoxDecoration(
                color: Colors.black.withValues(alpha: .72),
                borderRadius: BorderRadius.circular(18),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const AssistantAvatar(size: 22),
                  const SizedBox(width: 8),
                  Flexible(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          caption,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 13,
                          ),
                        ),
                        if (hint != null)
                          Text(
                            hint,
                            key: const ValueKey('live-hint'),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(color: hw.turquoise, fontSize: 11),
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 10),
        AnimatedContainer(
          duration: const Duration(milliseconds: 250),
          padding: EdgeInsets.all(listening ? 5 : 3),
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: hw.turquoise.withValues(alpha: listening ? .55 : .2),
          ),
          child: Material(
            color: Colors.black.withValues(alpha: .75),
            shape: const CircleBorder(),
            child: IconButton(
              key: const ValueKey('live-close'),
              tooltip: s.liveClose,
              onPressed: onClose,
              icon: const Icon(Icons.close, color: Colors.white),
            ),
          ),
        ),
      ],
    );
  }
}
