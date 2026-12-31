import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/live_mic_native.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
  const channel = MethodChannel('com.llfbandit.record/messages');
  final asked = <bool>[];

  setUp(() {
    asked.clear();
    SharedPreferences.setMockInitialValues({});
    messenger.setMockMethodCallHandler(channel, (call) async {
      if (call.method != 'hasPermission') return null;
      asked.add((call.arguments as Map)['request'] as bool? ?? true);
      return false; // Người dùng từ chối micro.
    });
  });
  tearDown(() => messenger.setMockMethodCallHandler(channel, null));

  Future<String?> listen({bool wake = true}) => streamAndTranscribe(
    sttUrl: 'http://localhost/api/assistant/transcribe',
    onPartial: (_) {},
    wakePhraseMatches: wake ? (_) => false : null,
  );

  test(
    'denied microphone is asked once by the wake phrase, not in a loop',
    () async {
      for (var i = 0; i < 4; i++) {
        expect(await listen(), isNull);
        expect(wakeMicDenied, isTrue);
      }
      expect(asked, [true, false, false, false]);
    },
  );

  test('retry may ask again, and tapping the assistant always may', () async {
    await listen();
    await allowWakeMicPrompt();
    await listen();
    await listen(wake: false);
    expect(asked, [true, true, true]);
    expect(wakeMicDenied, isFalse);
  });
}
