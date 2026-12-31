import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'l10n/app_strings.dart';
import 'screens/auth_screens.dart';
import 'screens/dashboard_screen.dart';
import 'services/account_session.dart';
import 'services/api_service.dart';
import 'services/app_updater.dart';
import 'services/background_alerts.dart';
import 'services/user_location_service.dart';
import 'services/voice_io.dart';
import 'theme/app_theme.dart';
import 'widgets/update_dialog.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  // App điện thoại: đăng nhập trước khi vào bảng theo dõi. Bản web xem được
  // ngay; chỉ cần đăng nhập (trong Cài đặt) khi muốn nhận cảnh báo Telegram.
  runApp(
    const MyApp(wakeWord: true, requireAuth: !kIsWeb, requireUpdate: true),
  );
  // Thông báo cảnh báo khi app đóng (Android): kiểm tra máy chủ 15 phút/lần.
  unawaited(BackgroundAlerts.setup());
}

/// Gốc ứng dụng HeatWatch.
class MyApp extends StatefulWidget {
  const MyApp({
    super.key,
    this.api,
    this.autoRefresh = true,
    this.loadMapTiles = true,
    this.mapTileProvider,
    this.initialThemeMode = ThemeMode.dark,
    this.initialLanguage = AppLanguage.vi,
    this.voice,
    this.navigationPositions,
    this.wakeWord = false,
    this.account,
    this.requireAuth = false,
    this.requireUpdate = false,
  });

  final ApiService? api;

  /// Phiên đăng nhập (test truyền bản riêng).
  final AccountSession? account;
  final bool requireAuth;

  /// Có bản mới trên máy chủ thì bắt buộc cập nhật trước khi vào app.
  final bool requireUpdate;
  final bool autoRefresh;
  final bool loadMapTiles;
  final TileProvider? mapTileProvider;
  final ThemeMode initialThemeMode;
  final AppLanguage initialLanguage;

  /// Micro và giọng đọc của trợ lý (test truyền bản giả).
  final VoiceIO? voice;

  /// Nguồn tọa độ khi dẫn đường (test truyền bản giả).
  final Stream<UserPosition> Function()? navigationPositions;

  /// Nghe câu gọi "Xin chào trợ lý AI" (tắt trong test).
  final bool wakeWord;

  @override
  State<MyApp> createState() => _MyAppState();
}

class _MyAppState extends State<MyApp> {
  static const _prefsKey = 'heatwatch_ui_settings_v1';

  late final AppSettingsController _settings;
  ApiService? _ownedApi;
  AccountSession? _ownedAccount;
  bool _showRegister = false;
  String _prefillEmail = '';

  ApiService get _effectiveApi => widget.api ?? (_ownedApi ??= ApiService());
  AccountSession get _effectiveAccount =>
      widget.account ?? (_ownedAccount ??= AccountSession());

  @override
  void initState() {
    super.initState();
    _settings = AppSettingsController(
      themeMode: widget.initialThemeMode,
      language: widget.initialLanguage,
    );
    unawaited(_restoreLocalSettings());
    if (widget.requireAuth) {
      unawaited(_effectiveAccount.restore(_effectiveApi));
    }
  }

  /// Giao diện Sáng/Tối và ngôn ngữ được nhớ ngay trên máy người dùng.
  Future<void> _restoreLocalSettings() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getStringList(_prefsKey);
      if (!mounted) return;
      _settings.onUserPreferenceChanged = (theme, language) => unawaited(
        prefs.setStringList(_prefsKey, [
          theme == ThemeMode.light ? 'light' : 'dark',
          language.name,
        ]),
      );
      _settings.applyUserSettings({
        if (raw != null && raw.isNotEmpty) 'theme': raw[0],
        if (raw != null && raw.length > 1) 'language': raw[1],
      });
    } catch (_) {
      // Không lưu được trên máy (chế độ ẩn danh...) thì dùng mặc định.
    }
  }

  @override
  void didUpdateWidget(covariant MyApp oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialThemeMode != oldWidget.initialThemeMode) {
      _settings.setThemeMode(widget.initialThemeMode);
    }
    if (widget.initialLanguage != oldWidget.initialLanguage) {
      _settings.setLanguage(widget.initialLanguage);
    }
  }

  @override
  void dispose() {
    _settings.dispose();
    _ownedAccount?.dispose();
    _ownedApi?.close();
    super.dispose();
  }

  Widget _buildHome() {
    if (!widget.requireAuth) {
      return DashboardScreen(
        api: widget.api,
        autoRefresh: widget.autoRefresh,
        loadMapTiles: widget.loadMapTiles,
        mapTileProvider: widget.mapTileProvider,
        voice: widget.voice,
        navigationPositions: widget.navigationPositions,
        wakeWord: widget.wakeWord,
        account: widget.account,
      );
    }
    return AnimatedBuilder(
      animation: _effectiveAccount,
      builder: (context, _) {
        if (!_effectiveAccount.restored) {
          return const Scaffold(
            body: Center(child: CircularProgressIndicator()),
          );
        }
        if (!_effectiveAccount.signedIn) {
          return _showRegister
              ? RegisterPage(
                  api: _effectiveApi,
                  session: _effectiveAccount,
                  onSwitchToLogin: ([String email = '']) => setState(() {
                    if (email.isNotEmpty) _prefillEmail = email;
                    _showRegister = false;
                  }),
                )
              : LoginPage(
                  api: _effectiveApi,
                  session: _effectiveAccount,
                  initialEmail: _prefillEmail,
                  onSwitchToRegister: () =>
                      setState(() => _showRegister = true),
                );
        }
        return DashboardScreen(
          api: _effectiveApi,
          autoRefresh: widget.autoRefresh,
          loadMapTiles: widget.loadMapTiles,
          mapTileProvider: widget.mapTileProvider,
          voice: widget.voice,
          navigationPositions: widget.navigationPositions,
          wakeWord: widget.wakeWord,
          account: _effectiveAccount,
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) => AppScope(
    controller: _settings,
    child: AnimatedBuilder(
      animation: _settings,
      builder: (context, _) => MaterialApp(
        debugShowCheckedModeBanner: false,
        title: 'HeatWatch · Giám sát nóng bức',
        themeMode: _settings.themeMode,
        theme: AppTheme.light(),
        darkTheme: AppTheme.dark(),
        themeAnimationDuration: const Duration(milliseconds: 260),
        builder: (context, child) =>
            widget.requireUpdate && AppUpdater.supported
            ? UpdateGate(api: _effectiveApi, child: child!)
            : child!,
        home: _buildHome(),
      ),
    ),
  );
}
