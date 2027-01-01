import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../native/push.dart';
import '../../router.dart';
import '../../session/session.dart';
import '../auth/invitations_screen.dart';
import '../availability/availability_data.dart';
import '../manager/manager_chat.dart';
import '../manager/manager_data.dart';
import '../requests/requests_data.dart';
import '../schedule/schedule_data.dart';
import 'notifications_data.dart';

/// Push notifications for the whole app: registers the phone once someone is logged in (again after a new login),
/// opens the screen of a tapped notification in its company, and has the screens read their data again when a
/// notification comes while the app is open, when a change was refused because the screen was out of date, or when the
/// person comes back to the app.
class PushEvents extends ConsumerStatefulWidget {
  const PushEvents({super.key, required this.child});

  final Widget child;

  @override
  ConsumerState<PushEvents> createState() => _PushEventsState();
}

class _PushEventsState extends ConsumerState<PushEvents> {
  late final AppLifecycleListener _lifecycle;
  PushTarget? _pending;

  @override
  void initState() {
    super.initState();
    final push = ref.read(pushProvider);
    unawaited(push.start(open: _open, onReceived: _refresh));
    _lifecycle = AppLifecycleListener(
      onResume: () {
        // Notifications may have been allowed in the phone's settings meanwhile.
        unawaited(push.registerIfAllowed());
        _refresh();
      },
    );
    ref.listenManual<bool>(sessionEndedProvider, (_, ended) {
      if (ended) {
        _pending = null;
        unawaited(push.disable());
      }
    });
    ref.listenManual<int>(outdatedProvider, (_, _) => _refresh());
    ref.listenManual<Session>(sessionProvider, (before, session) {
      if (session is SessionLoggedOut) _pending = null;
      if (session is SessionReady) {
        // Once per login, not whenever `me` is read again: Android would ask someone who has just refused once more.
        if (before is! SessionReady || before.me.id != session.me.id) unawaited(push.enable(session.me.id));
        final pending = _pending;
        _pending = null;
        if (pending != null) {
          Future.microtask(() {
            if (mounted) _open(pending);
          });
        }
      }
    }, fireImmediately: true);
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  void _open(PushTarget target) {
    final company = target.companyId;
    final session = ref.read(sessionProvider);
    if (session is SessionLoading || session is SessionError) {
      _pending = target;
      return;
    }
    if (session is! SessionReady ||
        company == null ||
        session.me.id != target.recipientId ||
        !session.me.companies.any((c) => c.id == company)) {
      return;
    }
    if (session.company?.id != company) ref.read(companyChoiceProvider.notifier).choose(company);
    final router = ref.read(routerProvider);
    // What was opened over the tabs (the chat, a sheet) closes, so the notification's screen is the one on top.
    router.routerDelegate.navigatorKey.currentState?.popUntil((route) => route.settings is Page);
    final path = target.path;
    final known = !router.configuration.findMatch(Uri.parse(path)).isError;
    if (known) {
      openLink(router, path);
    } else if (isManagerPath(Uri.parse(path).path)) {
      // A manager's screen of the website ("Grafik", "Dyspozycje"): "Na stronie" opens it in the browser.
      router.go(websiteRoute(path));
    } else {
      // A screen the app does not know (a newer server): the notification itself, on "Powiadomienia".
      final now = ref.read(sessionProvider);
      router.go(now is SessionReady && now.isManager ? '/kierownik/powiadomienia' : '/powiadomienia');
    }
  }

  /// Everything the screens read from the server, with who is logged in: the company may have its access back, the
  /// person a new role, company or invitation. Only what is on screen is asked at once, the rest when it is opened.
  void _refresh() {
    ref.invalidate(meProvider);
    ref.invalidate(myInvitationsProvider);
    ref.invalidate(notificationsProvider);
    ref.invalidate(myScheduleProvider);
    ref.invalidate(availableOffersProvider);
    ref.invalidate(myAvailabilityProvider);
    ref.invalidate(myCalendarProvider);
    ref.invalidate(myRequestsProvider);
    ref.invalidate(managerOffersProvider);
    ref.invalidate(managerLeavesProvider);
    ref.invalidate(managerHoursProvider);
    ref.invalidate(managerOverviewProvider);
    ref.invalidate(handoverShiftsProvider);
    ref.invalidate(handoverCandidatesProvider);
    ref.invalidate(hoursReportProvider);
    ref.invalidate(assistantHistoryProvider);
    ref.invalidate(locationInstructionsProvider);
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
