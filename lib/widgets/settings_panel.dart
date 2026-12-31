import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../services/account_session.dart';
import '../services/api_service.dart';
import '../services/app_updater.dart';
import '../services/background_alerts.dart';
import '../services/wake_word.dart';
import '../theme/app_theme.dart';
import 'account_sheet.dart';
import 'dashboard_widgets.dart';
import 'notify_consent.dart';

/// Cài đặt của app: app dùng tự do, không cần tài khoản nên chỉ có tùy chọn giao diện.
class SettingsPanel extends StatefulWidget {
  const SettingsPanel({
    super.key,
    required this.serverUrl,
    required this.onOpenServerSettings,
    this.api,
    this.account,
    this.wakeWord,
    this.onWakeWordChanged,
    this.wakeState,
    this.onRetryWake,
  });

  static const String appVersion = '1.0.0';
  static const String appBuild = '1';

  final String serverUrl;
  final VoidCallback onOpenServerSettings;

  /// Có (cùng [account]) thì hiện thẻ Tài khoản và thẻ nhận cảnh báo qua
  /// Telegram/Zalo.
  final ApiService? api;
  final AccountSession? account;

  /// Câu gọi "Xin chào trợ lý AI" đang bật hay tắt; null thì không hiện công
  /// tắc.
  final bool? wakeWord;
  final ValueChanged<bool>? onWakeWordChanged;

  /// Nghe câu gọi đang bị chặn micro / đang chờ thử lại thì báo kèm nút
  /// "Thử lại".
  final WakeListenState? wakeState;
  final VoidCallback? onRetryWake;

  @override
  State<SettingsPanel> createState() => _SettingsPanelState();
}

class _SettingsPanelState extends State<SettingsPanel> {
  bool _backgroundAlerts = true;
  InstalledAppVersion? _installedVersion;

  @override
  void initState() {
    super.initState();
    if (BackgroundAlerts.supported) _loadBackgroundAlerts();
    _loadAppVersion();
  }

  Future<void> _loadAppVersion() async {
    final v = await AppUpdater.currentVersion();
    if (mounted) setState(() => _installedVersion = v);
  }

  Future<void> _loadBackgroundAlerts() async {
    try {
      final enabled = await BackgroundAlerts.isEnabled();
      if (mounted) setState(() => _backgroundAlerts = enabled);
    } catch (_) {
      // Không đọc được bộ nhớ máy: giữ mặc định bật.
    }
  }

  Future<void> _setBackgroundAlerts(bool enabled) async {
    setState(() => _backgroundAlerts = enabled);
    try {
      await BackgroundAlerts.setEnabled(enabled);
    } catch (_) {
      // Máy không hỗ trợ tác vụ nền: công tắc vẫn lưu lựa chọn trên giao diện.
    }
  }

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    final s = AppStrings.of(context);
    final scope = AppScope.maybeOf(context);
    final isDarkNow = Theme.of(context).brightness == Brightness.dark;
    final language = scope?.language ?? AppLanguage.vi;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // 0. TÀI KHOẢN — đầu trang (chỉ cần cho cảnh báo qua Zalo / Telegram)
        if (widget.api != null && widget.account != null) ...[
          Container(
            decoration: elevatedCardDecoration(hw, radius: 22),
            padding: const EdgeInsets.all(18),
            child: AccountCard(api: widget.api!, session: widget.account!),
          ),
          const SizedBox(height: 14),
        ],

        // 1. GIAO DIỆN SÁNG / TỐI & NGÔN NGỮ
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

        // 2. THÔNG BÁO NỀN & TRỢ LÝ GIỌNG NÓI (ẩn địa chỉ máy chủ khỏi người dùng)
        if (BackgroundAlerts.supported || widget.wakeWord != null) ...[
          Container(
            decoration: elevatedCardDecoration(hw, radius: 22),
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (BackgroundAlerts.supported)
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    value: _backgroundAlerts,
                    onChanged: _setBackgroundAlerts,
                    secondary: Container(
                      width: 38,
                      height: 38,
                      decoration: BoxDecoration(
                        color: hw.turquoise.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(11),
                      ),
                      child: Icon(
                        Icons.notifications_active_outlined,
                        color: hw.turquoise,
                      ),
                    ),
                    title: Text(
                      s.backgroundAlertsTitle,
                      style: TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 14,
                        color: hw.ink,
                      ),
                    ),
                    subtitle: Text(
                      s.backgroundAlertsSubtitle,
                      style: TextStyle(fontSize: 12, color: hw.muted),
                    ),
                  ),
                if (widget.wakeWord case final wakeWord?)
                  SwitchListTile(
                    key: const ValueKey('wake-word-switch'),
                    contentPadding: EdgeInsets.zero,
                    value: wakeWord,
                    onChanged: widget.onWakeWordChanged,
                    secondary: Container(
                      width: 38,
                      height: 38,
                      decoration: BoxDecoration(
                        color: hw.turquoise.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(11),
                      ),
                      child: Icon(
                        Icons.record_voice_over_outlined,
                        color: hw.turquoise,
                      ),
                    ),
                    title: Text(
                      s.wakeWordTitle,
                      style: TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 14,
                        color: hw.ink,
                      ),
                    ),
                    subtitle: Text(
                      s.wakeWordSubtitle,
                      style: TextStyle(fontSize: 12, color: hw.muted),
                    ),
                  ),
                if (widget.wakeWord == true &&
                    (widget.wakeState == WakeListenState.blocked ||
                        widget.wakeState == WakeListenState.retrying))
                  Padding(
                    key: const ValueKey('wake-problem'),
                    padding: const EdgeInsets.only(left: 52, bottom: 6),
                    child: Row(
                      children: [
                        Icon(Icons.mic_off_outlined, size: 16, color: hw.muted),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            widget.wakeState == WakeListenState.blocked
                                ? s.wakeBlocked
                                : s.wakeRetrying,
                            style: TextStyle(fontSize: 12, color: hw.muted),
                          ),
                        ),
                        if (widget.onRetryWake != null)
                          TextButton(
                            key: const ValueKey('wake-retry'),
                            onPressed: widget.onRetryWake,
                            child: Text(s.wakeRetry),
                          ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 14),
        ],

        // 4. CẢNH BÁO QUA TELEGRAM
        if (widget.api != null && widget.account != null) ...[
          Container(
            decoration: elevatedCardDecoration(hw, radius: 22),
            padding: const EdgeInsets.all(18),
            child: NotifyChannelsCard(
              // Đổi máy chủ thì tải lại trạng thái kết nối.
              key: ValueKey(widget.api!.configuredUrl),
              api: widget.api!,
              session: widget.account!,
            ),
          ),
          const SizedBox(height: 14),
        ],

        // 5. PHIÊN BẢN ỨNG DỤNG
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
                    _installedVersion != null
                        ? 'v${_installedVersion!.version} (Build ${_installedVersion!.build})'
                        : 'v${SettingsPanel.appVersion} (Build ${SettingsPanel.appBuild})',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      color: hw.blue,
                    ),
                  ),
                ),
              ),
              if (widget.api != null) ...[
                const SizedBox(height: 8),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    key: const ValueKey('settings-support'),
                    onPressed: _openSupportDialog,
                    icon: const Icon(Icons.support_agent_rounded, size: 18),
                    label: Text(s.isVi ? 'Cần hỗ trợ' : 'Get support'),
                  ),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  Future<void> _openSupportDialog() async {
    final api = widget.api;
    if (api == null) return;
    final sent = await showDialog<bool>(
      context: context,
      builder: (_) => _SupportDialog(api: api, token: widget.account?.token),
    );
    if (sent == true && mounted) {
      ScaffoldMessenger.maybeOf(context)?.showSnackBar(
        SnackBar(content: Text(AppStrings.of(context).supportSent)),
      );
    }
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

/// Hộp thoại "Cần hỗ trợ": giữ ô mô tả trong State để chỉ hủy khi hộp thoại
/// đã đóng hẳn (sau hiệu ứng đóng).
class _SupportDialog extends StatefulWidget {
  const _SupportDialog({required this.api, this.token});

  final ApiService api;
  final String? token;

  @override
  State<_SupportDialog> createState() => _SupportDialogState();
}

class _SupportDialogState extends State<_SupportDialog> {
  static const _categories = [
    'Lỗi app',
    'Không nhận cảnh báo',
    'Tài khoản',
    'Khác',
  ];
  final _description = TextEditingController();
  var _category = _categories.first;
  String? _error;
  var _sending = false;

  @override
  void dispose() {
    _description.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    return AlertDialog(
      key: const ValueKey('support-dialog'),
      title: Text(s.supportTitle),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            DropdownButtonFormField<String>(
              key: const ValueKey('support-category'),
              initialValue: _category,
              decoration: InputDecoration(
                labelText: s.supportCategoryLabel,
                border: const OutlineInputBorder(),
              ),
              items: [
                for (final c in _categories)
                  DropdownMenuItem(
                    value: c,
                    child: Text(s.supportCategoryLabelFor(c)),
                  ),
              ],
              onChanged: _sending
                  ? null
                  : (v) {
                      if (v != null) setState(() => _category = v);
                    },
            ),
            const SizedBox(height: 12),
            TextField(
              key: const ValueKey('support-description'),
              controller: _description,
              maxLines: 4,
              maxLength: 2000,
              enabled: !_sending,
              decoration: InputDecoration(
                labelText: s.supportDescLabel,
                hintText: s.supportDescHint,
                errorText: _error,
                border: const OutlineInputBorder(),
              ),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _sending ? null : () => Navigator.of(context).pop(false),
          child: Text(s.cancel),
        ),
        FilledButton(
          key: const ValueKey('support-submit-btn'),
          onPressed: _sending
              ? null
              : () async {
                  final desc = _description.text.trim();
                  if (desc.isEmpty) {
                    setState(() => _error = s.supportNeedDesc);
                    return;
                  }
                  setState(() {
                    _sending = true;
                    _error = null;
                  });
                  try {
                    await widget.api.submitSupport(
                      category: _category,
                      description: desc,
                      token: widget.token,
                    );
                    if (context.mounted) {
                      Navigator.of(context).pop(true);
                    }
                  } catch (err) {
                    if (!mounted) return;
                    setState(() {
                      _sending = false;
                      _error = '$err';
                    });
                  }
                },
          child: _sending
              ? const SizedBox(
                  width: 16,
                  height: 16,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : Text(s.supportSend),
        ),
      ],
    );
  }
}
