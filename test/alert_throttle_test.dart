import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/alert_throttle.dart';

void main() {
  final start = DateTime(2026, 12, 3, 20, 0);

  test('shows at most one popup every 10 minutes', () {
    final throttle = AlertPopupThrottle();
    expect(throttle.shouldShow(1, start), isTrue);
    expect(
      throttle.shouldShow(1, start.add(const Duration(seconds: 30))),
      isFalse,
    );
    expect(
      throttle.shouldShow(
        1,
        start.add(const Duration(minutes: 9, seconds: 59)),
      ),
      isFalse,
    );
    expect(
      throttle.shouldShow(1, start.add(const Duration(minutes: 10))),
      isTrue,
    );
    expect(
      throttle.shouldShow(1, start.add(const Duration(minutes: 15))),
      isFalse,
    );
  });

  test('a higher warning level is shown right away', () {
    final throttle = AlertPopupThrottle();
    expect(throttle.shouldShow(1, start), isTrue);
    expect(
      throttle.shouldShow(2, start.add(const Duration(minutes: 1))),
      isTrue,
    );
    // Sau đó lại tính 10 phút từ lần báo nguy hiểm.
    expect(
      throttle.shouldShow(2, start.add(const Duration(minutes: 2))),
      isFalse,
    );
    expect(
      throttle.shouldShow(1, start.add(const Duration(minutes: 5))),
      isFalse,
    );
    expect(
      throttle.shouldShow(1, start.add(const Duration(minutes: 11))),
      isTrue,
    );
  });
}
