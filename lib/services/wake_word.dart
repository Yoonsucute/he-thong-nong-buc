import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'voice_io.dart';

/// Bỏ dấu tiếng Việt, chữ thường, gộp khoảng trắng.
String _plain(String text) {
  const from =
      'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ';
  const to =
      'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd';
  final out = StringBuffer();
  for (final ch in text.toLowerCase().split('')) {
    final i = from.indexOf(ch);
    out.write(i >= 0 ? to[i] : ch);
  }
  return out
      .toString()
      .replaceAll(RegExp(r"[^a-z0-9 ]"), ' ')
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();
}

/// "trợ lý" (kèm tùy chọn "AI" / "ảo") theo cách máy nhận dạng giọng nói hay
/// viết ra (đã bỏ dấu): trợ lý, trợ lí, chợ lý, trợ lý AI… Tiếng Anh:
/// "assistant" / "AI assistant".
const _name =
    r'((tro|cho|trao|chro) (ly|li)( (ay ai|ei ai|a i|ai|ay ay|ei|ao))?|'
    r'((a i|ai|ay ai) )?(assistant|assistance))';

/// Câu gọi: "xin chào trợ lý", "chào trợ lý", "hey/hây/hê/hi/hello/ok
/// trợ lý", "trợ lý ơi", "alo trợ lý", "hey assistant" (vẫn nhận khi nói
/// thêm "AI").
final _wake = RegExp(
  r'^(?:(?:o|uh|um|a|alo)\s+)*'
  '(?:(xin chao|xin trao|sin chao|chao|hey|hay|hei|he|hi|hello|ok|okay|alo|a lo|e)\\s+$_name\\b(\\s+oi\\b)?'
  '|$_name\\s+oi\\b)',
);

/// Câu nghe được có phải câu gọi trợ lý không. Phải thì trả về phần nói sau
/// câu gọi (rỗng nếu chỉ gọi, ví dụ "xin chào trợ lý AI thời tiết ở Huế" →
/// "thời tiết ở Huế"); không phải thì trả về null.
String? matchWakePhrase(String heard) {
  final plain = _plain(heard);
  final match = _wake.firstMatch(plain);
  if (match == null) return null;
  // Cắt phần sau câu gọi trên chữ gốc (giữ dấu): đếm số từ đã khớp.
  final wakeWords = plain
      .substring(0, match.end)
      .split(' ')
      .where((w) => w.isNotEmpty)
      .length;
  final words = heard
      .trim()
      .split(RegExp(r'\s+'))
      .where((w) => _plain(w).isNotEmpty)
      .toList();
  if (wakeWords >= words.length) return '';
  return words
      .sublist(wakeWords)
      .join(' ')
      .replaceFirst(RegExp(r'^[,.!?…\s]+'), '')
      .trim();
}

final _liveWake = RegExp(r'^xin chao tro (ly|li)\b');

/// Gemini Live trên Android chỉ mở trợ lý theo câu gọi được công bố.
bool isLiveWakePhrase(String heard) => _liveWake.hasMatch(_plain(heard));

/// Bật/tắt câu gọi "Xin chào trợ lý AI" (mặc định bật), lưu trên máy.
class WakeWordPrefs {
  static const key = 'heatwatch_wake_word_v1';

  static Future<bool> enabled() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getBool(key) ?? true;
    } catch (_) {
      return true;
    }
  }

  static Future<void> setEnabled(bool value) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool(key, value);
    } catch (_) {
      // Không lưu được: chỉ đổi trong lần mở app này.
    }
  }
}

/// Trạng thái nghe câu gọi, để màn hình cho người dùng biết.
enum WakeListenState {
  /// Không nghe (tắt, hoặc trợ lý đang dùng micro).
  idle,

  /// Đang chờ câu gọi.
  listening,

  /// Vừa lỗi (mất mạng, micro bận): nghỉ một lúc rồi tự nghe lại.
  retrying,

  /// Máy không cho dùng micro (chưa cấp quyền, bị chặn) hoặc không nhận
  /// giọng nói: thôi nghe tới khi người dùng bấm thử lại hoặc mở lại app.
  blocked,
}

/// Nghe câu gọi "Xin chào trợ lý AI" khi app đang mở trên màn hình.
///
/// Nghe từng lượt bằng micro của trợ lý; nghe được câu gọi thì gọi [onWake]
/// với phần nói sau câu gọi và tự dừng (màn hình chính bật lại sau khi tắt
/// trợ lý). Không phải câu gọi thì nghe lượt mới. Lỗi (mất mạng, micro bận)
/// thì nghỉ lâu dần rồi nghe lại, không bỏ hẳn. Máy không cho dùng micro thì
/// dừng ([WakeListenState.blocked]), không hỏi quyền liên tục.
class WakeWordListener {
  WakeWordListener({
    required this.voice,
    required this.onWake,
    this.gap = const Duration(milliseconds: 400),
    this.maxTurn = const Duration(minutes: 2),
    this.longTurn = const Duration(seconds: 15),
    // Mạng 4G chập chờn làm rớt kết nối nghe: nghe lại nhanh (trước đây chờ
    // tới 60 giây, nói câu gọi lúc đó thì trợ lý "không nhận").
    this.backoff = const [
      Duration(seconds: 2),
      Duration(seconds: 5),
      Duration(seconds: 10),
      Duration(seconds: 15),
    ],
  });

  final VoiceIO voice;
  final void Function(String rest) onWake;

  /// Nghỉ giữa hai lượt nghe (lượt cũ đã dừng hẳn, micro rảnh).
  final Duration gap;

  /// Một lượt nghe quá lâu chưa xong (kết nối mạng treo mà không báo đóng):
  /// dừng và nghe lượt mới, không chờ mãi. Trước đây lượt treo làm câu gọi
  /// "chết" tới khi mở lại app.
  final Duration maxTurn;

  /// Lượt đã nghe lâu chừng này rồi mới hỏng (máy chủ đóng phiên nghe dài,
  /// đổi mạng) là hết phiên bình thường: nghe lại sau [gap], không tính lỗi.
  final Duration longTurn;

  /// Nghỉ sau lỗi thứ 1, 2, 3…; lỗi nhiều hơn thì nghỉ bằng mục cuối.
  final List<Duration> backoff;

  /// Trạng thái hiện tại (đang nghe, đang chờ thử lại, bị chặn micro).
  final ValueNotifier<WakeListenState> state = ValueNotifier(
    WakeListenState.idle,
  );

  bool _running = false;
  int _generation = 0;
  Completer<void>? _turn;
  Timer? _pause;
  Completer<void>? _pauseDone;

  bool get running => _running;

  /// Bắt đầu nghe câu gọi (đang nghe rồi thì thôi).
  void start() {
    if (_running) return;
    _running = true;
    state.value = WakeListenState.listening;
    unawaited(_loop(++_generation));
  }

  /// Dừng nghe; chờ lượt đang nghe kết thúc hẳn để micro rảnh cho trợ lý.
  Future<void> stop() async {
    if (!_running) return;
    _running = false;
    if (state.value != WakeListenState.blocked) {
      state.value = WakeListenState.idle;
    }
    _generation++;
    _endPause();
    final turn = _turn;
    if (turn != null && !turn.isCompleted) turn.complete();
    await voice.stopListening();
  }

  /// Dừng hẳn khi màn hình đóng: không chờ lượt đang nghe.
  void dispose() {
    _running = false;
    _generation++;
    _endPause();
    final turn = _turn;
    if (turn != null && !turn.isCompleted) turn.complete();
    unawaited(voice.stopListening());
    state.dispose();
  }

  /// Nghỉ giữa hai lượt; dừng thì thôi nghỉ ngay (không để đồng hồ chạy).
  Future<void> _wait(Duration duration) {
    final done = _pauseDone = Completer<void>();
    _pause = Timer(duration, () {
      if (!done.isCompleted) done.complete();
    });
    return done.future;
  }

  void _endPause() {
    _pause?.cancel();
    final done = _pauseDone;
    if (done != null && !done.isCompleted) done.complete();
  }

  Future<void> _loop(int generation) async {
    var errors = 0;
    bool alive() => _running && generation == _generation;
    while (alive()) {
      final turn = _turn = Completer<void>();
      String? heard;
      var failed = false;
      var permBlocked = false;
      var stuck = false;
      var lasted = false;
      Timer? interimWake;
      final watchdog = Timer(maxTurn, () {
        if (turn.isCompleted) return;
        stuck = true;
        turn.complete();
      });
      final lastedTimer = Timer(longTurn, () => lasted = true);
      final v = voice;
      // Gemini Live (Android): chỉ đúng câu "Xin chào trợ lý" mới mở trợ lý;
      // nói câu khác thì bỏ qua và nghe tiếp.
      final liveOnly = v is DeviceVoiceIO && v.usesGeminiConversation;
      bool isWake(String words) =>
          liveOnly ? isLiveWakePhrase(words) : matchWakePhrase(words) != null;
      final started = v is DeviceVoiceIO
          ? await v.listen(
              allowServerFallback: false,
              wakePhraseMatches: v.usesGeminiConversation
                  ? isLiveWakePhrase
                  : (words) => matchWakePhrase(words) != null,
              onWords: (words, done) {
                if (turn.isCompleted) return;
                if (done) {
                  interimWake?.cancel();
                  heard = words;
                  turn.complete();
                  return;
                }
                if (isWake(words)) {
                  heard = words;
                  interimWake?.cancel();
                  interimWake = Timer(const Duration(milliseconds: 450), () {
                    if (!turn.isCompleted) turn.complete();
                  });
                }
              },
              onError: (error) {
                interimWake?.cancel();
                if (turn.isCompleted) return;
                failed = true;
                permBlocked = RegExp(
                  'permission|not-allowed|not_allowed|service-not-allowed|speech_unavailable|speech-unavailable|insufficient',
                  caseSensitive: false,
                ).hasMatch(error);
                turn.complete();
              },
            )
          : await v.listen(
              onWords: (words, done) {
                if (turn.isCompleted) return;
                if (done) {
                  interimWake?.cancel();
                  heard = words;
                  turn.complete();
                  return;
                }
                if (isWake(words)) {
                  heard = words;
                  interimWake?.cancel();
                  interimWake = Timer(const Duration(milliseconds: 450), () {
                    if (!turn.isCompleted) turn.complete();
                  });
                }
              },
              onError: (error) {
                interimWake?.cancel();
                if (turn.isCompleted) return;
                failed = true;
                permBlocked = RegExp(
                  'permission|not-allowed|not_allowed|service-not-allowed|speech_unavailable|speech-unavailable|insufficient',
                  caseSensitive: false,
                ).hasMatch(error);
                turn.complete();
              },
            );
      if (!started) {
        watchdog.cancel();
        lastedTimer.cancel();
        interimWake?.cancel();
        if (!turn.isCompleted) turn.complete();
        if (generation == _generation) {
          _running = false;
          state.value = WakeListenState.blocked;
        }
        return;
      }
      await turn.future;
      watchdog.cancel();
      lastedTimer.cancel();
      interimWake?.cancel();
      if (!alive()) return;
      if (stuck || (failed && lasted && !permBlocked)) {
        // Lượt treo hoặc hết phiên nghe dài: dừng hẳn lượt cũ rồi nghe lại.
        errors = 0;
        await voice.stopListening();
        if (!alive()) return;
        await _wait(gap);
        continue;
      }
      if (failed) {
        errors++;
        if (permBlocked && errors >= 3) {
          _running = false;
          state.value = WakeListenState.blocked;
          return;
        }
        // Mất mạng, micro bận…: nghỉ lâu dần rồi nghe lại, không bỏ hẳn.
        state.value = WakeListenState.retrying;
        await _wait(backoff[(errors - 1).clamp(0, backoff.length - 1)]);
        if (alive()) state.value = WakeListenState.listening;
        continue;
      }
      errors = 0;
      final rest = heard == null || !isWake(heard!)
          ? null
          : (matchWakePhrase(heard!) ?? '');
      if (rest != null) {
        await voice.stopListening();
        if (!alive()) return;
        _running = false;
        state.value = WakeListenState.idle;
        onWake(rest);
        return;
      }
      await _wait(gap);
    }
  }
}
