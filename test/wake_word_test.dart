import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/voice_io.dart';
import 'package:he_thong_nong_buc/services/wake_word.dart';

/// Micro giả: lượt nghe thứ n "nghe" câu thứ n; hết câu thì im lặng.
class ScriptVoice implements VoiceIO {
  ScriptVoice(this.script, {this.available = true, this.error, this.errors});
  final List<String> script;
  bool available;
  final String? error;

  /// Số lượt nghe đầu tiên bị lỗi [error]; null: lượt nào cũng lỗi.
  final int? errors;
  int listens = 0;
  int stops = 0;
  int _heard = 0;

  @override
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
  }) async {
    listens++;
    if (!available) return false;
    final fails = error != null && (errors == null || listens <= errors!);
    final words = !fails && _heard < script.length ? script[_heard++] : '';
    scheduleMicrotask(() {
      if (fails) return onError(error!);
      onWords(words, true);
    });
    return true;
  }

  @override
  Future<void> stopListening() async => stops++;
  @override
  Future<void> speak(String text) async {}
  @override
  Future<void> stopSpeaking() async {}
}

void main() {
  group('matchWakePhrase', () {
    test('recognises the ways people and speech engines say it', () {
      const calls = [
        'xin chào trợ lý',
        'Xin chào trợ lý!',
        'xin chao tro ly',
        'chào trợ lý',
        'hey trợ lý',
        'Hey, trợ lý!',
        'hây trợ lý',
        'ok trợ lý',
        'trợ lý ơi',
        'chào trợ lý ảo',
        'hey assistant',
        'xin chào trợ lý AI',
        'Xin chào trợ lý AI!',
        'xin chào trợ lý ai',
        'xin chao tro ly ai',
        'Xin chào trợ lí AI',
        'xin chào trợ lý A.I.',
        'xin chào trợ lý A I',
        'xin chào trợ lý ây ai',
        'chào trợ lý AI',
        'Chào trợ lý AI nhé',
        'hey trợ lý AI',
        'Hey, trợ lý AI!',
        'Hây trợ lý AI',
        'Hê trợ lý AI',
        'Hi trợ lý AI',
        'hello trợ lý AI',
        'ok trợ lý AI',
        'alo trợ lý AI',
        'Ê trợ lý AI',
        'trợ lý AI ơi',
        'ờ xin chào trợ lý AI',
        'XIN CHÀO TRỢ LÝ AI',
        // Nghe lệch.
        'Xin trào trợ lý AI',
        'Sin chào trợ lý AI',
        'xin chào chợ lý AI',
        'hey chợ lí ai',
        'alo alo trợ lý AI',
        // Tiếng Anh.
        'hey AI assistant',
        'Hey A.I. assistant',
        'hello AI assistant',
        'ok AI assistant',
      ];
      for (final heard in calls) {
        expect(matchWakePhrase(heard), isNotNull, reason: heard);
      }
    });

    test('Android Live only accepts Xin chào trợ lý at the start', () {
      expect(isLiveWakePhrase('Xin chào trợ lý!'), isTrue);
      expect(isLiveWakePhrase('Xin chào trợ lí AI.'), isTrue);
      for (final heard in [
        '',
        'trợ lý ơi',
        'chào trợ lý',
        'Xin chào bạn',
        'bạn vừa nói xin chào trợ lý',
      ]) {
        expect(isLiveWakePhrase(heard), isFalse, reason: heard);
      }
    });

    test('returns what was said after the call', () {
      expect(matchWakePhrase('xin chào trợ lý'), '');
      expect(matchWakePhrase('hey trợ lý'), '');
      expect(
        matchWakePhrase('Xin chào trợ lý, thời tiết ở Huế thế nào'),
        'thời tiết ở Huế thế nào',
      );
      expect(matchWakePhrase('hey trợ lý mở bản đồ'), 'mở bản đồ');
      expect(matchWakePhrase('xin chào trợ lý AI'), '');
      expect(matchWakePhrase('xin chào trợ lý AI ơi'), '');
      expect(
        matchWakePhrase('Xin chào trợ lý AI, thời tiết ở Huế thế nào'),
        'thời tiết ở Huế thế nào',
      );
      expect(
        matchWakePhrase('hey trợ lý AI tìm đường tránh mưa đến chợ Bến Thành'),
        'tìm đường tránh mưa đến chợ Bến Thành',
      );
      expect(matchWakePhrase('trợ lý AI ơi mở bản đồ'), 'mở bản đồ');
      expect(matchWakePhrase('hey AI assistant, open alerts'), 'open alerts');
    });

    test('ignores ordinary talk and the old "HeatWatch" call', () {
      const talk = [
        '',
        'xin chào',
        'chào bạn',
        'hôm nay trời nóng quá',
        'mở bản đồ',
        'thời tiết ở Huế',
        'trợ lý AI',
        'trợ lý AI là gì',
        'trợ lý',
        'trợ lý là gì',
        'ai là trợ lý',
        'AI',
        'hey AI',
        // Câu gọi cũ không còn dùng.
        'xin chào HeatWatch',
        'hey HeatWatch',
        'HeatWatch ơi',
        'chào hít oát',
        // Câu thường có chữ gần giống: không bật trợ lý.
        'hey',
        'hey Siri',
        'ok Google',
        'hey Google mở bản đồ',
        'he he vui quá',
        'chào buổi sáng',
        'heat index hôm nay bao nhiêu',
        'chỉ số nóng bức ở Huế',
        'cho tôi xem cảnh báo',
        'tôi vừa nói xin chào trợ lý',
        'bạn bảo tôi nói trợ lý ơi',
      ];
      for (final heard in talk) {
        expect(matchWakePhrase(heard), isNull, reason: heard);
      }
    });
  });

  group('WakeWordListener', () {
    testWidgets('keeps listening until it hears the call, then stops', (
      tester,
    ) async {
      final voice = ScriptVoice([
        'trời nóng quá',
        '',
        'xin chào trợ lý AI thời tiết ở Huế',
        'không được nghe',
      ]);
      final woke = <String>[];
      final wake = WakeWordListener(voice: voice, onWake: woke.add)..start();
      await tester.pump(const Duration(seconds: 5));
      expect(woke, ['thời tiết ở Huế']);
      expect(voice.listens, 3);
      expect(wake.running, isFalse);
    });

    testWidgets('stop ends the loop and frees the microphone', (tester) async {
      final voice = ScriptVoice([]);
      final wake = WakeWordListener(voice: voice, onWake: (_) {})..start();
      await tester.pump(const Duration(seconds: 1));
      final listens = voice.listens;
      expect(listens, greaterThan(1));
      unawaited(wake.stop());
      await tester.pump(const Duration(seconds: 5));
      expect(voice.listens, listens);
      expect(voice.stops, 1);
      expect(wake.running, isFalse);
    });

    testWidgets('a device without speech recognition stops at once', (
      tester,
    ) async {
      final voice = ScriptVoice([], available: false);
      final wake = WakeWordListener(voice: voice, onWake: (_) {})..start();
      await tester.pump(const Duration(seconds: 10));
      expect(voice.listens, 1);
      expect(wake.running, isFalse);
    });

    testWidgets(
      'repeated errors (no network) keep retrying, waiting longer each time',
      (tester) async {
        final voice = ScriptVoice([], error: 'network');
        final wake = WakeWordListener(voice: voice, onWake: (_) {})..start();
        // Lỗi lúc 0 s → nghỉ 2 s → lỗi → nghỉ 5 s → lỗi → nghỉ 10 s → lỗi.
        await tester.pump(const Duration(milliseconds: 100));
        expect(voice.listens, 1);
        expect(wake.state.value, WakeListenState.retrying);
        await tester.pump(const Duration(seconds: 2));
        expect(voice.listens, 2);
        await tester.pump(const Duration(seconds: 5));
        expect(voice.listens, 3);
        await tester.pump(const Duration(seconds: 9));
        expect(voice.listens, 3);
        await tester.pump(const Duration(seconds: 1));
        expect(voice.listens, 4);
        // Chờ lâu nhất 15 giây, không phải 60 giây như trước.
        await tester.pump(const Duration(seconds: 15));
        expect(voice.listens, 5);
        // Không bỏ hẳn: vẫn đang chạy, chờ nghe lại.
        expect(wake.running, isTrue);
        wake.dispose();
      },
    );

    testWidgets('after an error it listens again and still hears the call', (
      tester,
    ) async {
      final voice = ScriptVoice(
        ['xin chào trợ lý AI'],
        error: 'network',
        errors: 1,
      );
      final woke = <String>[];
      final wake = WakeWordListener(voice: voice, onWake: woke.add)..start();
      await tester.pump(const Duration(seconds: 4));
      expect(woke, ['']);
      expect(wake.state.value, WakeListenState.idle);
    });

    testWidgets('no microphone: state is blocked until started again', (
      tester,
    ) async {
      final voice = ScriptVoice([], available: false);
      final wake = WakeWordListener(voice: voice, onWake: (_) {})..start();
      await tester.pump(const Duration(seconds: 1));
      expect(wake.state.value, WakeListenState.blocked);
      expect(wake.running, isFalse);
      // Người dùng cho phép micro rồi bấm "Thử lại".
      voice.available = true;
      wake.start();
      await tester.pump(const Duration(milliseconds: 100));
      expect(wake.state.value, WakeListenState.listening);
      expect(voice.listens, 2);
      wake.dispose();
    });

    testWidgets('start twice does not listen twice at the same time', (
      tester,
    ) async {
      final voice = ScriptVoice(['xin chào trợ lý AI']);
      var woke = 0;
      WakeWordListener(voice: voice, onWake: (_) => woke++)
        ..start()
        ..start();
      await tester.pump(const Duration(seconds: 1));
      expect(woke, 1);
      expect(voice.listens, 1);
    });

    testWidgets('dispose leaves no timer running', (tester) async {
      final voice = ScriptVoice([]);
      final wake = WakeWordListener(voice: voice, onWake: (_) {})..start();
      await tester.pump(const Duration(milliseconds: 100));
      wake.dispose();
      await tester.pump(const Duration(seconds: 2));
      expect(wake.running, isFalse);
    });
  });
}
