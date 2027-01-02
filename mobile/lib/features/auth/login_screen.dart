import 'dart:async';
import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../native/sms_code.dart';
import '../../session/prefs.dart';
import '../../session/session.dart';
import '../schedule/schedule_data.dart';
import '../../shared/phone.dart';
import '../../ui/heading.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../../ui/wordmark.dart';
import 'code_input.dart';
import 'phone_input.dart';
import 'privacy_link.dart';

/// Logging in: the phone number, then the 6-digit code from the SMS. A new company is registered on the website.
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  RequestCodeOut? _sent;
  late final bool _sessionEnded;

  @override
  void initState() {
    super.initState();
    _sessionEnded = ref.read(sessionEndedProvider);
    final prefs = ref.read(prefsProvider);
    final stored = prefs.get(Prefs.challengeKey);
    if (stored != null) {
      final now = ref.read(clockProvider)().millisecondsSinceEpoch;
      try {
        final data = jsonDecode(stored) as Map<String, dynamic>;
        final remaining = ((data['expires'] as int) - now) / 1000;
        if (remaining > 0) {
          final resend = ((data['resend'] as int) - now) / 1000;
          _sent = RequestCodeOut(
            phone: data['phone'] as String,
            expiresInS: remaining.ceil(),
            resendAfterS: resend > 0 ? resend.ceil() : 0,
          );
        }
      } on FormatException {
        // An unreadable challenge starts a new login.
      } on TypeError {
        // The stored challenge is incomplete.
      }
      if (_sent == null) prefs.set(Prefs.challengeKey, null);
    }
    // Said once: cleared after this first frame (providers may not change while the screen is being built).
    if (_sessionEnded) {
      WidgetsBinding.instance.addPostFrameCallback((_) => ref.read(sessionEndedProvider.notifier).clear());
    }
  }

  void _remember(RequestCodeOut? sent) {
    final now = ref.read(clockProvider)();
    ref
        .read(prefsProvider)
        .set(
          Prefs.challengeKey,
          sent == null
              ? null
              : jsonEncode({
                  'phone': sent.phone,
                  'expires': now.add(Duration(seconds: sent.expiresInS)).millisecondsSinceEpoch,
                  'resend': now.add(Duration(seconds: sent.resendAfterS)).millisecondsSinceEpoch,
                }),
        );
    setState(() => _sent = sent);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) => SingleChildScrollView(
            padding: columnPadding(context, top: 24, bottom: 32),
            child: ConstrainedBox(
              constraints: BoxConstraints(minHeight: constraints.maxHeight - 56),
              child: IntrinsicHeight(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Wordmark(),
                    const SizedBox(height: 32),
                    Expanded(
                      child: _sent == null
                          ? _PhoneStep(sessionEnded: _sessionEnded, onSent: _remember)
                          : _CodeStep(
                              key: ValueKey(_sent),
                              sent: _sent!,
                              onResent: _remember,
                              onChangePhone: () => _remember(null),
                            ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _PhoneStep extends ConsumerStatefulWidget {
  const _PhoneStep({required this.sessionEnded, required this.onSent});

  final bool sessionEnded;
  final ValueChanged<RequestCodeOut> onSent;

  @override
  ConsumerState<_PhoneStep> createState() => _PhoneStepState();
}

class _PhoneStepState extends ConsumerState<_PhoneStep> {
  final _phone = TextEditingController();
  final _focus = FocusNode();
  String _region = poland.region;
  String? _fieldError;
  String? _requestError;
  bool _pending = false;

  @override
  void dispose() {
    _phone.dispose();
    _focus.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_pending) return;
    final problem = phoneProblem(_region, _phone.text);
    setState(() {
      _fieldError = problem;
      _requestError = null;
    });
    if (problem != null) return;
    setState(() => _pending = true);
    // Android: the SMS may come before the server answers, so the wait for it starts first.
    final sms = ref.read(smsCodeProvider)..start();
    try {
      final sent = await ref
          .read(apiProvider)
          .auth
          .requestCode(
            body: RequestCodeIn(phone: phoneToSend(_region, _phone.text), purpose: RequestCodeInPurpose.login),
          );
      if (mounted) widget.onSent(sent);
    } catch (error) {
      sms.stop();
      if (mounted) setState(() => _requestError = errorMessage(error, networkProblem));
    } finally {
      if (mounted) setState(() => _pending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AutofillGroup(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const PageTitle('Zaloguj się'),
          const SizedBox(height: 8),
          const Text('Dostaniesz SMS z\u00a0kodem.', style: TextStyle(color: AppColors.inkMuted)),
          if (widget.sessionEnded) ...[
            const SizedBox(height: 8),
            const Notice('Sesja wygasła. Zaloguj się jeszcze raz. To, co już zapisane, zostało.'),
          ],
          const SizedBox(height: 20),
          const Text('Numer telefonu', style: TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          PhoneInput(
            region: _region,
            onRegionChanged: (region) => setState(() => _region = region),
            controller: _phone,
            focusNode: _focus,
            error: _fieldError,
            enabled: !_pending,
            onSubmitted: _submit,
          ),
          if (_requestError != null) ...[const SizedBox(height: 16), InlineError(_requestError!)],
          const Spacer(),
          const SizedBox(height: 24),
          FilledButton(onPressed: _pending ? null : _submit, child: Text(_pending ? 'Wysyłam kod…' : 'Wyślij kod SMS')),
          const SizedBox(height: 8),
          const PrivacyLink(),
        ],
      ),
    );
  }
}

class _CodeStep extends ConsumerStatefulWidget {
  const _CodeStep({super.key, required this.sent, required this.onResent, required this.onChangePhone});

  final RequestCodeOut sent;
  final ValueChanged<RequestCodeOut> onResent;
  final VoidCallback onChangePhone;

  @override
  ConsumerState<_CodeStep> createState() => _CodeStepState();
}

class _CodeStepState extends ConsumerState<_CodeStep> {
  final _code = TextEditingController();
  String _typedCode = '';
  Timer? _timer;
  late int _left = widget.sent.resendAfterS;
  bool _checking = false;
  bool _resending = false;
  String? _verifyError;
  String? _resendError;
  late final void Function() _stopSms;

  @override
  void initState() {
    super.initState();
    _code.addListener(_typed);
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (_left > 0) setState(() => _left -= 1);
    });
    // Android: the code from the SMS the person lets the app read fills the boxes (and is checked at once).
    _stopSms = ref.read(smsCodeProvider).listen((code) {
      if (mounted && !_checking) _code.text = code;
    });
  }

  @override
  void dispose() {
    _stopSms();
    _timer?.cancel();
    _code.dispose();
    super.dispose();
  }

  void _typed() {
    // The field also reports a moved cursor: touching the boxes after a wrong code must not send it again.
    if (_code.text == _typedCode) return;
    _typedCode = _code.text;
    // A new digit starts a new try: the old "wrong code" message would only confuse.
    if (_verifyError != null && _code.text.length < 6) setState(() => _verifyError = null);
    if (_code.text.length == 6 && !_checking) _verify(_code.text);
  }

  Future<void> _verify(String code) async {
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      _checking = true;
      _verifyError = null;
    });
    try {
      final me = await ref
          .read(apiProvider)
          .auth
          .verifyCode(
            body: VerifyCodeIn(phone: widget.sent.phone, code: code),
          );
      // The server handed over the session key; who is logged in decides where the router goes.
      container.read(prefsProvider).set(Prefs.challengeKey, null);
      container.read(meProvider.notifier).put(me);
    } catch (error) {
      if (mounted) setState(() => _verifyError = errorMessage(error, networkProblem));
    } finally {
      if (mounted) setState(() => _checking = false);
    }
  }

  Future<void> _resend() async {
    setState(() {
      _resending = true;
      _resendError = null;
    });
    // A new wait: the new SMS comes after it began (an earlier code that comes late is caught too).
    ref.read(smsCodeProvider).start();
    try {
      final sent = await ref
          .read(apiProvider)
          .auth
          .requestCode(
            body: RequestCodeIn(phone: widget.sent.phone, purpose: RequestCodeInPurpose.login),
          );
      if (mounted) widget.onResent(sent);
    } catch (error) {
      if (mounted) setState(() => _resendError = errorMessage(error, networkProblem));
    } finally {
      if (mounted) setState(() => _resending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final minutes = _left ~/ 60;
    final seconds = (_left % 60).toString().padLeft(2, '0');
    final valid = (widget.sent.expiresInS / 60).round().clamp(1, 999);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const PageTitle('Wpisz kod z SMS-a'),
        const SizedBox(height: 8),
        Text.rich(
          TextSpan(
            style: const TextStyle(color: AppColors.inkMuted),
            children: [
              const TextSpan(text: 'SMS poszedł na numer '),
              TextSpan(
                // Never broken over two lines.
                text: prettyPhone(widget.sent.phone).replaceAll(' ', '\u00a0'),
                style: const TextStyle(color: AppColors.ink, fontWeight: FontWeight.w600),
              ),
              TextSpan(text: '. Kod jest ważny $valid min.'),
            ],
          ),
        ),
        const SizedBox(height: 4),
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton(
            style: AppButtons.helper(),
            onPressed: widget.onChangePhone,
            child: const Text('Zmień numer telefonu'),
          ),
        ),
        const SizedBox(height: 20),
        CodeInput(controller: _code, enabled: !_checking, invalid: _verifyError != null),
        const SizedBox(height: 16),
        if (_checking) ...[
          const Text('Sprawdzam kod…', style: TextStyle(color: AppColors.inkMuted)),
          const SizedBox(height: 16),
        ] else if (_verifyError != null) ...[
          InlineError(_verifyError!),
          const SizedBox(height: 16),
        ],
        if (_resendError != null) ...[InlineError(_resendError!), const SizedBox(height: 16)],
        // Right under the code: at the end of the screen the phone's keyboard covered it.
        if (_left > 0)
          Text('Nowy kod możesz dostać za $minutes:$seconds.', style: const TextStyle(fontWeight: FontWeight.w600))
        else
          OutlinedButton(onPressed: _resending ? null : _resend, child: const Text('Wyślij kod jeszcze raz')),
      ],
    );
  }
}
