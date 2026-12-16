Future<String?> streamAndTranscribe({
  required String sttUrl,
  required void Function(String text) onPartial,
  bool Function(String)? wakePhraseMatches,
}) async => null;

void finishLiveMic() {}

Future<void> cancelLiveMic() async {}
