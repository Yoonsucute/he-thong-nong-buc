import 'dart:async';

import 'package:flutter/widgets.dart';

import 'live_mic_stub.dart' if (dart.library.io) 'live_mic_native.dart';
import 'voice_io.dart';
import 'wake_word.dart';

/// Micro của trợ lý đang ở chế độ nào.
enum WakeMode {
  /// Không nghe gì (tắt câu gọi, app ẩn, hoặc app đang đọc/trò chuyện).
  off,

  /// Chờ câu gọi "Xin chào trợ lý".
  waiting,

  /// Trợ lý đang nghe/làm lệnh chính: thôi chờ câu gọi.
  command,
}

/// Bộ nghe câu gọi dùng chung cho cả app (một micro, một vòng nghe).
///
/// Trước đây mỗi màn hình chính tự giữ một [WakeWordListener] và tự nhớ bật
/// lại ở từng chỗ; sót một chỗ (hoặc một lượt nghe treo vì mạng) là câu gọi
/// chỉ chạy được lần đầu. Dịch vụ này:
/// - theo vòng đời app: ẩn/khóa màn hình thì thôi nghe, mở lại thì nghe lại;
/// - tách hai chế độ [WakeMode.waiting] và [WakeMode.command]: bắt được câu
///   gọi thì dừng chờ, trợ lý làm xong ([endCommand]) thì tự chờ lại;
/// - bật lại sau [restartDelay] (dừng hẳn lượt cũ trước, tránh micro bận);
/// - bỏ câu gọi thứ hai trong [cooldown] (một câu nói không mở chồng hai lần).
class WakeWordService with WidgetsBindingObserver {
  WakeWordService({
    this.restartDelay = const Duration(milliseconds: 400),
    this.cooldown = const Duration(milliseconds: 1500),
  });

  static final instance = WakeWordService();

  final Duration restartDelay;
  final Duration cooldown;

  /// Trạng thái vòng nghe (đang nghe, chờ thử lại, micro bị chặn).
  final ValueNotifier<WakeListenState> state = ValueNotifier(
    WakeListenState.idle,
  );

  /// Chế độ hiện tại của micro.
  final ValueNotifier<WakeMode> mode = ValueNotifier(WakeMode.off);

  Object? _owner;
  VoiceIO? _voice;
  void Function(String rest)? _onWake;
  bool Function()? _busy;
  WakeWordListener? _listener;
  bool _enabled = false;
  bool _appActive = true;
  bool _observing = false;
  bool _coolingDown = false;
  Timer? _restart;
  Timer? _cool;

  bool get enabled => _enabled;
  bool get attached => _owner != null;

  /// Màn hình nhận câu gọi gắn vào: [onWake] mở trợ lý, [busy] cho biết app
  /// đang dùng micro/loa (trò chuyện, đọc thông báo) nên chưa chờ câu gọi.
  void attach(
    Object owner, {
    required VoiceIO voice,
    required void Function(String rest) onWake,
    bool Function()? busy,
  }) {
    if (!_observing) {
      _observing = true;
      WidgetsBinding.instance.addObserver(this);
    }
    final lifecycle = WidgetsBinding.instance.lifecycleState;
    _appActive = lifecycle == null || lifecycle == AppLifecycleState.resumed;
    if (!identical(_voice, voice)) _dropListener();
    _owner = owner;
    _voice = voice;
    _onWake = onWake;
    _busy = busy;
  }

  /// Màn hình đóng: thôi nghe, xóa mọi hẹn giờ.
  void detach(Object owner) {
    if (!identical(_owner, owner)) return;
    if (_observing) {
      _observing = false;
      WidgetsBinding.instance.removeObserver(this);
    }
    _owner = null;
    _onWake = null;
    _busy = null;
    _cancelRestart();
    _cool?.cancel();
    _coolingDown = false;
    _dropListener();
    _voice = null;
    _enabled = false;
    mode.value = WakeMode.off;
    state.value = WakeListenState.idle;
  }

  /// Bật/tắt câu gọi (Cài đặt).
  void setEnabled(bool enabled) {
    _enabled = enabled;
    if (enabled) {
      resume();
    } else {
      unawaited(pause());
    }
  }

  /// Về chế độ chờ câu gọi sau [delay] (mặc định [restartDelay]) nếu được.
  void resume({Duration? delay}) {
    _cancelRestart();
    if (mode.value == WakeMode.command) return;
    _restart = Timer(delay ?? restartDelay, _startNow);
  }

  /// Thôi chờ câu gọi (micro dành cho việc khác); dừng hẳn lượt đang nghe.
  Future<void> pause() async {
    _cancelRestart();
    if (mode.value == WakeMode.waiting) mode.value = WakeMode.off;
    await _listener?.stop();
  }

  /// Sang chế độ nghe lệnh chính: dừng chờ câu gọi, giải phóng micro.
  Future<void> beginCommand() async {
    _cancelRestart();
    mode.value = WakeMode.command;
    await _listener?.stop();
  }

  /// Trợ lý làm xong lệnh: tự về chế độ chờ câu gọi.
  void endCommand() {
    if (mode.value == WakeMode.command) mode.value = WakeMode.off;
    resume();
  }

  /// "Thử lại" khi micro bị chặn: nghe lại ngay.
  /// [ask] = false: không hiện lại hộp xin quyền (chạm màn hình bất kỳ).
  Future<void> retry({bool ask = true}) async {
    if (ask) await allowWakeMicPrompt();
    await pause();
    resume(delay: Duration.zero);
  }

  bool get _canWait =>
      _voice != null &&
      _onWake != null &&
      _enabled &&
      _appActive &&
      mode.value != WakeMode.command &&
      !(_busy?.call() ?? false);

  void _startNow() {
    _restart = null;
    if (!_canWait) return;
    (_listener ??= _newListener()).start();
    mode.value = WakeMode.waiting;
  }

  WakeWordListener _newListener() {
    final listener = WakeWordListener(voice: _voice!, onWake: _handleWake);
    listener.state.addListener(() => state.value = listener.state.value);
    return listener;
  }

  void _handleWake(String rest) {
    final onWake = _onWake;
    if (onWake == null) return;
    if (_coolingDown) {
      // Cùng một câu nói vừa mở trợ lý: không mở chồng lần nữa.
      resume();
      return;
    }
    _coolingDown = true;
    _cool?.cancel();
    _cool = Timer(cooldown, () => _coolingDown = false);
    mode.value = WakeMode.command;
    onWake(rest);
  }

  void _cancelRestart() {
    _restart?.cancel();
    _restart = null;
  }

  void _dropListener() {
    final listener = _listener;
    _listener = null;
    listener?.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    final active = state == AppLifecycleState.resumed;
    if (active == _appActive) return;
    _appActive = active;
    if (!attached) return;
    if (active) {
      resume();
    } else {
      // App ẩn, khóa màn hình, có cuộc gọi: micro không chạy ngầm.
      unawaited(pause());
    }
  }
}
