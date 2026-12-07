import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/voice_io.dart';
import 'package:he_thong_nong_buc/services/wake_word.dart';

/// Micro giả: lượt nghe thứ n "nghe" câu thứ n; hết câu thì im lặng.
class ScriptVoice implements VoiceIO {
  ScriptVoice(this.script, {this.available = true, this.error});
  final List<String> script;
  final bool available;
  final String? error;
  int listens = 0;
  int stops = 0;

  @override
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
  }) async {
    listens++;
    if (!available) return false;
    final words = listens <= script.length ? script[listens - 1] : '';
    scheduleMicrotask(() {
      if (error != null) return onError(error!);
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
      'repeated errors (mic blocked, no network) stop after 3 tries',
      (tester) async {
        final voice = ScriptVoice([], error: 'network');
        final wake = WakeWordListener(voice: voice, onWake: (_) {})..start();
        await tester.pump(const Duration(seconds: 30));
        expect(voice.listens, 3);
        expect(wake.running, isFalse);
      },
    );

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
