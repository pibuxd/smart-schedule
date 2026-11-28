import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/native/sms_code.dart';

import '../helpers.dart';

// The website's `sms-code.test.ts`: the code from the SMS on Android, caught whether it comes before or after the
// code step opened.

void main() {
  test('is caught when the SMS comes before the server answered and the code step opened', () async {
    final phone = FakePhone();
    final sms = SmsCodeWait(phone, enabled: true)..start(); // before "request-code"
    phone.smsArrives('123456'); // the SMS is faster than the answer
    await pumpEventQueue();

    final codes = <String>[];
    sms.listen(codes.add);
    expect(codes, ['123456']);
    expect(phone.calls.where((call) => call == 'waitForSmsCode'), hasLength(1));
  });

  test('goes to the code step when it comes later, also after "send again"', () async {
    final phone = FakePhone();
    final sms = SmsCodeWait(phone, enabled: true)..start();
    final codes = <String>[];
    final stop = sms.listen(codes.add);
    sms.start(); // "Wyślij kod jeszcze raz"
    phone.smsArrives('654321');
    await pumpEventQueue();
    expect(codes, ['654321']);

    stop();
    await pumpEventQueue();
    expect(phone.calls, contains('stopSmsCode')); // leaving the step stops the wait
  });

  test('keeps waiting when a new code step takes over from the old one', () async {
    final phone = FakePhone();
    final sms = SmsCodeWait(phone, enabled: true)..start();
    final stopOld = sms.listen((_) {});
    final codes = <String>[];
    sms.listen(codes.add); // the new step listens before the old one is gone
    stopOld();
    await pumpEventQueue();
    expect(phone.calls, isNot(contains('stopSmsCode')));

    phone.smsArrives('111222');
    await pumpEventQueue();
    expect(codes, ['111222']);
  });

  test('takes only a code of six digits', () async {
    final phone = FakePhone();
    final sms = SmsCodeWait(phone, enabled: true)..start();
    final codes = <String>[];
    sms.listen(codes.add);
    phone.smsArrives('12345');
    await pumpEventQueue();
    expect(codes, isEmpty);
  });

  test('does not wait on an iPhone, which offers the code above the keyboard by itself', () async {
    final phone = FakePhone();
    final sms = SmsCodeWait(phone, enabled: false)..start();
    sms.listen((_) {})();
    await pumpEventQueue();
    expect(phone.calls, isEmpty);
  });
}
