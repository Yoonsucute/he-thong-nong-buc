import 'dart:math';

import 'package:flutter/foundation.dart';

/// Thao tác trợ lý giọng nói trả về sau khi hiểu câu nói (POST /api/assistant).
enum AssistantAction {
  rainRoute,
  weatherAt,
  openTab,
  locateMe,
  answer,

  /// Bắt đầu dẫn đường từng bước theo tuyến đã tìm.
  navStart,

  /// Dừng dẫn đường.
  navStop,

  /// Đi sai, đi lạc hoặc muốn tuyến khác: tìm lại đường từ vị trí hiện tại.
  reroute,
}

class AssistantCommand {
  const AssistantCommand({
    required this.action,
    required this.reply,
    this.origin = '',
    this.destination = '',
    this.place = '',
    this.tab = '',
    this.awaiting = '',
    this.departMinutes = 0,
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

  /// Trợ lý vừa hỏi lại và chờ người dùng trả lời: "destination" (nơi đến)
  /// hoặc "confirm_nav" (có bắt đầu dẫn đường không). Rỗng nếu không hỏi.
  final String awaiting;

  /// Số phút từ lúc trợ lý trả lời đến giờ khởi hành người dùng nói ("lúc 3
  /// giờ chiều", "30 phút nữa"); 0 = đi ngay. Tối đa [maxDepartMinutes].
  final int departMinutes;

  /// Dự báo chỉ số nóng bức (LSTM) chỉ có cho 5 giờ tới.
  static const maxDepartMinutes = 300;

  /// Giờ khởi hành tính từ [now], hoặc null nếu đi ngay.
  DateTime? departureFrom(DateTime now) =>
      departMinutes > 2 ? now.add(Duration(minutes: departMinutes)) : null;

  /// true khi Claude hiểu câu nói, false khi máy chủ dùng bộ luật có sẵn.
  final bool fromAi;

  /// Câu trả lời chỉ để nói chuyện, không cần app làm gì.
  bool get isConversation => action == AssistantAction.answer;

  static const _actions = {
    'rain_route': AssistantAction.rainRoute,
    'weather_at': AssistantAction.weatherAt,
    'open_tab': AssistantAction.openTab,
    'locate_me': AssistantAction.locateMe,
    'answer': AssistantAction.answer,
    'nav_start': AssistantAction.navStart,
    'nav_stop': AssistantAction.navStop,
    'reroute': AssistantAction.reroute,
  };

  /// "departure": trợ lý vừa hỏi lại giờ khởi hành (giờ đã nói quá 5 giờ).
  /// "origin": app không lấy được GPS nên hỏi người dùng đang ở đâu.
  /// "intent", "confirm_route", "confirm_weather", "plan_time": câu nói có tên
  /// nơi nhưng chưa rõ muốn làm gì, nên trợ lý hỏi lại (tìm đường hay xem thời
  /// tiết, có muốn... không, đi lúc mấy giờ) thay vì tự đoán.
  static const awaitingValues = {
    '',
    'destination',
    'confirm_nav',
    'departure',
    'origin',
    'intent',
    'confirm_route',
    'confirm_weather',
    'plan_time',
    'confirm_origin',
  };

  /// Câu chờ trả lời cần nhớ chuyến đi (hoặc nơi) đang hỏi dở.
  /// "confirm_origin": trợ lý hỏi có xuất phát từ vị trí hiện tại không.
  static const tripAwaiting = {
    'departure',
    'origin',
    'intent',
    'confirm_route',
    'confirm_weather',
    'plan_time',
    'confirm_origin',
  };

  /// Chuyến đi cần nhớ khi trợ lý hỏi lại giờ đi (quá 5 giờ dự báo) hoặc nơi
  /// đi (không có GPS): lượt sau người dùng chỉ cần nói giờ hoặc nơi đứng.
  Map<String, String>? get pendingTrip => tripAwaiting.contains(awaiting)
      ? {
          'origin': origin,
          'destination': destination,
          'depart_minutes': '$departMinutes',
        }
      : null;

  /// Nơi câu lệnh nhắc tới: nơi xem thời tiết, hoặc nơi đến.
  String get mentionedPlace => place.isNotEmpty ? place : destination;

  static AssistantCommand fromJson(Map<String, dynamic> json) {
    String text(String key) => (json[key] ?? '').toString().trim();
    final action = _actions[text('action')];
    if (action == null) throw const FormatException('unknown action');
    final awaiting = text('awaiting');
    final rawDepart = json['depart_minutes'];
    final depart = rawDepart is num && rawDepart.isFinite
        ? rawDepart.round()
        : int.tryParse(text('depart_minutes')) ?? 0;
    return AssistantCommand(
      action: action,
      reply: text('reply'),
      origin: text('origin'),
      destination: text('destination'),
      place: text('place'),
      tab: text('tab'),
      awaiting: awaitingValues.contains(awaiting) ? awaiting : '',
      departMinutes: depart.clamp(0, maxDepartMinutes),
      fromAi: const {'claude', 'gemini'}.contains(text('source')),
    );
  }
}

/// Một lượt nói trong khung trò chuyện.
class ChatTurn {
  const ChatTurn.user(this.text) : fromUser = true;
  const ChatTurn.assistant(this.text) : fromUser = false;
  final String text;
  final bool fromUser;

  Map<String, String> toJson() => {
    'role': fromUser ? 'user' : 'assistant',
    'text': text,
  };
}

/// Cuộc trò chuyện với trợ lý: giữ vài lượt gần nhất và câu trợ lý đang chờ
/// người dùng trả lời, để lượt sau hiểu được câu nói tiếp nối.
class AssistantConversation extends ChangeNotifier {
  AssistantConversation({DateTime Function()? clock})
    : _clock = clock ?? DateTime.now;

  /// Quá lâu không nói gì thì bắt đầu cuộc trò chuyện mới.
  static const idleLimit = Duration(minutes: 5);
  static const maxTurns = 12;

  final DateTime Function() _clock;
  final List<ChatTurn> _turns = [];
  String _awaiting = '';
  Map<String, String>? _trip;
  String? _lastPlace;
  DateTime? _lastAt;

  List<ChatTurn> get turns => List.unmodifiable(_turns);
  String get awaiting => _awaiting;

  /// Mã phiên chat: tạo một lần cho mỗi cuộc trò chuyện, gửi kèm mọi câu để
  /// máy chủ giữ hội thoại cho Gemini (nhớ ngữ cảnh). Cuộc trò chuyện mới
  /// (quá lâu không nói) thì có mã mới.
  String get sessionId => _sessionId;
  String _sessionId = _newSessionId();

  static String _newSessionId() {
    const chars =
        'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
    final random = Random.secure();
    return List.generate(24, (_) => chars[random.nextInt(chars.length)]).join();
  }

  /// Nơi trợ lý vừa nhắc tới (vừa xem thời tiết, vừa tìm đường, vừa hỏi lại),
  /// để hiểu "đến đó", "ở đó" ở lượt sau.
  String? get lastPlace => _lastPlace;

  /// Chuyến đi đang chờ người dùng nói lại giờ khởi hành (nơi đi, nơi đến),
  /// để lượt sau chỉ cần nói giờ là tìm đường luôn.
  Map<String, String>? get trip =>
      AssistantCommand.tripAwaiting.contains(_awaiting) ? _trip : null;

  void _touch() {
    final now = _clock();
    if (_lastAt != null && now.difference(_lastAt!) > idleLimit) {
      _turns.clear();
      _awaiting = '';
      _trip = null;
      _lastPlace = null;
      _sessionId = _newSessionId();
    }
    _lastAt = now;
  }

  /// Bỏ hội thoại cũ nếu đã quá lâu; gọi khi mở khung trợ lý.
  void refresh() {
    if (_lastAt != null && _clock().difference(_lastAt!) > idleLimit) {
      _turns.clear();
      _awaiting = '';
      _trip = null;
      _lastPlace = null;
      _lastAt = null;
      _sessionId = _newSessionId();
      notifyListeners();
    }
  }

  void addUser(String text) {
    _touch();
    _turns.add(ChatTurn.user(text));
    _trim();
    notifyListeners();
  }

  /// Gỡ câu người dùng vừa thêm khi gửi máy chủ thất bại (400/429/mất mạng),
  /// tránh để câu lỗi không có câu đáp lọt vào context.history ở các lượt sau.
  void removePendingUser(String text) {
    if (_turns.isNotEmpty && _turns.last.fromUser && _turns.last.text == text) {
      _turns.removeLast();
      notifyListeners();
    }
  }

  /// Câu trợ lý nói; [awaiting] là câu nó đang chờ người dùng trả lời,
  /// [place] là nơi câu đó nhắc tới (nếu có).
  void addAssistant(
    String text, {
    String awaiting = '',
    Map<String, String>? trip,
    String place = '',
  }) {
    _touch();
    if (place.trim().isNotEmpty) _lastPlace = place.trim();
    if (text.trim().isNotEmpty) _turns.add(ChatTurn.assistant(text));
    _awaiting = AssistantCommand.awaitingValues.contains(awaiting)
        ? awaiting
        : '';
    if (trip != null) {
      _trip = Map.unmodifiable(trip);
    } else if (!AssistantCommand.tripAwaiting.contains(_awaiting)) {
      _trip = null;
    }
    _trim();
    notifyListeners();
  }

  void clearAwaiting() {
    if (_awaiting.isEmpty) return;
    _awaiting = '';
    notifyListeners();
  }

  void _trim() {
    if (_turns.length > maxTurns) {
      _turns.removeRange(0, _turns.length - maxTurns);
    }
  }

  /// Vài lượt gần nhất gửi kèm câu nói. Câu người dùng vừa nói (đang gửi đi
  /// trong trường text) không lặp lại ở đây.
  List<Map<String, String>> history() {
    final past = _turns.isNotEmpty && _turns.last.fromUser
        ? _turns.sublist(0, _turns.length - 1)
        : _turns;
    return [
      for (final turn in past.skip(past.length > 8 ? past.length - 8 : 0))
        turn.toJson(),
    ];
  }
}
