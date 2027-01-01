import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'features/auth/invitations_screen.dart';
import 'features/availability/availability_screen.dart';
import 'features/auth/login_screen.dart';
import 'features/auth/delete_account_screen.dart';
import 'features/auth/my_data_screen.dart';
import 'features/employee/employee_shell.dart';
import 'features/manager/hours_screen.dart';
import 'features/manager/leaves_screen.dart';
import 'features/manager/manager_shell.dart';
import 'features/manager/offers_screen.dart';
import 'features/manager/website_screen.dart';
import 'features/notifications/notifications_screen.dart';
import 'features/schedule/my_schedule_screen.dart';
import 'features/start_screen.dart';
import 'session/session.dart';

/// The app's screens have the website's addresses (`/grafik`, `/kiedy-moge`, `/powiadomienia`, `/zaproszenia`,
/// `/kierownik/oddane-zmiany`, `/kierownik/godziny`, `/kierownik/powiadomienia`), so the screen a push notification
/// names (backend `notifications.services.push_path`) opens here the same way.
///
/// Where the person may be, given who is logged in. Null = stay. While the session is loading or failed, every
/// screen stays and shows that state itself, so a link that opened the app is not lost.
String? sessionRedirect(Session session, Uri uri) {
  final path = uri.path;
  switch (session) {
    case SessionLoading() || SessionError():
      return null;
    case SessionLoggedOut():
      return path == '/logowanie' ? null : '/logowanie';
    case SessionReady(:final me, :final company, :final isManager):
      if (path == '/' || path == '/logowanie') {
        if (me.pendingInvitations > 0 || company == null) return '/zaproszenia';
        return isManager ? managerHome : '/grafik';
      }
      // Someone without a company has only the invitations and their own data.
      if (company == null && path != '/zaproszenia' && !path.startsWith('/twoje-dane')) return '/zaproszenia';
      // The manager's screens are for the company's managers; anyone else has their own schedule.
      if (isManagerPath(path) && !isManager) return '/grafik';
      return null;
  }
}

/// The manager's first screen in the app.
const managerHome = '/kierownik/oddane-zmiany';

bool isManagerPath(String path) => path == '/kierownik' || path.startsWith('/kierownik/');

/// "Na stronie" about one of the website's manager screens the app does not have ([path] with its search part).
String websiteRoute(String path) => Uri(path: '/kierownik/na-stronie', queryParameters: {'adres': path}).toString();

final _websitePath = RegExp(r'^/kierownik(?:/[\w-]{1,64}){0,4}(?:\?[\w=&%-]{0,300})?$');

/// The website's address from `?adres=`, only one of the manager's screens; anything else is the panel's start. The
/// app never leads to "Dostęp" (access codes; Apple's rule 3.1.1).
String websitePath(String? value) =>
    value != null && _websitePath.hasMatch(value) && !value.startsWith('/kierownik/dostep') ? value : '/kierownik';

final _isoDay = RegExp(r'^\d{4}-\d{2}-\d{2}$');
final _isoMonth = RegExp(r'^\d{4}-\d{2}$');
final _id = RegExp(r'^[\w-]{1,64}$');

/// `?dzien=2026-12-04` from a notification, or null for anything else.
String? searchDay(String? value) => value != null && _isoDay.hasMatch(value) ? value : null;

/// `?miesiac=2026-12` from a notification about that month's availability, or null for anything else.
String? searchMonth(String? value) => value != null && _isoMonth.hasMatch(value) ? value : null;

/// `?oferta=<id>`, `?okres=<id>`
String? searchId(String? value) => value != null && _id.hasMatch(value) ? value : null;

int _opened = 0;

/// Opens what a notification is about, every time afresh: a second reminder about January has the address of the
/// first one, and by then the person may be looking at February.
void openLink(GoRouter router, String path) => router.go(path, extra: ++_opened);

/// Tells the router to look again when the session changes (logged in, logged out, invitation accepted).
class _SessionListenable extends ChangeNotifier {
  void changed() => notifyListeners();
}

final routerProvider = Provider<GoRouter>((ref) {
  final listenable = _SessionListenable();
  ref.listen(sessionProvider, (_, _) => listenable.changed());
  ref.onDispose(listenable.dispose);
  return GoRouter(
    initialLocation: '/',
    refreshListenable: listenable,
    redirect: (context, state) => sessionRedirect(ref.read(sessionProvider), state.uri),
    routes: [
      GoRoute(path: '/', builder: (context, state) => const StartScreen()),
      GoRoute(path: '/logowanie', builder: (context, state) => const LoginScreen()),
      GoRoute(path: '/zaproszenia', builder: (context, state) => const InvitationsScreen()),
      GoRoute(
        path: '/twoje-dane',
        builder: (context, state) => const MyDataScreen(),
        routes: [GoRoute(path: 'usun-konto', builder: (context, state) => const DeleteAccountScreen())],
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => EmployeeShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/grafik',
                builder: (context, state) {
                  final day = searchDay(state.uri.queryParameters['dzien']);
                  final offer = searchId(state.uri.queryParameters['oferta']);
                  // A new notification opens the screen afresh on what it is about.
                  return ScheduleTab(key: ValueKey((state.extra, day, offer)), focusDay: day, focusOffer: offer);
                },
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/kiedy-moge',
                builder: (context, state) {
                  final month = searchMonth(state.uri.queryParameters['miesiac']);
                  return AvailabilityTab(key: ValueKey((state.extra, month)), month: month);
                },
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/powiadomienia', builder: (context, state) => const NotificationsTab())],
          ),
        ],
      ),
      GoRoute(
        path: '/kierownik/na-stronie',
        builder: (context, state) => WebsiteScreen(path: websitePath(state.uri.queryParameters['adres'])),
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => ManagerShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/kierownik/oddane-zmiany',
                builder: (context, state) {
                  final offer = searchId(state.uri.queryParameters['oferta']);
                  return OffersTab(key: ValueKey((state.extra, offer)), focusOffer: offer);
                },
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/kierownik/urlopy', builder: (context, state) => const LeavesTab())],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/kierownik/godziny', builder: (context, state) => const HoursTab())],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/kierownik/powiadomienia',
                builder: (context, state) => const NotificationsTab(forManager: true),
              ),
            ],
          ),
        ],
      ),
    ],
    // An address the app does not know: a manager's screen of the website opens "Na stronie", anything else (an old
    // link) starts over.
    onException: (context, state, router) =>
        router.go(isManagerPath(state.uri.path) ? websiteRoute(state.uri.toString()) : '/'),
  );
});
