/// Tài khoản người dùng như máy chủ trả về.
class AccountUser {
  const AccountUser({
    this.uid = '',
    this.fullName = '',
    this.email = '',
    this.role = 'user',
    this.emailVerified = false,
    this.phoneMasked = '',
    this.mustChangePassword = false,
    this.links = const [],
    this.telegramChatId,
    this.telegramName = '',
    this.avatarVersion,
  });

  static AccountUser? tryParse(Map<String, dynamic> json) {
    final phone = json['phone_masked'] is String ? json['phone_masked'] as String : '';
    final email = json['email'] is String ? json['email'] as String : '';
    final fullName = json['full_name'] is String ? json['full_name'] as String : '';
    if (phone.isEmpty && email.isEmpty) return null;
    final links = json['links'];
    final tgChat = json['telegram_chat_id'];
    return AccountUser(
      uid: json['uid'] is String ? json['uid'] as String : '',
      fullName: fullName,
      email: email,
      role: json['role'] is String && (json['role'] as String).isNotEmpty
          ? json['role'] as String
          : 'user',
      emailVerified: json['email_verified'] == true,
      phoneMasked: phone,
      mustChangePassword: json['must_change_password'] == true,
      links: [
        if (links is List)
          for (final row in links)
            if (row is Map && row['channel'] is String) '${row['channel']}',
      ],
      telegramChatId: tgChat is String && tgChat.isNotEmpty ? tgChat : null,
      telegramName: json['telegram_name'] is String ? json['telegram_name'] : '',
      avatarVersion: json['avatar_version'] is String ? json['avatar_version'] : null,
    );
  }

  final String uid;
  final String fullName;
  final String email;
  final String role;
  final bool emailVerified;
  final String phoneMasked;

  /// Đang dùng mật khẩu tạm quản trị viên đặt: phải đổi trước khi dùng tiếp.
  final bool mustChangePassword;

  /// Kênh đã liên kết (telegram).
  final List<String> links;

  /// Chat ID Telegram đã liên kết (null nếu chưa liên kết).
  final String? telegramChatId;
  final String telegramName;

  /// Đổi mỗi lần đổi ảnh đại diện; null khi chưa đặt ảnh.
  final String? avatarVersion;

  String get displayName =>
      fullName.isNotEmpty ? fullName : (email.isNotEmpty ? email : phoneMasked);
}

/// Kết quả đăng ký / đăng nhập / đổi mật khẩu: token phiên và tài khoản.
class AccountAuth {
  const AccountAuth({required this.token, required this.user});

  static AccountAuth? tryParse(Map<String, dynamic> json) {
    final token = json['token'];
    final user = json['user'];
    if (token is! String || !RegExp(r'^[A-Za-z0-9_-]{20,128}$').hasMatch(token)) {
      return null;
    }
    final parsed = user is Map
        ? AccountUser.tryParse(Map<String, dynamic>.from(user))
        : null;
    return parsed == null ? null : AccountAuth(token: token, user: parsed);
  }

  final String token;
  final AccountUser user;
}
