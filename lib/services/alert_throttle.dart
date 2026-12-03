/// Giới hạn thông báo bật lên (SnackBar) khi nhận cảnh báo trực tiếp.
///
/// Tối đa 1 lần trong [window] cho mọi trạm. Riêng trường hợp mức cảnh báo
/// cao hơn lần báo trước (ví dụ từ "Cảnh báo nóng" lên "Nguy hiểm") thì báo
/// ngay. Danh sách cảnh báo vẫn cập nhật mỗi lần, chỉ phần bật lên bị giới hạn.
class AlertPopupThrottle {
  AlertPopupThrottle({this.window = const Duration(minutes: 10)});

  final Duration window;
  DateTime? _lastShownAt;
  int _lastLevel = -1;

  bool shouldShow(int level, DateTime now) {
    final last = _lastShownAt;
    final show =
        last == null || now.difference(last) >= window || level > _lastLevel;
    if (show) {
      _lastShownAt = now;
      _lastLevel = level;
    }
    return show;
  }
}
