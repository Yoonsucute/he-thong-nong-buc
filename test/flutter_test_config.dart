import 'dart:async';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';

/// Mọi test: bộ nhớ an toàn (token đăng nhập) chạy trong bộ nhớ, máy chưa
/// đăng nhập. Trên điện thoại thật đây là Android Keystore; trong test không
/// có plugin nên lời gọi sẽ treo mãi nếu không giả lập.
Future<void> testExecutable(FutureOr<void> Function() testMain) async {
  setUp(() => FlutterSecureStorage.setMockInitialValues({}));
  await testMain();
}
