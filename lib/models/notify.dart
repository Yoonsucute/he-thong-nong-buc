/// Kênh nhắn cảnh báo (Telegram, Zalo) như máy chủ báo.
class NotifyChannel {
  const NotifyChannel({
    required this.id,
    required this.name,
    required this.available,
    required this.linked,
    this.linkedName = '',
    this.botUrl = '',
  });

  factory NotifyChannel.fromJson(Map<String, dynamic> json) => NotifyChannel(
    id: '${json['id'] ?? ''}',
    name: '${json['name'] ?? json['id'] ?? ''}',
    available: json['available'] == true,
    linked: json['linked'] == true,
    linkedName: json['linked_name'] is String ? json['linked_name'] : '',
    botUrl: json['bot_url'] is String ? json['bot_url'] : '',
  );

  final String id, name;

  /// Máy chủ đã cài bot cho kênh này.
  final bool available;

  /// Máy này đã nhận cảnh báo qua kênh này.
  final bool linked;
  final String linkedName;
  final String botUrl;
}

/// Yêu cầu liên kết Telegram (`link_token` mở bot `t.me/<bot>?start=<link_token>`).
class NotifyLink {
  const NotifyLink({
    required this.channel,
    required this.linkToken,
    this.url,
    this.bot = '',
    this.expiresIn = const Duration(minutes: 10),
    this.resendCooldown = 60,
    this.codeResent = false,
  });

  static NotifyLink? tryParse(Map<String, dynamic> json) {
    final linkToken = json['link_token'];
    final code = json['code'];
    final String? token = linkToken is String && linkToken.isNotEmpty
        ? linkToken
        : (code is String && RegExp(r'^\d{6}$').hasMatch(code) ? code : null);
    final channel = json['channel'];
    if (token == null) return null;
    if (channel is! String || channel.isEmpty) return null;
    final url = json['url'];
    final seconds = json['expires_in'];
    final cooldown = json['resend_cooldown'];
    return NotifyLink(
      channel: channel,
      linkToken: token,
      url: url is String && url.startsWith('https://') ? url : null,
      bot: json['bot'] is String ? json['bot'] : '',
      expiresIn: Duration(
        seconds: seconds is num && seconds > 0 ? seconds.toInt() : 600,
      ),
      resendCooldown: cooldown is num && cooldown > 0 ? cooldown.toInt() : 60,
      codeResent: json['code_resent'] == true,
    );
  }

  final String channel, linkToken, bot;

  /// Đường dẫn mở chat với bot (`t.me/<bot>?start=<link_token>`).
  final String? url;
  final Duration expiresIn;
  final int resendCooldown;
  final bool codeResent;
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
