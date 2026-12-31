import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/voice_io.dart';
import 'package:he_thong_nong_buc/services/wake_word.dart';
import 'package:he_thong_nong_buc/services/wake_word_service.dart';

/// Micro giả: mỗi lượt nghe "nói" câu kế tiếp trong [script]; hết câu thì
/// im lặng (lượt treo tới khi bị dừng).
class _Mic implements VoiceIO {
  _Mic(this.script);
  final List<String> script;
  int listens = 0;
  int stops = 0;
  int _next = 0;

  @override
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
  }) async {
    listens++;
    if (_next < script.length) {
      final words = script[_next++];
      scheduleMicrotask(() => onWords(words, true));
    }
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
  late WakeWordService service;
  final owner = Object();

  setUp(() => service = WakeWordService());

  /// Dừng dịch vụ trong thân test (hẹn giờ phải xong trước khi test kết thúc).
  Future<void> finish(WidgetTester tester) async {
    service.detach(owner);
    await tester.pump(const Duration(seconds: 2));
  }

  testWidgets('after a command it goes back to waiting for the call', (
    tester,
  ) async {
    final mic = _Mic(['xin chào trợ lý', 'xin chào trợ lý']);
    final woke = <String>[];
    service
      ..attach(owner, voice: mic, onWake: woke.add)
      ..setEnabled(true);
    await tester.pump(const Duration(milliseconds: 500));
    expect(woke, ['']);
    expect(service.mode.value, WakeMode.command);
    // Trợ lý xong lệnh (đã quá thời gian chống mở chồng): chờ câu gọi lại.
    await tester.pump(const Duration(seconds: 2));
    service.endCommand();
    await tester.pump(const Duration(milliseconds: 500));
    expect(woke, ['', '']);
    expect(mic.listens, 2);
    await finish(tester);
  });

  testWidgets('the same utterance cannot open the assistant twice', (
    tester,
  ) async {
    final mic = _Mic(['xin chào trợ lý', 'xin chào trợ lý']);
    final woke = <String>[];
    service
      ..attach(owner, voice: mic, onWake: woke.add)
      ..setEnabled(true);
    await tester.pump(const Duration(milliseconds: 500));
    service.endCommand(); // trợ lý đóng ngay
    await tester.pump(const Duration(milliseconds: 500));
    expect(woke, ['']); // lần thứ hai trong 1,5 giây bị bỏ
    expect(service.mode.value, isNot(WakeMode.command));
    await finish(tester);
  });

  testWidgets('it waits while the app is busy talking', (tester) async {
    final mic = _Mic([]);
    var busy = true;
    service
      ..attach(owner, voice: mic, onWake: (_) {}, busy: () => busy)
      ..setEnabled(true);
    await tester.pump(const Duration(seconds: 1));
    expect(mic.listens, 0);
    busy = false;
    service.resume();
    await tester.pump(const Duration(milliseconds: 500));
    expect(mic.listens, 1);
    expect(service.mode.value, WakeMode.waiting);
    await finish(tester);
  });

  testWidgets('pauses in the background and listens again on resume', (
    tester,
  ) async {
    final mic = _Mic([]);
    service
      ..attach(owner, voice: mic, onWake: (_) {})
      ..setEnabled(true);
    await tester.pump(const Duration(milliseconds: 500));
    expect(mic.listens, 1);
    service.didChangeAppLifecycleState(AppLifecycleState.paused);
    await tester.pump(const Duration(seconds: 1));
    expect(mic.stops, greaterThan(0));
    expect(service.mode.value, WakeMode.off);
    service.didChangeAppLifecycleState(AppLifecycleState.resumed);
    await tester.pump(const Duration(milliseconds: 500));
    expect(mic.listens, 2);
    expect(service.mode.value, WakeMode.waiting);
    await finish(tester);
  });

  testWidgets('a listening turn that hangs is restarted', (tester) async {
    // Lượt nghe không bao giờ xong (kết nối mạng chết không báo đóng).
    final mic = _Mic([]);
    final listener = WakeWordListener(
      voice: mic,
      onWake: (_) {},
      maxTurn: const Duration(seconds: 30),
    )..start();
    await tester.pump(const Duration(seconds: 1));
    expect(mic.listens, 1);
    await tester.pump(const Duration(seconds: 30));
    expect(mic.stops, 1);
    expect(listener.state.value, WakeListenState.listening);
    await tester.pump(const Duration(seconds: 1));
    expect(mic.listens, 2);
    listener.dispose();
    await tester.pump(const Duration(seconds: 1));
  });
}
