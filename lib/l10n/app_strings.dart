import 'package:flutter/material.dart';

import '../models/rain_route.dart';
import '../models/sensor.dart';
import '../services/api_service.dart' show ApiException;
import '../services/user_location_service.dart';

enum AppLanguage { vi, en }

class AppSettingsController extends ChangeNotifier {
  AppSettingsController({
    ThemeMode themeMode = ThemeMode.dark,
    AppLanguage language = AppLanguage.vi,
  }) : _themeMode = themeMode,
       _language = language;

  ThemeMode _themeMode;
  AppLanguage _language;

  ThemeMode get themeMode => _themeMode;
  AppLanguage get language => _language;

  // Cài đặt giao diện/ngôn ngữ lưu riêng theo từng tài khoản (trong MySQL).
  bool _bound = false;
  ThemeMode _defaultTheme = ThemeMode.dark;
  AppLanguage _defaultLanguage = AppLanguage.vi;

  /// Gọi khi người dùng đổi Sáng/Tối hoặc ngôn ngữ để lưu vào tài khoản.
  void Function(ThemeMode theme, AppLanguage language)? onUserPreferenceChanged;

  /// Áp dụng cài đặt của tài khoản vừa đăng nhập (null = đã đăng xuất).
  void applyUserSettings(Map<String, dynamic>? settings) {
    if (settings == null) {
      if (!_bound) return;
      _bound = false;
      _themeMode = _defaultTheme;
      _language = _defaultLanguage;
      notifyListeners();
      return;
    }
    if (!_bound) {
      _defaultTheme = _themeMode;
      _defaultLanguage = _language;
    }
    _bound = true;
    final theme = settings['theme'];
    final lang = settings['language'];
    _themeMode = theme == 'light'
        ? ThemeMode.light
        : theme == 'dark'
        ? ThemeMode.dark
        : _defaultTheme;
    _language = lang == 'en'
        ? AppLanguage.en
        : lang == 'vi'
        ? AppLanguage.vi
        : _defaultLanguage;
    notifyListeners();
  }

  void _saveForUser() {
    if (_bound) onUserPreferenceChanged?.call(_themeMode, _language);
  }

  void setThemeMode(ThemeMode mode) {
    if (_themeMode == mode) return;
    _themeMode = mode;
    notifyListeners();
    _saveForUser();
  }

  /// Chỉ còn 2 chế độ rõ ràng: Sáng <-> Tối.
  void cycleThemeMode() {
    setThemeMode(
      _themeMode == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark,
    );
  }

  void setLanguage(AppLanguage language) {
    if (_language == language) return;
    _language = language;
    notifyListeners();
    _saveForUser();
  }

  void toggleLanguage() {
    setLanguage(_language == AppLanguage.vi ? AppLanguage.en : AppLanguage.vi);
  }
}

class AppScope extends InheritedNotifier<AppSettingsController> {
  const AppScope({
    super.key,
    required AppSettingsController controller,
    required super.child,
  }) : super(notifier: controller);

  static AppSettingsController? maybeOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<AppScope>()?.notifier;
}

class AppStrings {
  const AppStrings(this.language);

  final AppLanguage language;

  bool get isVi => language == AppLanguage.vi;

  static AppStrings of(BuildContext context) {
    final lang = AppScope.maybeOf(context)?.language ?? AppLanguage.vi;
    return AppStrings(lang);
  }

  // Navigation & AppBar
  String get tabStations => isVi ? 'Điểm đo' : 'Stations';
  String get tabMap => isVi ? 'Bản đồ' : 'Map';
  String get tabAlerts => isVi ? 'Cảnh báo' : 'Alerts';
  String get tabWeather => isVi ? 'Thời tiết' : 'Weather';
  String get tabSettings => isVi ? 'Cài đặt' : 'Settings';

  String get refreshDataTooltip => isVi ? 'Làm mới dữ liệu' : 'Refresh data';
  String get serverSettingsTooltip => 'Kết nối máy chủ';
  String get serverSettingsTitle =>
      isVi ? 'Kết nối máy chủ' : 'Server Connection';
  String get serverSettingsSubtitle => isVi
      ? 'Điện thoại và máy chủ cần cùng mạng. Nhập IP của máy tính chạy Flask.'
      : 'Phone and server must be on the same network. Enter the Flask host IP.';
  String get serverUrlLabel => isVi ? 'Địa chỉ máy chủ' : 'Server URL';
  String get serverSessionHint => isVi
      ? 'Địa chỉ được lưu trên máy, dùng cả cho thông báo khi đóng app. Đổi lại bất cứ lúc nào.'
      : 'Saved on this device and also used for alerts while the app is closed. Change it anytime.';
  String get backgroundAlertsTitle =>
      isVi ? 'Thông báo khi đóng app' : 'Alerts while app is closed';
  String get backgroundAlertsSubtitle => isVi
      ? 'Kiểm tra máy chủ 15 phút/lần, báo khi trạm thật vượt ngưỡng nóng bức.'
      : 'Checks the server every 15 minutes and notifies when a real station is too hot.';

  // Cảnh báo qua Telegram
  // Tài khoản (chỉ cần cho cảnh báo qua Telegram)
  String get accountCardTitle => isVi ? 'Tài khoản' : 'Account';
  String get accountSignedOutBody => isVi
      ? 'Không cần tài khoản để xem thời tiết, bản đồ, tìm đường, dẫn đường hay dùng trợ lý. Chỉ nhận cảnh báo qua Telegram mới cần đăng nhập.'
      : 'Weather, map, routes, navigation and the assistant work without an account. Only Telegram alerts need you to sign in.';
  String accountSignedInAs(String phone) =>
      isVi ? 'Đã đăng nhập · $phone' : 'Signed in · $phone';
  String get accountLogin => isVi ? 'Đăng nhập' : 'Sign in';
  String get accountRegister => isVi ? 'Đăng ký' : 'Register';
  String get accountLogout => isVi ? 'Đăng xuất' : 'Sign out';
  String get accountChangePassword => isVi ? 'Đổi mật khẩu' : 'Change password';
  String get accountDelete => isVi ? 'Xóa tài khoản' : 'Delete account';
  String get accountLoginTitle =>
      isVi ? 'Đăng nhập HeatWatch' : 'Sign in to HeatWatch';
  String get accountRegisterTitle =>
      isVi ? 'Đăng ký tài khoản' : 'Create an account';
  String get accountForgotTitle => isVi ? 'Quên mật khẩu' : 'Forgot password';
  String get accountPhone => isVi ? 'Số điện thoại' : 'Phone number';
  String get accountPhoneHint =>
      isVi ? 'Ví dụ 0912 345 678' : 'e.g. 0912 345 678';
  String get accountPassword => isVi ? 'Mật khẩu' : 'Password';
  String get accountPasswordHint =>
      isVi ? 'Ít nhất 8 ký tự' : 'At least 8 characters';
  String get accountConfirm => isVi ? 'Nhập lại mật khẩu' : 'Repeat password';
  String get accountCurrent => isVi ? 'Mật khẩu hiện tại' : 'Current password';
  String get accountNew => isVi ? 'Mật khẩu mới' : 'New password';
  String get accountNewConfirm =>
      isVi ? 'Nhập lại mật khẩu mới' : 'Repeat new password';
  String get accountCode => isVi ? 'Mã 6 số' : '6-digit code';
  String get accountForgot => isVi ? 'Quên mật khẩu?' : 'Forgot password?';
  String get accountSendCode => isVi ? 'Gửi mã' : 'Send code';
  String get accountReset => isVi ? 'Đặt lại mật khẩu' : 'Reset password';
  String get accountForgotHint => isVi
      ? 'Nhập số điện thoại đã đăng ký. Nếu tài khoản đã kết nối Telegram, bot sẽ gửi mã 6 số (hết hạn sau 10 phút).'
      : 'Enter your registered phone number. If the account is connected to Telegram, the bot sends a 6-digit code (valid for 10 minutes).';
  String get accountHaveAccount =>
      isVi ? 'Đã có tài khoản? Đăng nhập' : 'Have an account? Sign in';
  String get accountNoAccount =>
      isVi ? 'Chưa có tài khoản? Đăng ký' : 'No account yet? Register';
  String get accountBackToLogin =>
      isVi ? 'Quay lại đăng nhập' : 'Back to sign in';
  String get accountMismatch => isVi
      ? 'Hai lần nhập mật khẩu không khớp.'
      : 'The two passwords do not match.';
  String get accountTooShort => isVi
      ? 'Mật khẩu phải có ít nhất 8 ký tự.'
      : 'The password needs at least 8 characters.';
  String get accountChangeRequired => isVi
      ? 'Bạn đang dùng mật khẩu tạm do quản trị viên đặt. Hãy đặt mật khẩu mới để tiếp tục.'
      : 'You signed in with a temporary password from the administrator. Set a new password to continue.';
  String get accountNeedLogin => isVi
      ? 'Đăng nhập hoặc đăng ký để kết nối Telegram.'
      : 'Sign in or register to connect Telegram.';
  String get accountDeleteBody => isVi
      ? 'Xóa tài khoản sẽ xóa luôn kết nối Telegram của tài khoản này. Nhập mật khẩu để xác nhận.'
      : 'Deleting the account also removes its Telegram connections. Enter your password to confirm.';
  String get accountDeleted => isVi ? 'Đã xóa tài khoản.' : 'Account deleted.';
  String get accountPasswordChanged =>
      isVi ? 'Đã đổi mật khẩu.' : 'Password changed.';
  String get accountSignedOut => isVi ? 'Đã đăng xuất.' : 'Signed out.';
  String get accountCancel => isVi ? 'Hủy' : 'Cancel';
  String get accountForgotSent => isVi
      ? 'Nếu số này có tài khoản, mã đã được gửi qua Telegram đã liên kết. Chưa liên kết kênh nào thì liên hệ quản trị viên để đặt lại mật khẩu.'
      : 'If this number has an account, a code was sent through its connected Telegram. With no channel connected, ask the administrator to reset the password.';
  String get accountResetDone => isVi
      ? 'Đã đặt lại mật khẩu. Hãy đăng nhập bằng mật khẩu mới.'
      : 'Password reset. Sign in with the new password.';

  /// Lỗi tài khoản để hiện cho người dùng. Máy chủ viết tiếng Việt; khi app
  /// dùng tiếng Anh thì dịch theo mã lỗi.
  String accountProblem(Object error) {
    if (isVi || error is! ApiException) return '$error';
    switch (error.code) {
      case 'invalid_phone':
        return 'That is not a valid Vietnamese phone number (e.g. 0912 345 678).';
      case 'invalid_password':
        return 'The password needs at least 8 characters, typed the same twice.';
      case 'phone_taken':
        return 'This number is already registered. Please sign in.';
      case 'too_many_attempts':
        return 'Too many failed sign-ins. Try again in 15 minutes.';
      case 'wrong_credentials':
        return 'Wrong phone number or password.';
      case 'account_locked':
        return 'This account is locked. Contact the administrator.';
      case 'wrong_password':
        return 'The password is not correct.';
      case 'too_many_requests':
        return 'Too many code requests. Try again in 15 minutes.';
      case 'invalid_code':
        return 'The code is wrong or expired. Ask for a new code.';
      case 'login_required':
        return 'Your session has ended. Please sign in again.';
      case 'password_change_required':
        return 'You are using a temporary password. Set a new password first.';
    }
    if (error.statusCode == 429) return 'Too many tries. Try again later.';
    if (error.statusCode == null) return 'Cannot reach the server.';
    return 'Something went wrong. Please try again.';
  }

  String get notifyAskTitle =>
      isVi ? 'Nhận cảnh báo qua Telegram?' : 'Get alerts on Telegram?';
  String get notifyAskBody => isVi
      ? 'Khi trạm đo thấy nóng bức nguy hiểm hoặc bụi mịn cao, HeatWatch sẽ nhắn tin cho bạn qua ứng dụng bạn chọn, kể cả khi không mở app.'
      : 'When a station detects dangerous heat or high fine dust, HeatWatch messages you on the app you pick, even when HeatWatch is closed.';
  String get notifyLater => isVi ? 'Để sau' : 'Not now';
  String notifyVia(String name) => isVi ? 'Nhận qua $name' : 'Use $name';
  String notifyLinkTitle(String name) =>
      isVi ? 'Kết nối $name' : 'Connect $name';
  String notifyStepOpen(String name, String bot, bool hasLink) {
    if (hasLink) {
      return isVi
          ? 'Bấm "Mở $name", rồi bấm Bắt đầu (Start) hoặc gửi mã bên dưới cho bot.'
          : 'Tap "Open $name", then tap Start or send the code below to the bot.';
    }
    final who = bot.isEmpty ? 'HeatWatch' : bot;
    return isVi
        ? 'Mở $name, tìm bot $who rồi gửi mã bên dưới.'
        : 'Open $name, find the $who bot and send the code below.';
  }

  String get notifyStepCode => isVi ? 'Mã kết nối' : 'Link code';
  String notifyOpen(String name) => isVi ? 'Mở $name' : 'Open $name';
  String get notifyCopy => isVi ? 'Chép mã' : 'Copy code';
  String get notifyCopied => isVi ? 'Đã chép mã.' : 'Code copied.';
  String get notifyWaiting => isVi
      ? 'Đang chờ bạn gửi mã cho bot…'
      : 'Waiting for you to send the code…';
  String notifyLinked(String name, String who) => isVi
      ? 'Đã kết nối $name${who.isEmpty ? '' : ' ($who)'}. Bạn sẽ nhận cảnh báo qua đây.'
      : '$name connected${who.isEmpty ? '' : ' ($who)'}. Alerts will arrive there.';
  String get notifyExpired => isVi
      ? 'Mã đã hết hạn hoặc không còn dùng được.'
      : 'This code has expired.';
  String get notifyNewCode => isVi ? 'Lấy mã mới' : 'New code';
  String get notifyDone => isVi ? 'Xong' : 'Done';
  String notifyCannotOpen(String name) => isVi
      ? 'Không mở được $name trên máy này. Hãy tự mở $name và gửi mã cho bot.'
      : 'Could not open $name here. Open it yourself and send the code to the bot.';
  String get notifyCardTitle =>
      isVi ? 'Cảnh báo qua Telegram' : 'Alerts on Telegram';
  String get notifyNotOnServer =>
      isVi ? 'Máy chủ chưa cài bot' : 'Not set up on the server';
  String get notifyNotLinked => isVi ? 'Chưa kết nối' : 'Not connected';
  String get notifyLoading =>
      isVi ? 'Đang kiểm tra kết nối…' : 'Checking connections…';
  String notifyLinkedAs(String who) => isVi
      ? 'Đã kết nối${who.isEmpty ? '' : ' · $who'}'
      : 'Connected${who.isEmpty ? '' : ' · $who'}';
  String get notifyConnect => isVi ? 'Kết nối' : 'Connect';
  String get notifyDisconnect => isVi ? 'Tắt' : 'Turn off';
  String get notifySendTest => isVi ? 'Gửi tin thử' : 'Send a test';
  String get notifyTestSent =>
      isVi ? 'Đã gửi tin nhắn thử.' : 'Test message sent.';
  String get notifyNoChannels => isVi
      ? 'Máy chủ chưa cài bot Telegram. Người quản trị cần thêm mã bot vào backend/.env.'
      : 'The server has no Telegram bot yet. The admin needs to add a bot token to backend/.env.';

  // Dẫn đường chạy nền
  String navNotificationTitle(String destination) => isVi
      ? 'Đang dẫn đường${destination.isEmpty ? '' : ' đến $destination'}'
      : 'Navigating${destination.isEmpty ? '' : ' to $destination'}';
  String get cancel => isVi ? 'Hủy' : 'Cancel';
  String get connect => isVi ? 'Kết nối' : 'Connect';

  String get languageToggleTooltip =>
      isVi ? 'Chuyển sang tiếng Anh' : 'Switch to Vietnamese';
  String get themeModeTooltip => switch (isVi) {
    true => 'Giao diện Sáng / Tối',
    false => 'Light / Dark Theme',
  };
  String get preferencesTitle =>
      isVi ? 'Tùy chọn hiển thị' : 'Display Settings';
  String get languageLabel => isVi ? 'Ngôn ngữ' : 'Language';
  String get themeLabel => isVi ? 'Chế độ giao diện' : 'Appearance';
  String get themeSystem => isVi ? 'Mặc định' : 'Default';
  String get themeLight => isVi ? 'Sáng' : 'Light';
  String get themeDark => isVi ? 'Tối' : 'Dark';

  // Màn hình Đăng nhập / Đăng ký / Quên mật khẩu (auth_screens.dart).
  String get authLoginTitle => isVi ? 'Đăng nhập' : 'Sign in';
  String get authLoginSubtitle => isVi
      ? 'Theo dõi nhiệt độ và nhận cảnh báo HeatWatch'
      : 'Track temperature and get HeatWatch alerts';
  String get authRegisterTitle => isVi ? 'Đăng ký tài khoản' : 'Create an account';
  String get authRegisterSubtitle =>
      isVi ? 'Tạo tài khoản HeatWatch mới' : 'Create a new HeatWatch account';
  String get authEmailLabel => 'Email';
  String get authEmailHint => isVi ? 'ten@gmail.com' : 'name@gmail.com';
  String get authPasswordLabel => isVi ? 'Mật khẩu' : 'Password';
  String get authPasswordMinLabel =>
      isVi ? 'Mật khẩu (tối thiểu 8 ký tự)' : 'Password (at least 8 characters)';
  String get authFullNameLabel => isVi ? 'Họ tên' : 'Full name';
  String get authFullNameHint => isVi ? 'Nguyễn Văn A' : 'e.g. Nguyen Van A';
  String get authConfirmLabel => isVi ? 'Nhập lại mật khẩu' : 'Repeat password';
  String get authLoginButton => isVi ? 'Đăng nhập' : 'Sign in';
  String get authRegisterButton => isVi ? 'Đăng ký' : 'Register';
  String get authGoogleSignIn =>
      isVi ? 'Đăng nhập bằng Google' : 'Sign in with Google';
  String get authGoogleSignUp =>
      isVi ? 'Đăng ký bằng Google' : 'Sign up with Google';
  String get authNoAccount =>
      isVi ? 'Chưa có tài khoản? ' : "Don't have an account? ";
  String get authRegisterNow => isVi ? 'Đăng ký ngay' : 'Sign up now';
  String get authHaveAccount =>
      isVi ? 'Đã có tài khoản? ' : 'Already have an account? ';
  String get authSignInLink => isVi ? 'Đăng nhập' : 'Sign in';
  String get authForgotTitle => isVi ? 'Quên mật khẩu?' : 'Forgot password?';
  String get authForgotBody => isVi
      ? 'Nhập email đã đăng ký để nhận liên kết đặt lại mật khẩu.'
      : 'Enter your registered email to get a password reset link.';
  String get authSendLink => isVi ? 'Gửi liên kết' : 'Send link';
  String get authTermsCheckbox => isVi
      ? 'Tôi đồng ý với Điều khoản sử dụng và Chính sách bảo mật'
      : 'I agree to the Terms of Use and Privacy Policy';
  String get authGoogleTerms => isVi
      ? 'Đăng ký bằng Google nghĩa là bạn đồng ý với Điều khoản sử dụng và Chính sách bảo mật.'
      : 'Signing up with Google means you agree to the Terms of Use and Privacy Policy.';
  String get authInvalidEmail =>
      isVi ? 'Vui lòng nhập email hợp lệ.' : 'Please enter a valid email.';
  String get authEmptyPassword =>
      isVi ? 'Vui lòng nhập mật khẩu.' : 'Please enter your password.';
  String get authEmptyName =>
      isVi ? 'Vui lòng nhập họ và tên.' : 'Please enter your full name.';
  String get authBadEmailExample => isVi
      ? 'Email không hợp lệ (ví dụ: ten@gmail.com).'
      : 'Invalid email (e.g. name@gmail.com).';
  String get authPasswordTooShort => isVi
      ? 'Mật khẩu tối thiểu 8 ký tự.'
      : 'Password must be at least 8 characters.';
  String get authPasswordMismatch =>
      isVi ? 'Hai ô mật khẩu chưa khớp.' : 'The two passwords do not match.';
  String get authNeedTerms => isVi
      ? 'Vui lòng đồng ý với điều khoản sử dụng để tiếp tục.'
      : 'Please accept the terms of use to continue.';
  String get authRegisterSuccess => isVi
      ? 'Đăng ký thành công! Vui lòng kiểm tra email xác minh và đăng nhập.'
      : 'Registration successful! Please check your verification email and sign in.';
  String get authGoogleNetwork => isVi
      ? 'Không kết nối được Google. Hãy kiểm tra mạng rồi thử lại.'
      : 'Could not connect to Google. Check your connection and try again.';
  String get authGoogleRejected => isVi
      ? 'Google chưa chấp nhận bản app này (mã 10). Hãy dùng email và mật khẩu.'
      : 'Google has not approved this app build (error 10). Please use email and password.';
  String get authGoogleFailed => isVi
      ? 'Chưa đăng nhập được bằng Google. Hãy thử lại hoặc dùng email và mật khẩu.'
      : 'Could not sign in with Google. Try again or use email and password.';

  // Hộp thoại "Cần hỗ trợ" (settings_panel.dart). Giá trị loại vấn đề gửi lên
  // máy chủ vẫn giữ tiếng Việt; chỉ dịch nhãn hiển thị.
  String get supportTitle => isVi ? 'Cần hỗ trợ' : 'Get support';
  String get supportCategoryLabel => isVi ? 'Loại vấn đề' : 'Issue type';
  String supportCategoryLabelFor(String value) => switch (value) {
    'Lỗi app' => isVi ? 'Lỗi app' : 'App error',
    'Không nhận cảnh báo' => isVi ? 'Không nhận cảnh báo' : 'Not receiving alerts',
    'Tài khoản' => isVi ? 'Tài khoản' : 'Account',
    'Khác' => isVi ? 'Khác' : 'Other',
    _ => value,
  };
  String get supportDescLabel => isVi ? 'Mô tả vấn đề' : 'Describe the issue';
  String get supportDescHint => isVi
      ? 'Nhập chi tiết vấn đề bạn đang gặp…'
      : 'Describe the problem in detail…';
  String get supportSend => isVi ? 'Gửi' : 'Send';
  String get supportNeedDesc =>
      isVi ? 'Vui lòng nhập mô tả.' : 'Please enter a description.';
  String get supportSent => isVi
      ? 'Đã gửi yêu cầu hỗ trợ. Quản trị viên sẽ sớm phản hồi!'
      : 'Support request sent. The administrator will respond soon!';

  // Hộp thoại cập nhật (update_dialog.dart).
  String get updateDownloadFailed => isVi
      ? 'Chưa tải được bản cập nhật. Kiểm tra mạng rồi bấm Thử lại.'
      : 'Could not download the update. Check your connection and tap Retry.';
  String get updateInstallerOpened => isVi
      ? 'Đã mở trình cài đặt Android. Chọn "Cập nhật" để nâng cấp mà vẫn giữ nguyên dữ liệu.'
      : 'Opened the Android installer. Tap "Update" to upgrade while keeping your data.';
  String get updateAllowInstall => isVi
      ? 'Hãy cho phép HeatWatch cài đặt ứng dụng, sau đó quay lại bấm "Cài đặt ngay".'
      : 'Allow HeatWatch to install apps, then come back and tap "Install now".';
  String get updateInstallFailed =>
      isVi ? 'Cài đặt không thành công.' : 'Installation failed.';

  // Liên kết Telegram (notify_consent.dart).
  String get notifyResentCode => isVi
      ? 'Đã gửi lại mã xác nhận mới về Telegram.'
      : 'A new verification code was sent to Telegram.';
  String get notifyNeed6Digits =>
      isVi ? 'Vui lòng nhập đủ 6 chữ số.' : 'Please enter all 6 digits.';
  String notifyLinkedShort(String who) => who.isEmpty
      ? (isVi ? 'Liên kết thành công!' : 'Linked successfully!')
      : (isVi ? 'Liên kết thành công với $who!' : 'Linked successfully with $who!');
  String notifyLinkSteps(String bot) => isVi
      ? 'Bấm "Mở Telegram" rồi nhấn Bắt đầu (Start) 1 lần trong bot $bot — app sẽ tự động liên kết.'
      : 'Tap "Open Telegram", then tap Start once in the $bot bot — the app links automatically.';
  String notifyResendIn(int seconds) =>
      isVi ? 'Gửi lại mã (${seconds}s)' : 'Resend code (${seconds}s)';

  // Xác minh email & tài khoản.
  String get emailVerified => isVi ? 'Email đã xác minh.' : 'Email verified.';
  String accountSignedInName(String name) =>
      isVi ? 'Đã đăng nhập · $name' : 'Signed in · $name';
  String get accountEmailVerified => isVi ? 'Đã xác minh' : 'Verified';
  String get accountEmailUnverified =>
      isVi ? 'Email chưa xác minh' : 'Email not verified';

  // Tab headings: 0=Thời tiết, 1=Bản đồ, 2=Cảnh báo, 3=Cài đặt
  String headingForTab(int tab) => switch (tab) {
    0 => isVi ? 'Thời tiết khu vực' : 'Regional Weather',
    1 => isVi ? 'Bản đồ điểm đo' : 'Station Map',
    2 => isVi ? 'Theo dõi cảnh báo' : 'Heat Alerts',
    3 => isVi ? 'Cài đặt' : 'Settings',
    _ => isVi ? 'Thời tiết khu vực' : 'Regional Weather',
  };

  String subtitleForTab(int tab) => switch (tab) {
    1 =>
      isVi
          ? 'Chạm ghim để xem nhanh số đo và kết nối'
          : 'Tap any pin to view live readings and status',
    2 =>
      isVi
          ? 'Nhật ký các lần đo vượt ngưỡng an toàn'
          : 'Log of sensor readings exceeding thresholds',
    _ =>
      isVi
          ? 'Giám sát nóng bức · Dữ liệu từ các trạm IoT'
          : 'Heat Monitoring · Live IoT Telemetry',
  };

  String syncedLabel(DateTime? syncedAt, bool hasError) {
    if (syncedAt == null) return '';
    final time = displayTime(syncedAt);
    if (isVi) {
      return '${!hasError ? 'Đồng bộ' : 'Dữ liệu đã lưu từ'} $time';
    }
    return '${!hasError ? 'Synced' : 'Cached from'} $time';
  }

  String get serverConnectFailedTitle =>
      isVi ? 'Chưa kết nối được máy chủ' : 'Cannot Reach Server';
  String get retry => isVi ? 'Thử lại' : 'Retry';

  // Hero network summary
  String networkBannerLabel(bool loading, bool hasError) {
    if (loading) return isVi ? 'ĐANG KẾT NỐI' : 'CONNECTING';
    if (hasError) return isVi ? 'MẤT KẾT NỐI MÁY CHỦ' : 'SERVER OFFLINE';
    return isVi ? 'MẠNG LƯỚI GIÁM SÁT' : 'MONITORING NETWORK';
  }

  String stationCountHeadline(int count, bool loading, bool emptyError) {
    if (loading || emptyError) {
      return isVi ? '— điểm đo' : '— stations';
    }
    return isVi ? '$count điểm đo' : '$count stations';
  }

  String activeCountText(int online) =>
      isVi ? '$online đang hoạt động' : '$online online';
  String warningCountText(int hot) =>
      isVi ? '$hot có cảnh báo' : (hot == 1 ? '1 alert' : '$hot alerts');
  String get autoSyncNote =>
      isVi ? 'Tự động đồng bộ mỗi 15 giây' : 'Auto-syncs every 15 seconds';

  // Map summary & controls
  String devicesCountChip(int count, bool loading) => loading
      ? (isVi ? 'Đang tải thiết bị…' : 'Loading devices…')
      : (isVi ? '$count thiết bị' : '$count devices');
  String onlineChip(int online) =>
      isVi ? '$online đang kết nối' : '$online connected';

  String get locateMe => isVi ? 'Định vị tôi' : 'Locate me';
  String get locatingLabel => isVi ? 'Đang định vị' : 'Locating';
  // Trợ lý giọng nói.
  String get locationUnavailable => isVi
      ? 'Chưa lấy được vị trí của bạn. Bật quyền vị trí rồi thử lại.'
      : 'Could not get your location. Allow location access and try again.';

  /// Không có GPS khi tìm đường bằng giọng nói: hỏi nơi đi thay vì dừng.
  String assistantAskOrigin(String destination) => isVi
      ? 'Mình chưa lấy được vị trí của bạn. Bạn đang ở đâu để mình tìm đường '
            'đến $destination? Ví dụ: mình đang ở chợ Thủ Dầu Một.'
      : "I can't get your location. Where are you now, so I can find a route "
            'to $destination? For example: I am at Ben Thanh Market.';
  String get voiceTooltip =>
      isVi ? 'Trợ lý AI HeatWatch' : 'HeatWatch AI assistant';
  String get assistantName =>
      isVi ? 'Trợ lý AI HeatWatch' : 'HeatWatch AI assistant';
  String get assistantClose => isVi ? 'Tắt trợ lý' : 'Close the assistant';
  String get assistantAsk => isVi ? 'Hỏi HeatWatch' : 'Ask HeatWatch';
  String get assistantWakeReply => isVi ? 'Xin chào bạn!' : 'Hello!';
  String get wakeWordTitle => isVi
      ? 'Gọi trợ lý bằng câu "Xin chào trợ lý"'
      : 'Wake the assistant with "Xin chào trợ lý"';
  String get wakeWordSubtitle => isVi
      ? 'Nói "Xin chào trợ lý" khi HeatWatch đang mở. Trên Android, app gửi giọng nói đến Gemini để nhận câu gọi. Trợ lý chào khi nghe đúng câu gọi và tự đóng sau khoảng 6 giây im lặng.'
      : 'Say "Xin chào trợ lý" while HeatWatch is on screen. On Android, the app sends speech to Gemini to detect the phrase. The assistant greets you when it hears the phrase and closes after about 6 seconds of silence.';
  String get wakeBlocked => isVi
      ? 'Đang không nghe được câu gọi: máy chưa cho dùng micro hoặc không có bộ nhận giọng nói. Cho phép micro rồi bấm "Thử lại".'
      : 'Not listening for the call: microphone not allowed or no speech recogniser. Allow the microphone, then tap Retry.';
  String get wakeRetrying => isVi
      ? 'Mất kết nối nhận giọng, app sẽ tự nghe lại.'
      : 'Speech service unreachable, retrying shortly.';
  String get wakeRetry => isVi ? 'Thử lại' : 'Retry';
  String get assistantRole => isVi
      ? 'Tìm đường tránh nóng, dẫn đường, xem thời tiết'
      : 'Cooler routes, navigation and weather';

  /// Câu chào khi mở trợ lý, theo buổi trong ngày.
  String assistantGreeting(DateTime now) {
    final h = now.hour;
    if (!isVi) {
      final part = h < 12
          ? 'Good morning'
          : h < 18
          ? 'Good afternoon'
          : 'Good evening';
      return '$part! I am the HeatWatch AI assistant. '
          'What can I do for you today?';
    }
    final part = h >= 4 && h < 11
        ? 'Chào buổi sáng'
        : h >= 11 && h < 13
        ? 'Chào buổi trưa'
        : h >= 13 && h < 18
        ? 'Chào buổi chiều'
        : 'Chào buổi tối';
    return '$part! Mình là trợ lý AI HeatWatch. '
        'Hôm nay bạn cần mình giúp gì nào?';
  }

  String assistantGreetingNav(String destination) => isVi
      ? 'Mình đang dẫn đường cho bạn${destination.isEmpty ? '' : ' đến $destination'}. Bạn cần gì nào?'
      : 'I am guiding you${destination.isEmpty ? '' : ' to $destination'}. What do you need?';
  String get assistantAgain => isVi
      ? 'Mình đây. Bạn cần mình giúp gì thêm không?'
      : 'I am here. Anything else I can help with?';
  String get voiceSpeaking => isVi
      ? 'Đang nói… bấm mic để ngắt lời'
      : 'Speaking… tap the mic to interrupt';
  String get voiceListening => isVi ? 'Đang nghe…' : 'Listening…';
  String get voiceHint => isVi
      ? 'Ví dụ: "Tìm đường tránh nóng đến chợ Bến Thành", "Thời tiết ở Đà Lạt", "Mở cảnh báo".'
      : 'Try: "Find a cooler route to Ben Thanh Market", "Weather in Da Lat", "Open alerts".';
  String get voiceTooLong => isVi
      ? 'Câu nói quá dài (tối đa 300 ký tự).'
      : 'Message is too long (max 300 characters).';
  String get voiceThinking => isVi ? 'Đang hiểu câu nói…' : 'Understanding…';
  String get voiceTypeHint => isVi ? 'Hoặc gõ lệnh…' : 'Or type a command…';
  String get voiceSend => isVi ? 'Gửi' : 'Send';
  String get voiceTapToTalk => isVi ? 'Bấm mic để nói' : 'Tap the mic to speak';
  String get voiceNotHeard =>
      isVi ? 'Chưa nghe rõ, bạn nói lại nhé.' : "Didn't catch that, try again.";
  String get voiceUnavailable => isVi
      ? 'Thiết bị hoặc trình duyệt này chưa nhận được giọng nói (cần quyền micro; trên máy tính dùng Chrome hoặc Edge). Cho phép micro rồi bấm mic thử lại, hoặc gõ lệnh.'
      : 'Speech recognition is unavailable here (needs microphone access; use Chrome or Edge on desktop). Allow the microphone and tap the mic again, or type a command.';
  String get voiceServerUnavailable => isVi
      ? 'Gemini chưa nhận được giọng nói. Kiểm tra mạng và quyền micro rồi thử lại.'
      : 'Speech transcription is unavailable. Check your connection and microphone permission, then try again.';

  String get voiceMicBlocked => isVi
      ? 'Micro đang bị chặn. Cho phép app hoặc trang web dùng micro rồi bấm mic lại, hoặc gõ lệnh.'
      : 'The microphone is blocked. Allow microphone access and tap the mic again, or type a command.';
  String get voiceListeningHint => isVi
      ? 'Nói xong bấm "Xong" để gửi ngay, bấm X để tắt trợ lý.'
      : 'Tap "Done" to send now, or X to close the assistant.';
  String get voiceDone => isVi ? 'Xong' : 'Done';
  String get voiceThinkingShort => isVi ? 'Đang hiểu…' : 'Thinking…';
  String get voiceKeyboard => isVi ? 'Gõ chữ' : 'Type instead';
  // Trò chuyện liên tục ở khung nhỏ (sau khi trợ lý làm lệnh).
  String get liveClose => isVi ? 'Tắt trợ lý' : 'Close the assistant';
  String get liveListening =>
      isVi ? 'Đang nghe, bạn cứ nói tiếp…' : 'Listening, go ahead…';
  // Dẫn đường từng bước.
  String get navStart => isVi ? 'Bắt đầu dẫn đường' : 'Start navigation';
  String get navStop => isVi ? 'Dừng' : 'Stop';
  String get navReroute => isVi ? 'Tìm đường khác' : 'Another route';
  String get navWaitingGps =>
      isVi ? 'Đang chờ tín hiệu GPS…' : 'Waiting for GPS…';
  String get navRerouting =>
      isVi ? 'Đang tìm đường mới…' : 'Finding a new route…';
  String get navOffRoute =>
      isVi ? 'Bạn đang lệch khỏi tuyến' : "You're off the route";
  String get navWrongWay => isVi
      ? 'Bạn đang đi ngược hướng, quay đầu khi an toàn'
      : "Wrong way, turn around when it's safe";
  String get navWeakGps => isVi
      ? 'GPS yếu, đang giữ vị trí cũ'
      : 'Weak GPS, keeping your last position';
  String get navKeepGoing =>
      isVi ? 'Đi tiếp theo tuyến' : 'Keep following the route';
  String get navNoRoute => isVi
      ? 'Chưa có tuyến để dẫn đường. Hãy tìm đường trước.'
      : 'No route to follow yet. Find a route first.';
  String get navNoAlternative => isVi
      ? 'Không có tuyến khác khác biệt rõ, mình giữ tuyến hiện tại.'
      : 'There is no clearly different route, keeping this one.';
  String navArrivedAt(String place) => place.isEmpty
      ? (isVi ? 'Bạn đã đến nơi.' : 'You have arrived.')
      : (isVi ? 'Bạn đã đến $place.' : 'You have arrived at $place.');
  String navDistance(double meters) {
    if (meters >= 1000) {
      final km = (meters / 1000).toStringAsFixed(1);
      return isVi ? '${km.replaceAll('.', ',')} km' : '$km km';
    }
    final step = meters < 300 ? 10 : 50;
    final rounded = ((meters / step).round() * step).clamp(10, 1000);
    return isVi ? '$rounded m' : '$rounded m';
  }

  String navRemaining(double meters, double seconds) {
    final minutes = (seconds / 60).round().clamp(1, 100000);
    return isVi
        ? 'Còn ${navDistance(meters)} · $minutes phút'
        : '${navDistance(meters)} · $minutes min left';
  }

  /// Trạm đo thật gần tuyến đang ghi nhận mưa (không phải dự báo).
  String get navRainNoticeShort =>
      isVi ? 'Trạm gần tuyến báo mưa' : 'Station near route reports rain';

  /// Câu báo mưa của trạm thật gần tuyến (máy chủ viết tiếng Việt).
  String _rainNotesText(RainRoute route) {
    if (route.rainNotes.isEmpty) return '';
    return isVi
        ? ' ${route.rainNotes.join(' ')}'
        : ' A real station near the route is reporting rain.';
  }

  /// Tóm tắt tuyến vừa tìm và hỏi có bắt đầu dẫn đường không.
  String navAskStart(RainRoute route) {
    final km = route.distanceKm.toStringAsFixed(1);
    final minutes = (route.durationSeconds / 60).round().clamp(1, 100000);
    final rainText = _rainNotesText(route);
    return isVi
        ? 'Tìm được tuyến ${km.replaceAll('.', ',')} km, khoảng $minutes phút.$rainText Bạn muốn bắt đầu dẫn đường không?'
        : 'Found a $km km route, about $minutes minutes.$rainText Start navigation?';
  }

  /// Tóm tắt tuyến cho chuyến đi sau (giờ khởi hành người dùng nói).
  String navScheduled(RainRoute route, DateTime departure) {
    final km = route.distanceKm.toStringAsFixed(1);
    final minutes = (route.durationSeconds / 60).round().clamp(1, 100000);
    final at =
        '${departure.hour.toString().padLeft(2, '0')}:'
        '${departure.minute.toString().padLeft(2, '0')}';
    final rainText = _rainNotesText(route);
    return isVi
        ? 'Tìm được tuyến khởi hành lúc $at: ${km.replaceAll('.', ',')} km, khoảng $minutes phút.$rainText Đến giờ bạn nói "bắt đầu dẫn đường" nhé.'
        : 'Found a route leaving at $at: $km km, about $minutes minutes.$rainText Say "start navigation" when it is time.';
  }

  String navAlternative(RainRoute route) {
    final km = route.distanceKm.toStringAsFixed(1);
    final minutes = (route.durationSeconds / 60).round().clamp(1, 100000);
    return isVi
        ? 'Đã chọn tuyến khác: ${km.replaceAll('.', ',')} km, khoảng $minutes phút.'
        : 'Switched to another route: $km km, about $minutes minutes.';
  }

  String get locatingStatus => isVi
      ? 'Đang kiểm tra quyền và lấy vị trí…'
      : 'Checking permission and fetching location…';
  String get allStationsTooltip => isVi ? 'Tất cả điểm đo' : 'All stations';
  String get zoomInTooltip => isVi ? 'Phóng to' : 'Zoom in';
  String get zoomOutTooltip => isVi ? 'Thu nhỏ' : 'Zoom out';
  String get openLocationSettings =>
      isVi ? 'Mở cài đặt quyền vị trí' : 'Open location settings';
  String get yourLocation => isVi ? 'Vị trí của bạn' : 'Your location';
  String get mapAttribution => isVi
      ? 'Ảnh: Esri, Maxar, Earthstar Geographics, GIS User Community'
      : 'Imagery: Esri, Maxar, Earthstar Geographics, GIS User Community';
  String stationsAwaitingGps(int count) => isVi
      ? '$count điểm đo đang định vị, chưa có tọa độ hợp lệ.'
      : '$count stations locating, awaiting valid coordinates.';
  String get mapLegendSummary => isVi
      ? 'Ghim màu: đang kết nối  ·  Ghim xám: vị trí gần nhất  ·  Ghim rỗng, nhãn "Mô phỏng": trạm mô phỏng (số liệu giả lập)'
      : 'Colored pin: connected  ·  Gray pin: last known  ·  Hollow pin labelled "Simulated": simulated station (synthetic data)';

  // Trạm mô phỏng (trạm ảo): số liệu giả lập, luôn ghi rõ để không nhầm với cảm biến thật.
  String get simulatedBadge => isVi ? 'MÔ PHỎNG' : 'SIMULATED';
  String get simulatedStationNote => isVi
      ? 'Trạm mô phỏng · số liệu giả lập, không phải cảm biến thật'
      : 'Simulated station · synthetic data, not a real sensor';
  String get simulatedForecastNote => isVi
      ? 'Dự báo LSTM trên chuỗi số liệu của trạm mô phỏng (giả lập), không phải cảm biến thật.'
      : 'LSTM forecast from a simulated station\'s synthetic data, not a real sensor.';

  // Cảm biến bụi GP2Y1010 chưa hiệu chuẩn với máy đo chuẩn.
  String get dustUncalibratedTitle =>
      isVi ? 'BỤI (ƯỚC TÍNH) · CHƯA HIỆU CHUẨN' : 'DUST (EST.) · UNCALIBRATED';
  String get dustUncalibratedShort =>
      isVi ? 'Bụi (ước tính) · chưa hiệu chuẩn' : 'Dust (est.) · uncalibrated';
  String get dustUncalibratedNote => isVi
      ? 'Cảm biến bụi chưa hiệu chuẩn: chỉ để tham khảo kỹ thuật, không dùng đánh giá chất lượng không khí.'
      : 'Dust sensor not calibrated: technical reference only, not an air-quality assessment.';
  String get devicesOnMapTitle =>
      isVi ? 'Thiết bị trên bản đồ' : 'Stations on Map';
  String get devicesOnMapSubtitle => isVi
      ? 'Chọn trạm để xem số đo và tình trạng kết nối'
      : 'Select a station to inspect telemetry and connectivity';
  String get noStationsOnMapTitle =>
      isVi ? 'Chưa có trạm trên bản đồ' : 'No Stations on Map';
  String get noStationsOnMapSubtitle => isVi
      ? 'Thiết bị có tọa độ hợp lệ sẽ xuất hiện tại đây.'
      : 'Devices with valid coordinates will appear here.';

  // Station list & cards
  String get stationListTitle =>
      isVi ? 'Danh sách điểm đo' : 'Station Directory';
  String get stationListSubtitle => isVi
      ? 'Chọn một điểm để xem dữ liệu và dự báo'
      : 'Tap a station to view readings and forecasts';
  String get searchStationsLabel =>
      isVi ? 'Tìm tên hoặc mã điểm đo' : 'Search station name or ID';
  String get noStationsTitle => isVi ? 'Chưa có điểm đo' : 'No Stations Yet';
  String get noSearchResultsTitle =>
      isVi ? 'Không tìm thấy điểm đo' : 'No Matching Stations';
  String get noStationsMessage => isVi
      ? 'Bật trạm đo có kết nối MQTT. Trạm sẽ tự xuất hiện khi gửi dữ liệu.'
      : 'Power on a station connected to MQTT. Stations register automatically.';
  String get noSearchResultsMessage => isVi
      ? 'Thử tìm bằng tên hoặc mã thiết bị khác.'
      : 'Try another station name or device ID.';

  String get filterAll => isVi ? 'Tất cả' : 'All';
  String get filterOnline => isVi ? 'Trực tuyến' : 'Online';
  String get filterWarning => isVi ? 'Cảnh báo' : 'Alerts';

  // Metrics & Status
  String get heatIndexLabel => isVi ? 'Chỉ số nóng bức' : 'Heat Index';
  String get heatIndexCardHeader =>
      isVi ? 'Chỉ số nóng bức · Trạm đo' : 'Heat Index · Station';
  String get temperatureLabel => isVi ? 'Nhiệt độ' : 'Temperature';
  String get humidityLabel => isVi ? 'Độ ẩm' : 'Humidity';
  String get stationOnline => isVi ? 'Đang hoạt động' : 'Online';
  String get stationConnected => isVi ? 'Đang kết nối' : 'Connected';
  String get stationOfflineSignal =>
      isVi ? 'Chưa có tín hiệu mới' : 'No recent signal';
  String get stationLostSignal => isVi ? 'Mất tín hiệu' : 'Signal lost';
  String get stationAwaitingCoords =>
      isVi ? 'Chờ tọa độ từ trạm' : 'Awaiting station coordinates';
  String get quickViewCachedNotice => isVi
      ? 'Đang hiển thị số đo gần nhất đã lưu.'
      : 'Showing the most recent saved reading.';
  String get viewDetails => isVi ? 'Xem chi tiết' : 'View Details';

  /// Nhãn mức theo thang NOAA / National Weather Service.
  String warningLabel(int level) => isVi
      ? warningText(level)
      : switch (level) {
          4 => 'Extreme Danger',
          3 => 'Danger',
          2 => 'Extreme Caution',
          1 => 'Caution',
          0 => 'Safe',
          _ => 'No data',
        };

  String locationSourceLabel(String source) => isVi
      ? describeLocation(source)
      : switch (source) {
          'lbs' => '4G Network Estimate',
          'gps' => 'GPS ATGM336H',
          'gnss' => 'GPS/GNSS Fix',
          'manual' => 'Installed Location',
          _ => 'Saved Location',
        };

  String stationLocationDescription(Station station) {
    if (isVi) return station.locationDescription;
    if (station.isVirtual && station.hasLocation) return 'Simulated location';
    if (!station.hasLocation) {
      return station.gpsValid == false ? 'No GPS fix yet' : 'Locating';
    }
    final fix = station.gpsValid == false
        ? ' · No GPS fix yet'
        : station.locationSource == 'gps' &&
              !station.isLastKnown &&
              station.satellites != null
        ? ' · ${station.satellites} satellites'
        : '';
    return '${station.isLastKnown ? 'Last known · ' : ''}${locationSourceLabel(station.locationSource)}$fix';
  }

  String relativeUpdateText(DateTime? value, {DateTime? now}) {
    if (isVi) return relativeUpdate(value, now: now);
    if (value == null) return 'No reading yet';
    final seconds = (now ?? DateTime.now())
        .difference(value)
        .inSeconds
        .clamp(0, 999999999);
    if (seconds < 5) return 'Updated just now';
    if (seconds < 60) return 'Updated ${seconds}s ago';
    if (seconds < 3600) return 'Updated ${seconds ~/ 60}m ago';
    if (seconds < 86400) return 'Updated ${seconds ~/ 3600}h ago';
    return 'Updated ${seconds ~/ 86400}d ago';
  }

  String locationOutcomeMessage(LocationOutcome outcome) {
    if (isVi) return outcome.message;
    return switch (outcome.status) {
      'success' when !outcome.position!.precise =>
        'Only approximate location is allowed, which can be off by kilometres. Open settings, turn on precise location, then tap Locate me.',
      'success' when outcome.position!.accuracy > 100 =>
        'Weak GPS: location may be off by ~${outcome.position!.accuracy.round()} m. Move to an open area and tap Locate me.',
      'success' =>
        'Your location · Accuracy ~${outcome.position!.accuracy.round()} m',
      'permission_denied' =>
        'Location permission denied. You can still enter the origin manually.',
      'permission_denied_forever' =>
        'Location permission blocked. Open settings or enter origin manually.',
      'services_declined' || 'deferred' =>
        'Deferred. You can continue using the map and manual origin.',
      'services_unavailable' =>
        'Location services unavailable. Check device settings or enter manually.',
      'timeout' =>
        'Could not get coordinates in time. Retry Locate me or enter manually.',
      'insecure_context' =>
        'HTTPS is required for browser location. You can still enter origin manually.',
      'browser_unavailable' =>
        'Device location unavailable. Enable Location in phone settings or enter manually.',
      'interrupted' => 'Location check stopped when leaving the app.',
      _ => 'Location unavailable. You can still enter the origin manually.',
    };
  }

  // Alerts tab
  String get alertLogTitle => isVi ? 'Nhật ký cảnh báo' : 'Alert Log';
  String get alertLogSubtitle => isVi
      ? 'Các đợt nóng gần nhất của trạm thật (không gồm trạm mô phỏng)'
      : 'Latest heat episodes of real stations (simulated ones excluded)';
  String alertEpisodeSpan(String start, String end, int count) => isVi
      ? '$start – $end · $count bản tin · chỉ số cao nhất'
      : '$start – $end · $count readings · peak index';
  String get alertLoadErrorTitle =>
      isVi ? 'Không tải được cảnh báo' : 'Failed to Load Alerts';
  String get noAlertsTitle =>
      isVi ? 'Chưa ghi nhận cảnh báo' : 'No Alerts Recorded';
  String get noAlertsMessage {
    final from = kHeatLevelThresholds[kAlertLevel - 1].round();
    return isVi
        ? 'Các lần đo của trạm thật có chỉ số nóng bức từ $from °C (Rất thận trọng) sẽ xuất hiện tại đây.'
        : 'Real-station readings with Heat Index ≥ $from °C (Extreme Caution) will appear here.';
  }

  String get cachedAlertsNotice => isVi
      ? 'Đang hiển thị cảnh báo từ lần đồng bộ trước.'
      : 'Showing alerts from the previous sync.';

  /// "32–41°C Rất thận trọng"; ngưỡng lấy từ kHeatLevelThresholds (NOAA).
  String thresholdScaleItem(int level) {
    const t = kHeatLevelThresholds;
    final label = warningLabel(level);
    if (level <= 0) return '< ${t.first.round()}°C $label';
    if (level >= t.length) return '≥ ${t.last.round()}°C $label';
    return '${t[level - 1].round()}–${t[level].round()}°C $label';
  }

  String get thresholdScaleSafe => thresholdScaleItem(0);
  String get thresholdScaleSource => isVi
      ? 'Thang NOAA / National Weather Service'
      : 'NOAA / National Weather Service scale';

  // Station detail screen
  String get refreshStationTooltip =>
      isVi ? 'Làm mới điểm đo' : 'Refresh station';
  String get stationRemovedNotice => isVi
      ? 'Điểm đo đã ngừng theo dõi hoặc không còn tồn tại.'
      : 'Station is paused or no longer exists.';
  String get currentDataStaleTitle => isVi
      ? 'Dữ liệu hiện tại chưa được làm mới'
      : 'Current Data Not Refreshed';
  String get offlineReadingNotice => isVi
      ? 'Thiết bị chưa gửi tín hiệu mới. Các chỉ số trên thuộc lần đo gần nhất.'
      : 'Device has not sent a new signal. Showing the latest saved reading.';
  String get locatingDetailMessage => isVi
      ? 'Đang định vị · Trạm chưa gửi tọa độ. Số đo vẫn được cập nhật.'
      : 'Locating · Station has not sent coordinates yet. Telemetry still updates.';
  String measurementTimeLabel(DateTime? dt) => isVi
      ? 'Lần đo: ${displayTime(dt)}'
      : 'Measured: ${dt == null ? 'No timestamp' : displayTime(dt)}';
  String locationUpdatedLabel(DateTime? dt) => isVi
      ? 'Cập nhật vị trí: ${displayTime(dt)}'
      : 'Location fix: ${dt == null ? 'No timestamp' : displayTime(dt)}';
  String coordinatesLabel(double lat, double lon) => isVi
      ? 'Vị trí: ${lat.toStringAsFixed(5)}, ${lon.toStringAsFixed(5)}'
      : 'Coordinates: ${lat.toStringAsFixed(5)}, ${lon.toStringAsFixed(5)}';

  String get forecast5hTitle =>
      isVi ? 'Dự báo 5 giờ tới' : '5-Hour Heat Forecast';
  String get forecast5hSubtitle => isVi
      ? 'Chỉ số nóng bức · Mô hình LSTM thử nghiệm'
      : 'Heat Index · Experimental LSTM Model';
  String get forecastUnavailableTitle =>
      isVi ? 'Chưa có dự báo' : 'Forecast Unavailable';
  String get forecastEmptyMessage => isVi
      ? 'Máy chủ chưa trả về kết quả dự báo.'
      : 'Server has not returned forecast values yet.';
  String forecastErrorText(String? code, String fallback) {
    if (isVi) return fallback;
    return switch (code) {
      'insufficient_data' =>
        'At least 12 consecutive hourly readings are required to forecast the next 5 hours.',
      'stale_data' =>
        'Latest reading is older than 2 hours; waiting for fresh station data before forecasting.',
      'model_unavailable' => 'Forecast model is temporarily unavailable.',
      _ => fallback,
    };
  }

  String forecastGeneratedAt(DateTime? dt) =>
      isVi ? 'Tạo lúc ${displayTime(dt)}' : 'Generated ${displayTime(dt)}';
  String get forecastExperimentalFallback => isVi
      ? 'Mô hình thử nghiệm, được huấn luyện bằng dữ liệu mô phỏng.'
      : 'Experimental model trained on simulated data.';

  String get historyTitle => isVi ? 'Lịch sử đo' : 'Measurement History';
  String get historySubtitle => isVi
      ? 'Tối đa 200 lần đo trong khoảng đã chọn'
      : 'Up to 200 readings in selected range';
  String get timeframeTooltip => isVi ? 'Khoảng thời gian' : 'Timeframe';
  String get hours24 => isVi ? '24 giờ' : '24 hours';
  String get days7 => isVi ? '7 ngày' : '7 days';
  String get historyLoadErrorTitle =>
      isVi ? 'Không tải được lịch sử' : 'Failed to Load History';
  String get historyEmptyTitle =>
      isVi ? 'Chưa có dữ liệu trong khoảng này' : 'No Data in This Period';
  String get historyEmptyMessage => isVi
      ? 'Chọn khoảng thời gian khác hoặc chờ thiết bị gửi dữ liệu.'
      : 'Try another timeframe or wait for the device to send data.';

  /// Chú thích thang mức nóng bức, sinh từ [kHeatLevelThresholds] (NOAA).
  String get thresholdFootnote {
    final items = [
      for (var i = 0; i < kHeatLevelThresholds.length; i++)
        '${isVi ? 'từ' : '≥'} ${kHeatLevelThresholds[i].round()} °C '
            '${warningLabel(i + 1)}',
    ].join('; ');
    return '$thresholdScaleSource: $items.';
  }

  String get tableTime => isVi ? 'Thời gian' : 'Time';
  String get tableTemp => isVi ? 'Nhiệt độ' : 'Temp';
  String get tableHumidity => isVi ? 'Độ ẩm' : 'Humidity';
  String get tableHeatIndex => isVi ? 'Nóng bức' : 'Heat Index';
  String get historyTableNote => isVi
      ? 'Hiển thị tối đa 30 lần đo mới nhất; biểu đồ thể hiện toàn bộ kết quả đã tải.'
      : 'Showing up to 30 latest readings; chart reflects all loaded records.';
  String get statsMin => isVi ? 'Thấp nhất' : 'Min';
  String get statsAvg => isVi ? 'Trung bình' : 'Avg';
  String get statsMax => isVi ? 'Cao nhất' : 'Max';

  // Weather tab
  String get weatherHeader =>
      isVi ? 'Thời tiết hiện tại theo khu vực' : 'Current local weather';

  /// [source]: nguồn máy chủ dùng (ẩn tên nhà cung cấp ngoài trên giao diện).
  String weatherHeaderFrom(String source) => weatherHeader;
  String get referenceStation =>
      isVi ? 'Điểm đo tham chiếu' : 'Reference Station';
  String get weatherLocationFailed => isVi
      ? 'Chưa lấy được vị trí. Kiểm tra quyền định vị hoặc chọn một điểm đo.'
      : 'Location unavailable. Check permissions or select a station.';
  String get weatherLocationHelp => isVi
      ? 'Khi bạn chọn dùng vị trí, tọa độ làm tròn được gửi để lấy thời tiết khu vực.'
      : 'When enabled, rounded coordinates are sent to fetch local weather.';
  String get useMyLocation => isVi ? 'Dùng vị trí của tôi' : 'Use my location';
  String get useStationWeather =>
      isVi ? 'Về thời tiết trạm' : 'Use station weather';
  String get refreshWeather => isVi ? 'Làm mới thời tiết' : 'Refresh weather';
  String weatherLoadErrorTitle(String label) => isVi
      ? 'Chưa tải được thời tiết tại $label'
      : 'Unable to load weather at $label';
  String get cachedWeatherNotice =>
      isVi ? 'Đang hiển thị lần tải gần nhất.' : 'Showing last loaded weather.';
  String get currentLabel => isVi ? 'Hiện tại' : 'Now';

  /// Trạm mất kết nối hoặc lâu không gửi: số đo hiện ra là số cũ, không phải hiện tại.
  String get staleReadingLabel => isVi ? 'Số đo cũ' : 'Old reading';
  String staleReadingAt(String stationName, String when) {
    final trimmed = stationName.trim();
    if (isVi) {
      final hasPrefix = RegExp(
        r'^trạm\b',
        caseSensitive: false,
      ).hasMatch(trimmed);
      final label = trimmed.isEmpty
          ? 'Trạm đo'
          : (hasPrefix ? trimmed : 'Trạm $trimmed');
      return '$label mất kết nối · số đo lúc $when';
    }
    final hasPrefix = RegExp(
      r'^station\b',
      caseSensitive: false,
    ).hasMatch(trimmed);
    final label = trimmed.isEmpty
        ? 'Station'
        : (hasPrefix ? trimmed : 'Station $trimmed');
    return '$label offline · measured $when';
  }

  // Cảm biến mưa của trạm chỉ báo có/không mưa (HeatWatch không dự báo mưa).
  String get stationRainLabel => isVi ? 'Mưa tại trạm' : 'Station rain';
  String stationRainValue(bool? raining) => switch (raining) {
    true => isVi ? 'Có mưa' : 'Raining',
    false => isVi ? 'Không mưa' : 'No rain',
    null => '—',
  };
  String weatherUpdatedAt(String time) => isVi
      ? 'Cập nhật $time · Giờ tại vị trí xem'
      : 'Updated $time · Local time';
  String get yourArea => isVi ? 'Khu vực của bạn' : 'Your area';
  String get defaultCity =>
      isVi ? 'TP. Hồ Chí Minh · mặc định' : 'Ho Chi Minh City · default';
  String get forecastCardTitle =>
      isVi ? 'Dự báo nóng bức 5 giờ tới' : '5-Hour Heat Forecast';
  String get forecastCardSubtitle =>
      isVi ? 'Mô hình LSTM · Số đo trạm' : 'LSTM Model · Station data';
  String get loadingForecast =>
      isVi ? 'Đang tải dự báo LSTM…' : 'Loading LSTM forecast…';
  String get noStationForForecast => isVi
      ? 'Chưa có điểm đo để xem dự báo.'
      : 'Select a station to view forecast.';

  // Tìm đường tránh nóng (xếp hạng chỉ theo chỉ số nóng bức)
  String get routePlannerTitle =>
      isVi ? 'Tìm đường tránh nóng' : 'Cooler Route Finder';
  String get routePlannerSubtitle => isVi
      ? 'Điểm đi thủ công hoặc vị trí của tôi'
      : 'Manual origin or my current location';
  String get routeOriginLabel => isVi ? 'Điểm đi' : 'Origin';
  String get routeDestLabel => isVi ? 'Điểm đến' : 'Destination';
  String get routeCoordHint =>
      isVi ? 'Địa chỉ hoặc vĩ độ, kinh độ' : 'Address or latitude, longitude';
  String get routeOriginDefaultMsg => isVi
      ? 'Điểm đi mặc định là vị trí hiện tại. Có thể sửa lại; tọa độ chỉ được gửi khi bấm Tìm đường.'
      : 'Default origin is your location. Editable; coordinates are sent only on search.';
  String get vehicleLabel => isVi ? 'Phương tiện' : 'Vehicle';
  String get motorcycle => isVi ? 'Xe máy' : 'Motorcycle';
  String get car => isVi ? 'Ô tô' : 'Car';
  String get pickDepartureTitle =>
      isVi ? 'Chọn giờ khởi hành' : 'Schedule departure';
  String get leaveNow => isVi ? 'Đi ngay' : 'Leave now';
  String get deviceTime => isVi ? 'Giờ trên thiết bị' : 'Device time';
  String get chooseDateTime =>
      isVi ? 'Chọn giờ khởi hành' : 'Pick departure time';
  String get departureWithin5h => isVi
      ? 'Chỉ chọn được trong 5 giờ tới (dự báo LSTM có 5 giờ).'
      : 'Within the next 5 hours only (the LSTM forecast covers 5 hours).';
  String departureTooLate(String until) => isVi
      ? 'Giờ khởi hành phải trong 5 giờ tới, tức là trước $until.'
      : 'Departure must be within the next 5 hours, before $until.';
  String get findRoute => isVi ? 'Tìm đường' : 'Find route';
  String get findingRoute => isVi ? 'Đang tìm…' : 'Searching…';
  String get clearRoute => isVi ? 'Xóa tuyến' : 'Clear';
  String get selectDepartureFirst =>
      isVi ? 'Chọn ngày giờ khởi hành trước.' : 'Please select departure time.';
  String get searchingRoutesMsg => isVi
      ? 'Đang tìm tuyến và đánh giá nóng bức…'
      : 'Finding routes and evaluating heat…';
  String get singleRouteOnly => isVi
      ? 'Chỉ tìm được một tuyến phù hợp.'
      : 'Only one suitable route was found.';
  String get chooseExactAddress =>
      isVi ? 'Chọn đúng địa chỉ' : 'Select Exact Address';
  String get routeRecommended =>
      isVi ? 'Tuyến phù hợp nhất' : 'Best Recommended';
  String get routeShortest => isVi ? 'Tuyến ngắn nhất' : 'Shortest Route';
  String get routeLowestRisk =>
      isVi ? 'Tuyến ít nóng bức nhất' : 'Lowest Heat Exposure';
  String get routeUnavailable => isVi
      ? 'Chưa đủ dữ liệu nóng bức để xếp hạng'
      : 'Insufficient heat data to rank';

  /// Vì sao tuyến chưa được xếp hạng: chỉ [percent]% thời gian đi có số đo
  /// hoặc dự báo của trạm trong 2 km.
  String routeUnrankedReason(double? percent) {
    final share = (percent ?? 0).round();
    return isVi
        ? 'Chỉ $share% thời gian đi có số đo hoặc dự báo của trạm trong bán kính 2 km; phần còn lại nằm ngoài phạm vi trạm nên chưa xếp hạng được.'
        : 'Only $share% of the trip has station readings or forecasts within 2 km; the rest is outside station range, so routes are not ranked.';
  }

  String get rainNoticeTitle =>
      isVi ? 'Trạm đo gần tuyến báo mưa' : 'Station near route reports rain';
  String get sameAsRecommended =>
      isVi ? 'Trùng với tuyến phù hợp nhất' : 'Same as recommended route';
  String get viewOnMap => isVi ? 'Xem trên bản đồ' : 'Show on map';
  String get viewingOnMap =>
      isVi ? 'Đang hiển thị trên bản đồ' : 'Shown on map';
  String otherRoutesLabel(int count) =>
      isVi ? 'Tuyến khác ($count)' : 'Other routes ($count)';
  String get segmentDetailsTitle => isVi
      ? 'Nguồn dữ liệu từng đoạn của tuyến đang chọn'
      : 'Segment Data Sources for Selected Route';
  String get routeLegendColorNote => isVi
      ? 'Màu đoạn đường theo chỉ số nóng bức (thang NOAA): xanh dưới 32 °C, cam 32–41 °C (rất thận trọng), đỏ từ 41 °C (nguy hiểm), xám thiếu dữ liệu.'
      : 'Segment colors by heat index (NOAA scale): green below 32 °C, amber 32–41 °C (extreme caution), red from 41 °C (danger), gray missing data.';
  String get routeLegendSourceNote => isVi
      ? 'Nguồn chỉ số nóng bức: nét liền trạm đo thật (SHT31), nét chấm dự báo LSTM hoặc trạm mô phỏng. Tuyến đường từ Valhalla/OpenStreetMap.'
      : 'Heat sources: solid real station (SHT31), dotted LSTM forecast or simulated station. Routing by Valhalla/OSM.';

  String routeRiskLabel(RouteRisk risk) => isVi
      ? risk.label
      : switch (risk) {
          RouteRisk.low => 'Low',
          RouteRisk.moderate => 'Extreme caution',
          RouteRisk.high => 'Danger',
          RouteRisk.unknown => 'Insufficient data',
        };

  String routeHeatSourceLabel(RouteHeatSource source) => isVi
      ? source.label
      : switch (source) {
          RouteHeatSource.esp32 => 'Station (SHT31)',
          RouteHeatSource.lstm => 'LSTM Forecast',
          RouteHeatSource.simulated => 'Simulated station',
          RouteHeatSource.unknown => 'No source',
        };
}

/// Câu báo lỗi (thường từ máy chủ, viết tiếng Việt) khi người dùng nói tiếng
/// Anh: đổi sang tiếng Anh để trợ lý trả lời đúng tiếng người dùng.
String problemInEnglish(String text) {
  final clean = text.trim();
  final noStationNear = RegExp(
    r'^Chưa có trạm đo gần (.+?)\.?$',
    caseSensitive: false,
  ).firstMatch(clean);
  if (noStationNear != null) {
    final where = noStationNear.group(1)!.trim();
    final target = where.toLowerCase() == 'chỗ bạn' ? 'you' : where;
    return 'There is no measuring station near $target yet.';
  }
  const known = {
    'Chưa có trạm đo đang hoạt động':
        'There is no active measuring station within 3 km of this location.',
    'Hai điểm cần cách nhau':
        'The two places must be between 50 m and 500 km apart in a straight line.',
    'Không tìm thấy địa chỉ':
        'I could not find that address. Try adding the city or province.',
    'Không tìm được tuyến':
        'I could not find a suitable route between those two places.',
    'Dịch vụ tìm đường hoặc thời tiết':
        'The routing or weather service is not responding. Please try again.',
    'Không kết nối được dịch vụ':
        'I cannot reach the routing or weather service. Please try again.',
    'Máy chủ phản hồi quá lâu':
        'The server is taking too long to answer. Please try again in a moment.',
    'Dịch vụ tìm đường đang bận':
        'The routing service is busy. Please try again.',
    'Đang có nhiều yêu cầu':
        'Too many route requests right now. Please try again shortly.',
    'Không đọc được': 'I could not read the address results. Please try again.',
    'Giờ khởi hành':
        'That departure time is not valid. Pick a time within the next 5 hours.',
    'Tọa độ cần có dạng':
        'Coordinates must be latitude, longitude within the valid range.',
    'Chưa lấy được vị trí':
        'I could not get your location. Please allow location access.',
    'Không lấy được vị trí':
        'I could not get your location. Please allow location access.',
    'Không tải được thời tiết':
        'I could not load the weather. Please try again.',
    'Câu nói quá dài': 'Message is too long (max 300 characters).',
    'Bạn hỏi nhanh quá':
        'You are asking too fast. Please wait a moment and try again.',
    'Chưa nghe thấy câu nói': 'I did not hear anything. Please try again.',
  };
  for (final entry in known.entries) {
    if (clean.contains(entry.key)) return entry.value;
  }
  // Câu đã là tiếng Anh (hoặc lỗi lạ): giữ nguyên nếu không có dấu tiếng Việt.
  final vietnamese = RegExp(
    r'[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]',
    caseSensitive: false,
  );
  return vietnamese.hasMatch(clean)
      ? 'Sorry, I could not do that right now. Please try again.'
      : clean;
}
