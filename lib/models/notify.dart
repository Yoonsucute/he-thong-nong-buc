/// Kênh nhắn cảnh báo (Telegram, Zalo) như máy chủ báo.
class NotifyChannel {
  const NotifyChannel({
    required this.id,
    required this.name,
    required this.available,
    required this.linked,
    this.linkedName = '',
  });

  factory NotifyChannel.fromJson(Map<String, dynamic> json) => NotifyChannel(
    id: '${json['id'] ?? ''}',
    name: '${json['name'] ?? json['id'] ?? ''}',
    available: json['available'] == true,
    linked: json['linked'] == true,
    linkedName: json['linked_name'] is String ? json['linked_name'] : '',
  );

  final String id, name;

  /// Máy chủ đã cài bot cho kênh này.
  final bool available;

  /// Máy này đã nhận cảnh báo qua kênh này.
  final bool linked;
  final String linkedName;
}

/// Mã 6 số để gửi cho bot.
class NotifyLink {
  const NotifyLink({
    required this.channel,
    required this.code,
    this.url,
    this.bot = '',
    this.expiresIn = const Duration(minutes: 10),
  });

  static NotifyLink? tryParse(Map<String, dynamic> json) {
    final code = json['code'];
    final channel = json['channel'];
    if (code is! String || !RegExp(r'^\d{6}$').hasMatch(code)) return null;
    if (channel is! String || channel.isEmpty) return null;
    final url = json['url'];
    final seconds = json['expires_in'];
    return NotifyLink(
      channel: channel,
      code: code,
      url: url is String && url.startsWith('https://') ? url : null,
      bot: json['bot'] is String ? json['bot'] : '',
      expiresIn: Duration(
        seconds: seconds is num && seconds > 0 ? seconds.toInt() : 600,
      ),
    );
  }

  final String channel, code, bot;

  /// Đường dẫn mở chat với bot (Telegram tự gửi mã khi bấm Bắt đầu).
  final String? url;
  final Duration expiresIn;
}

class NotifyLinkStatus {
  const NotifyLinkStatus(this.status, {this.name = ''});

  factory NotifyLinkStatus.fromJson(Map<String, dynamic> json) =>
      NotifyLinkStatus(
        json['status'] is String ? json['status'] : 'expired',
        name: json['name'] is String ? json['name'] : '',
      );

  final String status, name;
  bool get linked => status == 'linked';
  bool get pending => status == 'pending';
}
