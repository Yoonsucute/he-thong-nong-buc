import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../l10n/app_strings.dart';
import '../services/account_session.dart';
import '../services/api_service.dart';

/// Ảnh đại diện của người dùng. Chạm vào để chọn ảnh trong máy, chụp ảnh mới
/// hoặc xóa ảnh. Chưa có ảnh thì hiện chữ cái đầu của tên.
class AccountAvatar extends StatefulWidget {
  const AccountAvatar({
    super.key,
    required this.api,
    required this.session,
    this.pickImage,
  });

  final ApiService api;
  final AccountSession session;

  /// Test truyền bản giả.
  final Future<Uint8List?> Function(ImageSource source)? pickImage;

  @override
  State<AccountAvatar> createState() => _AccountAvatarState();
}

class _AccountAvatarState extends State<AccountAvatar> {
  static const _maxBytes = 1536 * 1024;
  bool _busy = false;

  /// Thu nhỏ ngay trên máy để tải nhanh; ảnh gốc không gửi đi.
  static Future<Uint8List?> _pick(ImageSource source) async {
    final file = await ImagePicker().pickImage(
      source: source,
      maxWidth: 512,
      maxHeight: 512,
      imageQuality: 85,
      preferredCameraDevice: CameraDevice.front,
      requestFullMetadata: false,
    );
    return file?.readAsBytes();
  }

  void _say(String text) => ScaffoldMessenger.maybeOf(
    context,
  )?.showSnackBar(SnackBar(content: Text(text)));

  Future<void> _menu() async {
    final s = AppStrings.of(context);
    final hasImage = widget.session.user?.avatarVersion != null;
    final choice = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) {
        Widget item(String value, IconData icon, String label) => ListTile(
          key: ValueKey('avatar-$value'),
          leading: Icon(icon),
          title: Text(label),
          onTap: () => Navigator.of(sheetContext).pop(value),
        );
        return SafeArea(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              item(
                'gallery',
                Icons.photo_library_outlined,
                s.isVi ? 'Chọn ảnh trong máy' : 'Choose a photo',
              ),
              item(
                'camera',
                Icons.photo_camera_outlined,
                s.isVi ? 'Chụp ảnh mới' : 'Take a photo',
              ),
              if (hasImage)
                item(
                  'remove',
                  Icons.delete_outline_rounded,
                  s.isVi ? 'Xóa ảnh đại diện' : 'Remove photo',
                ),
            ],
          ),
        );
      },
    );
    if (choice == null || !mounted) return;
    await _apply(choice, s);
  }

  Future<void> _apply(String choice, AppStrings s) async {
    final token = widget.session.token;
    if (token == null || _busy) return;
    setState(() => _busy = true);
    try {
      if (choice == 'remove') {
        await widget.session.updateUser(await widget.api.removeAvatar(token));
        return;
      }
      final Uint8List? bytes;
      try {
        bytes = await (widget.pickImage ?? _pick)(
          choice == 'camera' ? ImageSource.camera : ImageSource.gallery,
        );
      } catch (_) {
        if (mounted) {
          _say(
            s.isVi
                ? 'Không mở được ảnh. Kiểm tra quyền ảnh hoặc máy ảnh của HeatWatch.'
                : 'Could not open the photo. Check photo or camera permission.',
          );
        }
        return;
      }
      if (bytes == null) return; // Người dùng bỏ ngang.
      if (bytes.length > _maxBytes) {
        if (mounted) {
          _say(
            s.isVi
                ? 'Ảnh quá lớn. Hãy chọn ảnh khác.'
                : 'The photo is too large. Choose another one.',
          );
        }
        return;
      }
      await widget.session.updateUser(await widget.api.setAvatar(token, bytes));
      if (mounted) {
        _say(s.isVi ? 'Đã đổi ảnh đại diện.' : 'Profile photo updated.');
      }
    } catch (error) {
      if (!await widget.session.handleError(error) && mounted) {
        _say(s.accountProblem(error));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final colors = Theme.of(context).colorScheme;
    final user = widget.session.user;
    final token = widget.session.token;
    final version = user?.avatarVersion;
    final name = user?.displayName.trim() ?? '';
    final label = s.isVi ? 'Đổi ảnh đại diện' : 'Change profile photo';
    return Row(
      children: [
        Semantics(
          button: true,
          label: label,
          child: InkWell(
            key: const ValueKey('account-avatar'),
            customBorder: const CircleBorder(),
            onTap: _busy ? null : _menu,
            child: Stack(
              alignment: Alignment.center,
              children: [
                CircleAvatar(
                  radius: 34,
                  backgroundColor: colors.primaryContainer,
                  foregroundImage: token != null && version != null
                      ? widget.api.avatarImage(token, version)
                      : null,
                  // Mất mạng: hiện chữ cái đầu thay cho ảnh.
                  onForegroundImageError: token != null && version != null
                      ? (_, _) {}
                      : null,
                  child: name.isEmpty
                      ? const Icon(Icons.person_rounded, size: 34)
                      : Text(
                          name.characters.first.toUpperCase(),
                          style: TextStyle(
                            fontSize: 26,
                            fontWeight: FontWeight.w800,
                            color: colors.onPrimaryContainer,
                          ),
                        ),
                ),
                if (_busy) const CircularProgressIndicator(),
              ],
            ),
          ),
        ),
        const SizedBox(width: 8),
        Flexible(
          child: TextButton.icon(
            onPressed: _busy ? null : _menu,
            icon: const Icon(Icons.photo_camera_outlined, size: 18),
            label: Text(label),
          ),
        ),
      ],
    );
  }
}
