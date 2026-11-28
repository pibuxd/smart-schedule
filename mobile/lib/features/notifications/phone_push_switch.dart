import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../native/push.dart';
import '../../session/session.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';

/// "Na tym telefonie" on "Powiadomienia" (the website's `PhonePushSwitch`): turns push notifications off (and on
/// again) for the logged-in person on this phone. Off means the server stops sending them (`DELETE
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

  @override
  void initState() {
    super.initState();
    // Back from the phone's settings, where the notifications may have been allowed or blocked.
    _lifecycle = AppLifecycleListener(onResume: _read);
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  void _read() {
    final person = _person;
    if (person == null) return;
    unawaited(
      ref.read(pushProvider).pushSwitch(person).then((state) {
        if (mounted && _person == person) setState(() => _state = state);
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
      if (mounted) setState(() => _state = state);
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionProvider);
    final person = session is SessionReady ? session.me.id : null;
    if (person != _person) {
      _person = person;
      _state = null;
      _read();
    }
    final state = _state;
    if (person == null || state == null || !state.available) return const SizedBox.shrink();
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
              title: const Text('Na tym telefonie', style: TextStyle(fontWeight: FontWeight.w600)),
              value: state.on,
              onChanged: _busy || state.blocked ? null : (on) => unawaited(_turn(on)),
              activeTrackColor: AppColors.accent,
              contentPadding: const EdgeInsets.symmetric(horizontal: 16),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg)),
            ),
          ),
          if (state.blocked) ...[
            const SizedBox(height: 8),
            const Text(
              'Zezwól na powiadomienia w ustawieniach telefonu.',
              style: TextStyle(fontSize: 14, color: AppColors.inkMuted),
            ),
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(
                onPressed: () => unawaited(ref.read(pushProvider).bridge.openNotificationSettings()),
                style: TextButton.styleFrom(padding: EdgeInsets.zero),
                child: const Text('Otwórz ustawienia telefonu'),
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
