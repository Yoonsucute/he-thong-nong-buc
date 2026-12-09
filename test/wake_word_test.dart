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
        'xin chào HeatWatch',
        'Xin chào HeatWatch!',
        'xin chào heat watch',
        'xin chao heatwatch',
        'Xin chào Hít Oát',
        'xin chào hít quát',
        'xin chào hit wat',
        'chào HeatWatch',
        'Chào heatwatch nhé',
        'hey HeatWatch',
        'Hi HeatWatch',
        'hello heat watch',
        'ok HeatWatch',
        'alo HeatWatch',
        'HeatWatch ơi',
        'hít oát ơi',
        'ờ xin chào HeatWatch',
        'XIN CHÀO HEATWATCH',
        // "hey HeatWatch" theo cách máy nhận giọng nói hay viết ra.
        'hey heatwatch',
        'Hey Heat Watch',
        'Hey, HeatWatch!',
        'hey heat-watch',
        'Hây HeatWatch',
        'hây hít oát',
        'Hê HeatWatch',
        'Hey Hit Watch',
        'hey hitwatch',
        'Hey Heath Watch',
        'hey heat watt',
        'Hey heats watch',
        'hey hitch watch',
        'hey heat what',
        'Ê HeatWatch',
        'ê hít oát ơi',
        // "Xin chào HeatWatch" nghe lệch.
        'Xin chào Hít Woát',
        'xin chào hít uốt',
        'xin chào hít vát',
        'Xin trào HeatWatch',
        'Sin chào HeatWatch',
        'chào hít quát nhé',
        'alo alo HeatWatch',
        'hít uốt ơi',
        'HeatWatch ơi',
      ];
      for (final heard in calls) {
        expect(matchWakePhrase(heard), isNotNull, reason: heard);
      }
    });

    test('returns what was said after the call', () {
      expect(matchWakePhrase('xin chào HeatWatch'), '');
      expect(matchWakePhrase('xin chào HeatWatch ơi'), '');
      expect(
        matchWakePhrase('Xin chào HeatWatch, thời tiết ở Huế thế nào'),
        'thời tiết ở Huế thế nào',
      );
      expect(
        matchWakePhrase('chào hít oát tìm đường tránh mưa đến chợ Bến Thành'),
        'tìm đường tránh mưa đến chợ Bến Thành',
      );
      expect(matchWakePhrase('HeatWatch ơi mở bản đồ'), 'mở bản đồ');
      expect(matchWakePhrase('hey HeatWatch, open alerts'), 'open alerts');
    });

    test('ignores ordinary talk', () {
      const talk = [
        '',
        'xin chào',
        'chào bạn',
        'hôm nay trời nóng quá',
        'mở bản đồ',
        'thời tiết ở Huế',
        'HeatWatch',
        'app HeatWatch hay đấy',
        'xin chào các bạn đang xem',
        'watch',
        'heat',
        // Câu thường có chữ gần giống: không bật trợ lý.
        'hey',
        'hey Siri',
        'ok Google',
        'hey Google mở bản đồ',
        'hít thở sâu',
        'hít đất 20 cái',
        'xin chào hít',
        'xem đồng hồ watch',
        'he he vui quá',
        'chào buổi sáng',
        'trời nóng hít không nổi',
        'apple watch của tôi',
        'heat index hôm nay bao nhiêu',
        'chỉ số nóng bức ở Huế',
        'cho tôi xem cảnh báo',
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
        'xin chào HeatWatch thời tiết ở Huế',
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
        // Lỗi lúc 0 s → nghỉ 3 s → lỗi → nghỉ 10 s → lỗi → nghỉ 30 s → lỗi.
        await tester.pump(const Duration(milliseconds: 100));
        expect(voice.listens, 1);
        expect(wake.state.value, WakeListenState.retrying);
        await tester.pump(const Duration(seconds: 3));
        expect(voice.listens, 2);
        await tester.pump(const Duration(seconds: 10));
        expect(voice.listens, 3);
        await tester.pump(const Duration(seconds: 29));
        expect(voice.listens, 3);
        await tester.pump(const Duration(seconds: 1));
        expect(voice.listens, 4);
        // Không bỏ hẳn: vẫn đang chạy, chờ nghe lại.
        expect(wake.running, isTrue);
        wake.dispose();
      },
    );

    testWidgets('after an error it listens again and still hears the call', (
      tester,
    ) async {
      final voice = ScriptVoice(
        ['xin chào HeatWatch'],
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
      final voice = ScriptVoice(['xin chào HeatWatch']);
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
