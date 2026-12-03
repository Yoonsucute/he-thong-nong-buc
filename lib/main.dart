import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';

import 'l10n/app_strings.dart';
import 'screens/auth_screen.dart';
import 'screens/dashboard_screen.dart';
import 'services/api_service.dart';
import 'services/auth_controller.dart';
import 'theme/app_theme.dart';

void main() => runApp(const MyApp());

class MyApp extends StatefulWidget {
  const MyApp({
    super.key,
    this.api,
    this.autoRefresh = true,
    this.loadMapTiles = true,
    this.mapTileProvider,
    this.initialThemeMode = ThemeMode.dark,
    this.initialLanguage = AppLanguage.vi,
    this.requireAuth = true,
  });

  final ApiService? api;
  final bool autoRefresh;
  final bool loadMapTiles;
  final TileProvider? mapTileProvider;
  final ThemeMode initialThemeMode;
  final AppLanguage initialLanguage;
  final bool requireAuth;

  @override
  State<MyApp> createState() => _MyAppState();
}

class _MyAppState extends State<MyApp> {
  late final AppSettingsController _settings;
  late final AuthController _auth;

  @override
  void initState() {
    super.initState();
    _settings = AppSettingsController(
      themeMode: widget.initialThemeMode,
      language: widget.initialLanguage,
    );
    _auth = AuthController(startLoggedIn: !widget.requireAuth);
    if (widget.requireAuth) {
      // Mỗi tài khoản một luồng: đổi tài khoản thì nạp cài đặt riêng của tài khoản đó.
      _auth.addListener(_syncUserSettings);
      _settings.onUserPreferenceChanged = (theme, language) => unawaited(
        _auth.updateSettings(
          theme: theme == ThemeMode.light ? 'light' : 'dark',
          language: language.name,
        ),
      );
      unawaited(_auth.restoreSession());
    }
  }

  int? _boundUserId;
  bool _boundLoggedIn = false;

  void _syncUserSettings() {
    final user = _auth.currentUser;
    final loggedIn = user != null;
    if (loggedIn == _boundLoggedIn && user?.id == _boundUserId) return;
    _boundLoggedIn = loggedIn;
    _boundUserId = user?.id;
    _settings.applyUserSettings(user?.settings);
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
    _auth.removeListener(_syncUserSettings);
    _settings.dispose();
    _auth.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AppScope(
    controller: _settings,
    child: AuthScope(
      controller: _auth,
      child: AnimatedBuilder(
        animation: Listenable.merge([_settings, _auth]),
        builder: (context, _) => MaterialApp(
          debugShowCheckedModeBanner: false,
          title: 'HeatWatch · Giám sát nóng bức',
          themeMode: _settings.themeMode,
          theme: AppTheme.light(),
          darkTheme: AppTheme.dark(),
          themeAnimationDuration: const Duration(milliseconds: 260),
          home: !_auth.initialized
              ? const Scaffold(body: Center(child: CircularProgressIndicator()))
              : _auth.isLoggedIn
              ? DashboardScreen(
                  api: widget.api,
                  autoRefresh: widget.autoRefresh,
                  loadMapTiles: widget.loadMapTiles,
                  mapTileProvider: widget.mapTileProvider,
                )
              : const AuthScreen(),
        ),
      ),
    ),
  );
}
