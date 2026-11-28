import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../session/session.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import '../notifications/notifications_data.dart';
import 'manager_chat.dart';
import 'manager_data.dart';

/// The manager's tabs on a phone (the website's panel keeps the rest: schedules, locations, people, rules):
/// "Oddane zmiany" and "Godziny" with the number of decisions waiting, "Powiadomienia" with the new ones, and the
/// assistant's chat as the last tab, which opens over them as a page of its own. No chat while the company's access
/// has expired, as on the website.
class ManagerShell extends ConsumerWidget {
  const ManagerShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  static const tabs = [
    (label: 'Oddane zmiany', icon: Icons.swap_horiz, selected: Icons.swap_horiz),
    (label: 'Godziny', icon: Icons.schedule_outlined, selected: Icons.schedule),
    (label: 'Powiadomienia', icon: Icons.notifications_outlined, selected: Icons.notifications),
  ];

  static const offersTab = 0;
  static const hoursTab = 1;
  static const notificationsTab = 2;

  /// A number on a tab's icon in the accent colour (no red), "9+" above nine; [words] is what a screen reader says.
  static Widget _withBadge(Widget icon, int count, String words) {
    if (count == 0) return icon;
    final shown = count > 9 ? '9+' : '$count';
    return Badge(
      label: Text(shown, semanticsLabel: '$words: $shown'),
      backgroundColor: AppColors.accent,
      textColor: AppColors.accentInk,
      child: icon,
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final company = managedCompany(ref.watch(sessionProvider));
    final chat = company != null && !company.readOnly;
    final badges = company == null
        ? const [0, 0, 0]
        : [
            ref.watch(managerOffersProvider(company.id)).value?.waiting ?? 0,
            ref.watch(managerHoursProvider(company.id)).value?.waiting ?? 0,
            ref.watch(notificationsProvider(company.id)).value?.unread ?? 0,
          ];
    Widget icon(int index, IconData data) =>
        _withBadge(Icon(data), badges[index], index == notificationsTab ? 'nowe' : 'czeka');
    return Scaffold(
      body: shell,
      bottomNavigationBar: LayoutBuilder(
        builder: (context, box) {
          final labels = [for (final tab in tabs) tab.label, if (chat) 'Asystent'];
          return MediaQuery(
            data: MediaQuery.of(context).copyWith(textScaler: tabLabelScaler(context, labels, box.maxWidth)),
            child: NavigationBar(
              selectedIndex: shell.currentIndex,
              onDestinationSelected: (index) {
                if (index == tabs.length) {
                  openManagerChat(context);
                  return;
                }
                // Tapping the open tab again goes back to its first screen.
                shell.goBranch(index, initialLocation: index == shell.currentIndex);
              },
              destinations: [
                for (final (index, tab) in tabs.indexed)
                  NavigationDestination(
                    icon: icon(index, tab.icon),
                    selectedIcon: icon(index, tab.selected),
                    label: tab.label,
                  ),
                if (chat) const NavigationDestination(icon: Icon(Icons.chat_bubble_outline), label: 'Asystent'),
              ],
            ),
          );
        },
      ),
    );
  }
}
