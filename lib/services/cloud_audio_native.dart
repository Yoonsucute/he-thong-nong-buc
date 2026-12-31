import 'dart:async';

import 'package:audioplayers/audioplayers.dart';

const cloudAudioSupported = true;

AudioPlayer? _player;
Completer<bool>? _activeDone;
Future<void> _stopping = Future.value();
int _generation = 0;

Future<void> _stopPlayback() {
  final player = _player;
  final done = _activeDone;
  _activeDone = null;
  _stopping = _stopping.then((_) async {
    try {
      await player?.stop();
    } catch (_) {
      // The player may already be stopped.
    }
    if (done != null && !done.isCompleted) done.complete(true);
  });
  return _stopping;
}

Future<bool> playAudioUrl(String url, {required Duration timeout}) async {
  final generation = ++_generation;
  await _stopPlayback();
  if (generation != _generation) return true;

  final player = _player ??= AudioPlayer();
  final done = _activeDone = Completer<bool>();
  final complete = player.onPlayerComplete.listen((_) {
    if (!done.isCompleted) done.complete(true);
  });
  try {
    await player.play(UrlSource(url));
    return await done.future.timeout(
      timeout,
      onTimeout: () async {
        if (generation != _generation) return true;
        await _stopPlayback();
        return false;
      },
    );
  } catch (_) {
    return generation != _generation;
  } finally {
    await complete.cancel();
    if (identical(_activeDone, done)) _activeDone = null;
  }
}

Future<void> stopAudio() {
  _generation++;
  return _stopPlayback();
}
