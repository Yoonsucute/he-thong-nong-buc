import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart' show SpeechToText;
import 'package:speech_to_text_platform_interface/speech_to_text_platform_interface.dart';

import 'package:he_thong_nong_buc/services/voice_io.dart';

/// Nhận dạng giọng nói giả, báo sự kiện như Chrome (Web Speech): bật xong
/// mới báo "listening"; dừng thì báo "notListening" rồi "done".
class FakeSpeechPlatform extends SpeechToTextPlatform {
  final calls = <String>[];
  bool heard = false;

  @override
  Future<bool> initialize({
    debugLogging = false,
    List<SpeechConfigOption>? options,
  }) async => true;

  @override
  Future<bool> hasPermission() async => true;

  @override
  Future<bool> listen({
    String? localeId,
    partialResults = true,
    onDevice = false,
    int listenMode = 0,
    sampleRate = 0,
    SpeechListenOptions? options,
  }) async {
    calls.add('listen');
    heard = false;
    Timer(const Duration(milliseconds: 250), () => onStatus?.call('listening'));
    return true;
  }

  /// Người dùng nói [words] (kết quả tạm, như Chrome gửi khi đang nghe).
  void say(String words) {
    heard = true;
    final result = SpeechRecognitionResult([
      SpeechRecognitionWords(words, null, .9),
    ], ResultType.partial.value);
    onTextRecognition?.call(jsonEncode(result.toJson()));
  }

  @override
  Future<void> stop() async {
    calls.add('stop');
    Timer(const Duration(milliseconds: 300), () {
      onStatus?.call('notListening');
      onStatus?.call(heard ? 'done' : 'doneNoResult');
    });
  }

  @override
  Future<void> cancel() async => calls.add('cancel');

  @override
  Future<List<dynamic>> locales() async => const [];
}

void main() {
  late FakeSpeechPlatform platform;
  setUp(() => SpeechToTextPlatform.instance = platform = FakeSpeechPlatform());

  testWidgets(
    'user who starts talking 2.5 s after the mic opens is still heard',
    (tester) async {
      final voice = DeviceVoiceIO.forTest(SpeechToText.withMethodChannel());
      String? said;
      await voice.listen(
        onWords: (words, done) {
          if (done) said = words;
        },
        onError: (_) {},
      );
      await tester.pump(const Duration(milliseconds: 300)); // micro đã bật
      // Lỗi 08/12: micro tự tắt ở giây thứ 3 trước khi người dùng kịp nói.
      await tester.pump(const Duration(milliseconds: 2400));
      expect(platform.calls, isNot(contains('stop')));
      platform.say('thời tiết');
      await tester.pump(const Duration(seconds: 1));
      platform.say('thời tiết ở Đà Lạt');
      // Đang nói (chưa im 3 giây): chưa tắt micro.
      await tester.pump(const Duration(seconds: 2));
      expect(platform.calls, isNot(contains('stop')));
      // Im 3 giây sau chữ cuối: xong câu, gửi cả câu.
      await tester.pump(const Duration(milliseconds: 1200));
      expect(platform.calls, contains('stop'));
      await tester.pump(const Duration(seconds: 3));
      expect(said, 'thời tiết ở Đà Lạt');
    },
  );

  testWidgets('silence still ends the turn, after waiting for speech', (
    tester,
  ) async {
    final voice = DeviceVoiceIO.forTest(SpeechToText.withMethodChannel());
    String? said;
    await voice.listen(
      onWords: (words, done) {
        if (done) said = words;
      },
      onError: (_) {},
    );
    await tester.pump(const Duration(seconds: 5));
    expect(platform.calls, isNot(contains('stop')));
    await tester.pump(DeviceVoiceIO.waitForSpeech);
    expect(platform.calls, contains('stop'));
    await tester.pump(const Duration(seconds: 3));
    expect(said, '');
  });
}
