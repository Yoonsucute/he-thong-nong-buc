/// Tài khoản người dùng như máy chủ trả về: số điện thoại luôn ở dạng che.
class AccountUser {
  const AccountUser({
    required this.phoneMasked,
    this.mustChangePassword = false,
    this.links = const [],
  });

  static AccountUser? tryParse(Map<String, dynamic> json) {
    final phone = json['phone_masked'];
    if (phone is! String || phone.isEmpty) return null;
    final links = json['links'];
    return AccountUser(
      phoneMasked: phone,
      mustChangePassword: json['must_change_password'] == true,
      links: [
        if (links is List)
          for (final row in links)
            if (row is Map && row['channel'] is String) '${row['channel']}',
      ],
    );
  }

  final String phoneMasked;

  /// Đang dùng mật khẩu tạm quản trị viên đặt: phải đổi trước khi dùng tiếp.
  final bool mustChangePassword;

  /// Kênh đã liên kết (telegram, zalo).
  final List<String> links;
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
