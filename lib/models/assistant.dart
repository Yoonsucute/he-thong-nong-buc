/// Thao tác trợ lý giọng nói trả về sau khi hiểu câu nói (POST /api/assistant).
enum AssistantAction { rainRoute, weatherAt, openTab, locateMe, answer }

class AssistantCommand {
  const AssistantCommand({
    required this.action,
    required this.reply,
    this.origin = '',
    this.destination = '',
    this.place = '',
    this.tab = '',
    this.fromAi = false,
  });

  final AssistantAction action;

  /// Câu trả lời ngắn để hiện và đọc lên.
  final String reply;

  /// Nơi đi; rỗng nghĩa là vị trí hiện tại của người dùng.
  final String origin;
  final String destination;

  /// Nơi cần xem thời tiết; rỗng nghĩa là chỗ người dùng đang đứng.
  final String place;

  /// weather, map, alerts hoặc settings.
  final String tab;

  /// true khi Claude hiểu câu nói, false khi máy chủ dùng bộ luật có sẵn.
  final bool fromAi;

  static const _actions = {
    'rain_route': AssistantAction.rainRoute,
    'weather_at': AssistantAction.weatherAt,
    'open_tab': AssistantAction.openTab,
    'locate_me': AssistantAction.locateMe,
    'answer': AssistantAction.answer,
  };

  static AssistantCommand fromJson(Map<String, dynamic> json) {
    String text(String key) => (json[key] ?? '').toString().trim();
    final action = _actions[text('action')];
    if (action == null) throw const FormatException('unknown action');
    return AssistantCommand(
      action: action,
      reply: text('reply'),
      origin: text('origin'),
      destination: text('destination'),
      place: text('place'),
      tab: text('tab'),
      fromAi: text('source') == 'claude',
    );
  }
}
