import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'l10n/app_strings.dart';
import 'screens/dashboard_screen.dart';
import 'services/account_session.dart';
import 'services/api_service.dart';
import 'services/background_alerts.dart';
import 'services/user_location_service.dart';
import 'services/voice_io.dart';
import 'theme/app_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  // App thật: nghe câu gọi "Xin chào trợ lý AI" khi đang mở.
  runApp(const MyApp(wakeWord: true));
  // Thông báo cảnh báo khi app đóng (Android): kiểm tra máy chủ 15 phút/lần.
  unawaited(BackgroundAlerts.setup());
}

/// App dùng tự do, không cần đăng nhập: mở lên là vào thẳng bảng theo dõi.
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
  });

  final ApiService? api;

  /// Phiên đăng nhập (test truyền bản riêng).
  final AccountSession? account;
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

  @override
  void initState() {
    super.initState();
    _settings = AppSettingsController(
      themeMode: widget.initialThemeMode,
      language: widget.initialLanguage,
    );
    unawaited(_restoreLocalSettings());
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
    super.dispose();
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
        home: DashboardScreen(
          api: widget.api,
          autoRefresh: widget.autoRefresh,
          loadMapTiles: widget.loadMapTiles,
          mapTileProvider: widget.mapTileProvider,
          voice: widget.voice,
          navigationPositions: widget.navigationPositions,
          wakeWord: widget.wakeWord,
          account: widget.account,
        ),
      ),
    ),
  );
}
