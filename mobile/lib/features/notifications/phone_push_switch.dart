import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../native/push.dart';
import '../../session/session.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';

/// "Na tym telefonie" ("Na tym urządzeniu" on a tablet) on "Powiadomienia" (the website's `PhonePushSwitch`): turns
/// push notifications off (and on again) for the logged-in person on this phone. Off until the system allowed them;
/// turning it on then asks the system. Off means the server stops sending them (`DELETE
/// /me/push-devices`); the list in the app stays as it is. Hidden in a build without push.
class PhonePushSwitch extends ConsumerStatefulWidget {
  const PhonePushSwitch({super.key});

  @override
  ConsumerState<PhonePushSwitch> createState() => _PhonePushSwitchState();
}

class _PhonePushSwitchState extends ConsumerState<PhonePushSwitch> {
  PushSwitch? _state;
  String? _person;
  bool _busy = false;
  bool _failed = false;
  late final AppLifecycleListener _lifecycle;
  late final StreamSubscription<void> _registration;
  int _readNumber = 0;

  @override
  void initState() {
    super.initState();
    // Back from the phone's settings, where the notifications may have been allowed or blocked.
    _registration = ref.read(pushProvider).registrationChanges.listen((_) => _read());
    _lifecycle = AppLifecycleListener(onResume: _read);
  }

  @override
  void dispose() {
    _retry?.cancel();
    unawaited(_registration.cancel());
    _lifecycle.dispose();
    super.dispose();
  }

  /// How long to wait before asking the phone again when it did not answer: a few times, a little longer each time.
  static const retries = [Duration(seconds: 1), Duration(seconds: 2), Duration(seconds: 4), Duration(seconds: 8)];
  Timer? _retry;

  void _read({int attempt = 0}) {
    _retry?.cancel();
    final person = _person;
    final number = ++_readNumber;
    if (person == null) return;
    unawaited(
      ref.read(pushProvider).pushSwitch(person).then((state) {
        if (!mounted || _person != person || number != _readNumber) return;
        if (state.unanswered) {
          // Keep what the switch showed, and ask again.
          if (attempt < retries.length) {
            _retry = Timer(retries[attempt], () async {
              final push = ref.read(pushProvider);
              await push.registerIfAllowed();
              if (mounted && _person == person) _read(attempt: attempt + 1);
            });
          }
          return;
        }
        setState(() => _state = state);
      }),
    );
  }

  Future<void> _turn(bool on) async {
    final person = _person;
    if (person == null) return;
    setState(() {
      _busy = true;
      _failed = false;
    });
    try {
      final state = await ref.read(pushProvider).setPush(person, on: on);
      if (mounted && _person == person) setState(() => _state = state);
    } catch (_) {
      if (mounted && _person == person) setState(() => _failed = true);
    } finally {
      if (mounted && _person == person) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionProvider);
    final person = session is SessionReady ? session.me.id : null;
    if (person != _person) {
      _person = person;
      _busy = false;
      _failed = false;
      _state = null;
      _read();
    }
    final state = _state;
    if (person == null || state == null || !state.available) return const SizedBox.shrink();
    // An iPad (or another tablet) is not a phone.
    final tablet = MediaQuery.sizeOf(context).shortestSide >= tabletFrom;
    final device = tablet ? 'urządzeniu' : 'telefonie';
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Its own Material, so the tap's ripple shows on the card.
          Material(
            color: AppColors.surface,
            shape: RoundedRectangleBorder(
              side: const BorderSide(color: AppColors.line),
              borderRadius: BorderRadius.circular(AppRadius.lg),
            ),
            clipBehavior: Clip.antiAlias,
            child: SwitchListTile.adaptive(
              title: Text('Na tym $device', style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: switch (state.registration) {
                PushRegistration.pending => const Text('Włączanie powiadomień…'),
                PushRegistration.failed => const Text('Nie udało się włączyć powiadomień. Spróbuj ponownie.'),
                PushRegistration.idle => null,
              },
              value: state.on,
              onChanged: _busy || state.blocked || state.registration == PushRegistration.pending
                  ? null
                  : (on) => unawaited(_turn(on)),
              activeTrackColor: AppColors.accent,
              contentPadding: const EdgeInsets.symmetric(horizontal: 16),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg)),
            ),
          ),
          if (state.blocked) ...[
            const SizedBox(height: 8),
            Text(
              'Zezwól na powiadomienia w ustawieniach ${tablet ? 'urządzenia' : 'telefonu'}.',
              style: const TextStyle(fontSize: 14, color: AppColors.inkMuted),
            ),
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(
                onPressed: () => unawaited(ref.read(pushProvider).bridge.openNotificationSettings()),
                style: TextButton.styleFrom(padding: EdgeInsets.zero),
                child: Text('Otwórz ustawienia ${tablet ? 'urządzenia' : 'telefonu'}'),
              ),
            ),
          ],
          if (_failed) ...[
            const SizedBox(height: 8),
            const InlineError('Nie udało się wyłączyć. Sprawdź internet i spróbuj jeszcze raz.'),
          ],
        ],
      ),
    );
  }
}
