import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../services/auth_controller.dart';
import '../services/avatar_picker.dart';
import '../theme/app_theme.dart';
import 'dashboard_widgets.dart';

class SettingsPanel extends StatefulWidget {
  const SettingsPanel({
    super.key,
    required this.serverUrl,
    required this.onOpenServerSettings,
  });

  static const String appVersion = '1.0.0';
  static const String appBuild = '1';

  final String serverUrl;
  final VoidCallback onOpenServerSettings;

  @override
  State<SettingsPanel> createState() => _SettingsPanelState();
}

class _SettingsPanelState extends State<SettingsPanel> {
  String _displayName = 'Lê Đức Tiến';
  String _username = 'leductienhtyn@gmail.com';
  Uint8List? _avatarBytes;
  int _presetAvatarIndex = 0;

  static const _presetAvatars = [
    (icon: Icons.person_rounded, color: Color(0xFF2563EB)),
    (icon: Icons.wb_sunny_rounded, color: Color(0xFFEA580C)),
    (icon: Icons.two_wheeler_rounded, color: Color(0xFF0D9488)),
    (icon: Icons.sensors_rounded, color: Color(0xFF7C3AED)),
  ];

  Future<void> _pickAvatar(AppStrings s) async {
    final bytes = await pickAvatarImageBytes();
    if (!mounted) return;
    if (bytes != null && bytes.isNotEmpty) {
      final auth = AuthScope.maybeOf(context);
      String? err;
      if (auth != null) {
        err = await auth.updateAvatarBytes(bytes);
      } else {
        setState(() => _avatarBytes = bytes);
      }
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            err ??
                (s.isVi
                    ? 'Đã cập nhật ảnh đại diện mới.'
                    : 'Profile picture updated.'),
          ),
        ),
      );
    }
  }

  void _openEditProfileDialog(HeatWatchColors hw, AppStrings s) {
    final auth = AuthScope.maybeOf(context);
    final user = auth?.currentUser;
    final nameCtrl = TextEditingController(
      text: user?.displayName ?? _displayName,
    );
    final emailCtrl = TextEditingController(text: user?.email ?? _username);
    final yearCtrl = TextEditingController(
      text: user?.birthYear?.toString() ?? '',
    );
    showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(s.isVi ? 'Chỉnh sửa tài khoản' : 'Edit Account'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: nameCtrl,
              decoration: InputDecoration(
                labelText: s.isVi ? 'Họ và tên' : 'Full name',
                prefixIcon: const Icon(Icons.badge_outlined),
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: emailCtrl,
              decoration: InputDecoration(
                labelText: s.isVi ? 'Tài khoản / Email' : 'Account / Email',
                prefixIcon: const Icon(Icons.alternate_email),
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: yearCtrl,
              keyboardType: TextInputType.number,
              maxLength: 4,
              decoration: InputDecoration(
                labelText: s.isVi ? 'Năm sinh' : 'Birth year',
                counterText: '',
                prefixIcon: const Icon(Icons.cake_outlined),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: Text(s.cancel),
          ),
          FilledButton(
            onPressed: () async {
              final nextName = nameCtrl.text.trim();
              final nextUser = emailCtrl.text.trim();
              if (nextName.isEmpty) return;
              if (auth != null) {
                final yearText = yearCtrl.text.trim();
                final year = int.tryParse(yearText);
                final yearError = yearText.isEmpty
                    ? null
                    : AuthController.birthYearError(year, isVi: s.isVi);
                final err =
                    yearError ??
                    await auth.updateProfile(
                      displayName: nextName,
                      email: nextUser.isEmpty
                          ? (user?.email ?? _username)
                          : nextUser,
                      birthYear: yearText.isEmpty ? null : year,
                    );
                if (err != null) {
                  if (mounted) {
                    ScaffoldMessenger.of(
                      context,
                    ).showSnackBar(SnackBar(content: Text(err)));
                  }
                  return;
                }
              } else {
                setState(() {
                  _displayName = nextName;
                  if (nextUser.isNotEmpty) _username = nextUser;
                });
              }
              if (dialogContext.mounted) Navigator.of(dialogContext).pop();
            },
            child: Text(s.isVi ? 'Lưu' : 'Save'),
          ),
        ],
      ),
    );
  }

  void _openChangePasswordDialog(HeatWatchColors hw, AppStrings s) {
    final auth = AuthScope.maybeOf(context);
    final oldCtrl = TextEditingController();
    final newCtrl = TextEditingController();
    final confirmCtrl = TextEditingController();
    String? errorText;

    showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setModalState) => AlertDialog(
          title: Text(s.isVi ? 'Thay đổi mật khẩu' : 'Change Password'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextField(
                  controller: oldCtrl,
                  obscureText: true,
                  decoration: InputDecoration(
                    labelText: s.isVi
                        ? 'Mật khẩu hiện tại'
                        : 'Current password',
                    prefixIcon: const Icon(Icons.lock_outline),
                  ),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: newCtrl,
                  obscureText: true,
                  decoration: InputDecoration(
                    labelText: s.isVi ? 'Mật khẩu mới' : 'New password',
                    prefixIcon: const Icon(Icons.vpn_key_outlined),
                  ),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: confirmCtrl,
                  obscureText: true,
                  decoration: InputDecoration(
                    labelText: s.isVi
                        ? 'Nhập lại mật khẩu mới'
                        : 'Confirm new password',
                    prefixIcon: const Icon(Icons.check_circle_outline),
                  ),
                ),
                if (errorText != null) ...[
                  const SizedBox(height: 10),
                  Text(
                    errorText!,
                    style: const TextStyle(
                      color: Color(0xFFDC2626),
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: Text(s.cancel),
            ),
            FilledButton(
              onPressed: () async {
                if (auth != null) {
                  final err = await auth.changePassword(
                    currentPassword: oldCtrl.text,
                    newPassword: newCtrl.text,
                    confirmPassword: confirmCtrl.text,
                    isVi: s.isVi,
                  );
                  if (!dialogContext.mounted) return;
                  if (err != null) {
                    setModalState(() => errorText = err);
                    return;
                  }
                } else {
                  final oldPass = oldCtrl.text;
                  final newPass = newCtrl.text;
                  final confirmPass = confirmCtrl.text;
                  if (oldPass.isEmpty ||
                      newPass.isEmpty ||
                      confirmPass.isEmpty) {
                    setModalState(() {
                      errorText = s.isVi
                          ? 'Vui lòng nhập đầy đủ các trường mật khẩu.'
                          : 'Please fill in all password fields.';
                    });
                    return;
                  }
                  if (newPass.length < 6) {
                    setModalState(() {
                      errorText = s.isVi
                          ? 'Mật khẩu mới cần ít nhất 6 ký tự.'
                          : 'New password must be at least 6 characters.';
                    });
                    return;
                  }
                  if (newPass != confirmPass) {
                    setModalState(() {
                      errorText = s.isVi
                          ? 'Xác nhận mật khẩu mới không khớp.'
                          : 'Password confirmation does not match.';
                    });
                    return;
                  }
                }
                if (!dialogContext.mounted || !mounted) return;
                Navigator.of(dialogContext).pop();
                ScaffoldMessenger.of(this.context).showSnackBar(
                  SnackBar(
                    content: Text(
                      s.isVi
                          ? 'Đã thay đổi mật khẩu thành công.'
                          : 'Password changed successfully.',
                    ),
                  ),
                );
              },
              child: Text(s.isVi ? 'Cập nhật' : 'Update'),
            ),
          ],
        ),
      ),
    );
  }

  static String ageGroupLabel(int age, {bool isVi = true}) {
    if (age < 18) return isVi ? 'dưới 18' : 'under 18';
    if (age <= 35) return '18–35';
    if (age <= 50) return '36–50';
    if (age <= 60) return '51–60';
    return isVi ? 'trên 60' : 'over 60';
  }

  Widget _ageAlertCard(
    HeatWatchColors hw,
    AppStrings s,
    AuthController auth,
    UserAccount user,
  ) {
    final enabled = user.ageAlertsEnabled;
    final age = user.age;
    final String detail;
    if (!enabled) {
      detail = s.isVi
          ? 'Đang tắt. Bật để nhận cảnh báo nắng nóng, tia UV theo tuổi của bạn hoặc xem cho người thân.'
          : 'Off. Turn on for heat & UV alerts by your age, or check for family.';
    } else if (age == null) {
      detail = s.isVi
          ? 'Chưa có năm sinh. Bấm "Sửa hồ sơ" để thêm năm sinh.'
          : 'No birth year yet. Tap "Edit" to add it.';
    } else {
      final group = ageGroupLabel(age, isVi: s.isVi);
      final sensitive = age < 18 || age > 50;
      detail = s.isVi
          ? 'Đang áp dụng nhóm $group tuổi (sinh năm ${user.birthYear}).'
                '${sensitive ? ' Nhóm nhạy cảm: cảnh báo nóng và tia UV sớm hơn 1 bậc.' : ''}'
          : 'Applying the $group age group (born ${user.birthYear}).'
                '${sensitive ? ' Sensitive group: earlier heat & UV warnings.' : ''}';
    }
    return Container(
      decoration: elevatedCardDecoration(hw, radius: 22),
      padding: const EdgeInsets.fromLTRB(18, 14, 12, 14),
      child: Row(
        children: [
          Container(
            width: 38,
            height: 38,
            decoration: BoxDecoration(
              color: const Color(0xFFEA580C).withValues(alpha: 0.14),
              borderRadius: BorderRadius.circular(11),
            ),
            child: const Icon(
              Icons.wb_sunny_outlined,
              color: Color(0xFFEA580C),
            ),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  s.isVi ? 'Cảnh báo theo độ tuổi' : 'Age-based alerts',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 14,
                    color: hw.ink,
                  ),
                ),
                const SizedBox(height: 3),
                Text(detail, style: TextStyle(fontSize: 12, color: hw.muted)),
              ],
            ),
          ),
          Switch(
            value: enabled,
            onChanged: (value) async {
              final err = await auth.setAgeAlerts(value);
              if (err != null && mounted) {
                ScaffoldMessenger.of(
                  context,
                ).showSnackBar(SnackBar(content: Text(err)));
              }
            },
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    final s = AppStrings.of(context);
    final scope = AppScope.maybeOf(context);
    final auth = AuthScope.maybeOf(context);
    final user = auth?.currentUser;
    final activeName = user?.displayName ?? _displayName;
    final activeEmail = user?.email ?? _username;
    final activeAvatarBytes = user != null ? user.avatarBytes : _avatarBytes;
    final activePresetIndex = user != null
        ? user.presetAvatarIndex
        : _presetAvatarIndex;
    final isDarkNow = Theme.of(context).brightness == Brightness.dark;
    final language = scope?.language ?? AppLanguage.vi;
    final preset = _presetAvatars[activePresetIndex % _presetAvatars.length];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // 1. TÀI KHOẢN & ẢNH ĐẠI DIỆN
        Container(
          decoration: elevatedCardDecoration(hw, radius: 22),
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Stack(
                    children: [
                      CircleAvatar(
                        radius: 34,
                        backgroundColor: preset.color.withValues(alpha: 0.18),
                        backgroundImage: activeAvatarBytes != null
                            ? MemoryImage(activeAvatarBytes)
                            : null,
                        child: activeAvatarBytes == null
                            ? Icon(preset.icon, size: 34, color: preset.color)
                            : null,
                      ),
                      Positioned(
                        right: 0,
                        bottom: 0,
                        child: InkWell(
                          onTap: () => _pickAvatar(s),
                          borderRadius: BorderRadius.circular(999),
                          child: Container(
                            padding: const EdgeInsets.all(6),
                            decoration: BoxDecoration(
                              color: hw.blue,
                              shape: BoxShape.circle,
                              border: Border.all(
                                color: hw.cardSurface,
                                width: 2,
                              ),
                            ),
                            child: const Icon(
                              Icons.camera_alt_rounded,
                              size: 14,
                              color: Colors.white,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          activeName,
                          style: Theme.of(context).textTheme.titleMedium
                              ?.copyWith(fontWeight: FontWeight.w800),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          activeEmail,
                          style: TextStyle(fontSize: 12.5, color: hw.muted),
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          children: [
                            FilledButton.tonalIcon(
                              onPressed: () => _pickAvatar(s),
                              icon: const Icon(
                                Icons.photo_library_outlined,
                                size: 16,
                              ),
                              label: Text(
                                s.isVi ? 'Chọn ảnh đại diện' : 'Choose Avatar',
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                            OutlinedButton.icon(
                              onPressed: () => _openEditProfileDialog(hw, s),
                              icon: const Icon(Icons.edit_outlined, size: 16),
                              label: Text(
                                s.isVi ? 'Sửa hồ sơ' : 'Edit',
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Text(
                    s.isVi ? 'Ảnh mẫu nhanh:' : 'Quick avatar:',
                    style: TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w600,
                      color: hw.muted,
                    ),
                  ),
                  const SizedBox(width: 10),
                  for (int i = 0; i < _presetAvatars.length; i++)
                    Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: InkWell(
                        borderRadius: BorderRadius.circular(999),
                        onTap: () {
                          if (auth != null) {
                            auth.updatePresetAvatar(i);
                          } else {
                            setState(() {
                              _avatarBytes = null;
                              _presetAvatarIndex = i;
                            });
                          }
                        },
                        child: Container(
                          padding: const EdgeInsets.all(6),
                          decoration: BoxDecoration(
                            color: _presetAvatars[i].color.withValues(
                              alpha: 0.16,
                            ),
                            shape: BoxShape.circle,
                            border: Border.all(
                              color:
                                  activeAvatarBytes == null &&
                                      activePresetIndex == i
                                  ? _presetAvatars[i].color
                                  : Colors.transparent,
                              width: 2,
                            ),
                          ),
                          child: Icon(
                            _presetAvatars[i].icon,
                            size: 16,
                            color: _presetAvatars[i].color,
                          ),
                        ),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 14),
              Divider(color: hw.cardBorder, height: 1),
              const SizedBox(height: 12),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: hw.blue.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(11),
                  ),
                  child: Icon(Icons.lock_reset_rounded, color: hw.blue),
                ),
                title: Text(
                  s.isVi ? 'Thay đổi mật khẩu' : 'Change Password',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 14,
                    color: hw.ink,
                  ),
                ),
                subtitle: Text(
                  s.isVi
                      ? 'Cập nhật mật khẩu bảo vệ tài khoản'
                      : 'Update your account password',
                  style: TextStyle(fontSize: 12, color: hw.muted),
                ),
                trailing: Icon(Icons.chevron_right_rounded, color: hw.muted),
                onTap: () => _openChangePasswordDialog(hw, s),
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),

        // 2. GIAO DIỆN SÁNG / TỐI & NGÔN NGỮ
        Container(
          decoration: elevatedCardDecoration(hw, radius: 22),
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                s.preferencesTitle,
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 14),
              Text(
                s.themeLabel.toUpperCase(),
                style: TextStyle(
                  fontSize: 10.5,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.8,
                  color: hw.muted,
                ),
              ),
              const SizedBox(height: 8),
              _segmentedBox(hw, [
                // Danh dau theo giao dien dang hien thi that su.
                _segItem(
                  hw,
                  label: s.themeLight,
                  icon: Icons.light_mode_outlined,
                  selected: !isDarkNow,
                  onTap: () => scope?.setThemeMode(ThemeMode.light),
                ),
                _segItem(
                  hw,
                  label: s.themeDark,
                  icon: Icons.dark_mode_outlined,
                  selected: isDarkNow,
                  onTap: () => scope?.setThemeMode(ThemeMode.dark),
                ),
              ]),
              const SizedBox(height: 16),
              Text(
                s.languageLabel.toUpperCase(),
                style: TextStyle(
                  fontSize: 10.5,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.8,
                  color: hw.muted,
                ),
              ),
              const SizedBox(height: 8),
              _segmentedBox(hw, [
                _segItem(
                  hw,
                  label: 'Tiếng Việt',
                  icon: Icons.language,
                  selected: language == AppLanguage.vi,
                  onTap: () => scope?.setLanguage(AppLanguage.vi),
                ),
                _segItem(
                  hw,
                  label: 'English',
                  icon: Icons.translate,
                  selected: language == AppLanguage.en,
                  onTap: () => scope?.setLanguage(AppLanguage.en),
                ),
              ]),
            ],
          ),
        ),
        const SizedBox(height: 14),

        // 3. CẢNH BÁO THEO ĐỘ TUỔI (gạt nút bật/tắt, lưu riêng từng tài khoản)
        if (user != null) ...[
          _ageAlertCard(hw, s, auth!, user),
          const SizedBox(height: 14),
        ],

        // 4. PHIÊN BẢN ỨNG DỤNG
        Container(
          decoration: elevatedCardDecoration(hw, radius: 22),
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                s.isVi ? 'Hệ thống & Phiên bản' : 'System & App Version',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 8),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: hw.blue.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(11),
                  ),
                  child: Icon(Icons.info_outline_rounded, color: hw.blue),
                ),
                title: Text(
                  s.isVi ? 'Phiên bản ứng dụng' : 'App Version',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 14,
                    color: hw.ink,
                  ),
                ),
                subtitle: Text(
                  'HeatWatch IoT · Flutter',
                  style: TextStyle(fontSize: 12, color: hw.muted),
                ),
                trailing: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: hw.blue.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    'v${SettingsPanel.appVersion} (Build ${SettingsPanel.appBuild})',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      color: hw.blue,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),

        // 4. ĐĂNG XUẤT (luôn nằm dưới cùng)
        if (auth != null) ...[
          const SizedBox(height: 14),
          Container(
            decoration: elevatedCardDecoration(hw, radius: 22),
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 6),
            child: ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Container(
                width: 38,
                height: 38,
                decoration: BoxDecoration(
                  color: const Color(0xFFDC2626).withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(11),
                ),
                child: const Icon(
                  Icons.logout_rounded,
                  color: Color(0xFFDC2626),
                ),
              ),
              title: Text(
                s.isVi ? 'Đăng xuất' : 'Sign Out',
                style: const TextStyle(
                  fontWeight: FontWeight.w700,
                  fontSize: 14,
                  color: Color(0xFFDC2626),
                ),
              ),
              subtitle: Text(
                s.isVi
                    ? 'Thoát về màn hình đăng nhập'
                    : 'Return to sign-in screen',
                style: TextStyle(fontSize: 12, color: hw.muted),
              ),
              trailing: Icon(Icons.chevron_right_rounded, color: hw.muted),
              onTap: auth.logout,
            ),
          ),
        ],
      ],
    );
  }

  Widget _segmentedBox(HeatWatchColors hw, List<Widget> children) => Container(
    padding: const EdgeInsets.all(4),
    decoration: BoxDecoration(
      color: hw.subtleSurface,
      borderRadius: BorderRadius.circular(13),
      border: Border.all(color: hw.cardBorder),
    ),
    child: Row(children: children),
  );

  Widget _segItem(
    HeatWatchColors hw, {
    required String label,
    required IconData icon,
    required bool selected,
    required VoidCallback onTap,
  }) => Expanded(
    child: InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(vertical: 9, horizontal: 6),
        decoration: BoxDecoration(
          gradient: selected
              ? LinearGradient(colors: [hw.blue, hw.turquoise])
              : null,
          borderRadius: BorderRadius.circular(10),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 15, color: selected ? Colors.white : hw.muted),
            const SizedBox(width: 5),
            Flexible(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: selected ? Colors.white : hw.ink,
                ),
              ),
            ),
          ],
        ),
      ),
    ),
  );
}
