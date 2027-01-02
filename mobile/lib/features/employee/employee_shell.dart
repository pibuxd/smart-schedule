import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../router.dart';
import '../../session/session.dart';
import '../../ui/app_tabs.dart';
import '../../ui/bar_line.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../auth/invitations_screen.dart';
import '../auth/profile_name_form.dart';
import '../availability/availability_data.dart';
import '../notifications/notifications_data.dart';
import '../requests/employee_chat.dart';

/// The employee's tabs (`AppTabs`: at the bottom of a phone, at the left edge of a wide screen): "Mój grafik", "Kiedy mogę", "Powiadomienia", and the assistant's
/// chat as the last one. Each tab keeps its own place when the person switches between them; the chat opens over them
/// as a page of its own. While the company's access has expired there is no chat.
class EmployeeShell extends ConsumerWidget {
  const EmployeeShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  static const tabs = [
    (label: 'Mój grafik', icon: Icons.calendar_month_outlined, selected: Icons.calendar_month),
    (label: 'Kiedy mogę', icon: Icons.event_available_outlined, selected: Icons.event_available),
    (label: 'Powiadomienia', icon: Icons.notifications_outlined, selected: Icons.notifications),
  ];

  /// "Kiedy mogę": while it is open, the chat talks about the month on screen.
  static const availabilityTab = 1;

  /// "Powiadomienia", with the number of new ones on its bell.
  static const notificationsTab = 2;

  /// The number of unseen notifications on the bell, in the accent colour (no red), "9+" above nine.
  static Widget _withBadge(Widget icon, int count) {
    if (count == 0) return icon;
    final shown = count > 9 ? '9+' : '$count';
    return Badge(
      label: Text(shown, semanticsLabel: 'nowe: $shown'),
      backgroundColor: AppColors.accent,
      textColor: AppColors.accentInk,
      child: icon,
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(sessionProvider);
    final company = session is SessionReady ? session.company : null;
    final chat = company != null && !company.readOnly;
    final assistantReads = !chat || assistantReadsOf(ref.watch(myAvailabilityProvider(company.id)));
    final unread = company == null ? 0 : ref.watch(notificationsProvider(company.id)).value?.unread ?? 0;
    final chatLabel = assistantReads ? 'Asystent' : 'Prośby';
    return AppTabs(
      selected: shell.currentIndex,
      onSelected: (index) {
        if (index == tabs.length) {
          final screen = ref.read(employeeChatMemoryProvider).screen;
          openEmployeeChat(context, ref, screen: shell.currentIndex == availabilityTab ? screen : null);
          return;
        }
        // Tapping the open tab again goes back to its first screen.
        shell.goBranch(index, initialLocation: index == shell.currentIndex);
      },
      tabs: [
        for (final (index, tab) in tabs.indexed)
          (
            label: tab.label,
            icon: _withBadge(Icon(tab.icon), index == notificationsTab ? unread : 0),
            selectedIcon: _withBadge(Icon(tab.selected), index == notificationsTab ? unread : 0),
          ),
        if (chat)
          (label: chatLabel, icon: const Icon(Icons.chat_bubble_outline), selectedIcon: const Icon(Icons.chat_bubble)),
      ],
      body: shell,
    );
  }
}

/// One tab's screen: its title with "Twoje dane" at the top right, then the notes every tab shows (the name to
/// fill in, a new invitation, the way to the manager's tabs) and the tab's content. Pull down to refresh. [bottom]
/// stays at the foot of the screen above the tabs while the content scrolls; [side] stays beside the column on a
/// wide screen. The title lines up with the content's column, also on an iPad. A low screen (a phone on its side)
/// gets a lower bar with the company's name beside the title.
///
/// On the manager's tabs ([manager]) the way back to the person's own schedule is "Mój grafik" at the top (only for
/// a manager who works shifts, like the website's menu), and a company without access says it can only be looked at.
class TabScreen extends ConsumerWidget {
  const TabScreen({
    super.key,
    required this.title,
    required this.children,
    this.onRefresh,
    this.bottom,
    this.side,
    this.manager = false,
  });

  final String title;
  final List<Widget> children;
  final Future<void> Function()? onRefresh;
  final Widget? bottom;
  final Widget? side;
  final bool manager;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(sessionProvider);
    if (session is! SessionReady) {
      return Scaffold(
        appBar: AppBar(title: BarLine(title)),
        body: switch (session) {
          SessionError() => Padding(
            padding: columnPadding(context, top: gutter, bottom: gutter),
            child: ErrorView(
              'Nie udało się otworzyć Grafikomatu. Sprawdź internet i spróbuj jeszcze raz.',
              onRetry: () => ref.invalidate(meProvider),
            ),
          ),
          _ => const Center(child: LoadingView('Otwieram Grafikomat…')),
        },
      );
    }
    final company = session.company;
    final low = isLowScreen(context);
    // With a panel beside it, the column is centred in the space left of the panel, and so is the title.
    final size = MediaQuery.sizeOf(context);
    final contentWidth = this.side == null ? size.width : size.width - sidePanelWidth - 1;
    final side = math.max(gutter, (contentWidth - column) / 2 + gutter);
    // One column, not a lazy list: a tapped notification scrolls to a row far down, which must already exist.
    final list = SingleChildScrollView(
      physics: const AlwaysScrollableScrollPhysics(),
      // The last row clears the system's gesture bar where no tab bar or panel below takes it.
      padding: EdgeInsets.fromLTRB(side, 8, side, 32 + (bottom == null ? MediaQuery.paddingOf(context).bottom : 0)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (session.me.firstName.isEmpty) ...[ProfileNameForm(me: session.me), const SizedBox(height: 16)],
          if (manager && company != null && company.readOnly) ...[
            const Notice('Grafiki możesz teraz tylko oglądać.'),
            const SizedBox(height: 16),
          ],
          if (!manager && session.isManager) ...[
            OutlinedButton(onPressed: () => context.go(managerHome), child: const Text('Przejdź do panelu kierownika')),
            const SizedBox(height: 16),
          ],
          if (session.me.pendingInvitations > 0) ...[
            OutlinedButton(
              onPressed: () => context.push('/zaproszenia'),
              child: Text(newInvitationsWords(session.me.pendingInvitations)),
            ),
            const SizedBox(height: 16),
          ],
          ...children,
        ],
      ),
    );
    const companyStyle = TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: AppColors.inkMuted);
    final companyName = company != null && session.me.companies.length > 1 ? company.name : null;
    // A wide screen: the title starts where the column does. The toolbar takes its title spacing off both sides of
    // the title (and centres it on an iPhone or iPad), so a wide spacing would leave the title too little room
    // ("Oddane z…" on an iPad lying down): the title gets the column's edge as its own indent instead.
    final wide = side > gutter;
    final titleWidget = low
        ? Text.rich(
            TextSpan(
              text: title,
              children: [if (companyName != null) TextSpan(text: '  $companyName', style: companyStyle)],
            ),
            style: const TextStyle(fontSize: 18),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          )
        : Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              BarLine(title),
              if (companyName != null) Text(companyName, style: companyStyle),
            ],
          );
    final crowded = (manager && company != null && company.worksShifts) || !_wordsFit(context, title, contentWidth);
    final appBar = AppBar(
      toolbarHeight: low
          ? 44
          : companyName == null
          ? null
          : twoLineBar(context),
      centerTitle: wide ? false : null,
      titleSpacing: wide ? 0 : side,
      actionsPadding: EdgeInsetsDirectional.only(end: side),
      title: wide
          ? Padding(
              padding: EdgeInsetsDirectional.only(start: side),
              child: titleWidget,
            )
          : titleWidget,
      actions: [
        if (manager && company != null && company.worksShifts)
          BarButton(
            child: TextButton(onPressed: () => context.go('/grafik'), child: const Text('Mój grafik')),
          ),
        // With words where there is room: a lone icon was not seen as a button. Beside "Mój grafik" (a manager who
        // also works shifts) and beside a title that would have to shrink ("Powiadomienia" on a narrow phone in
        // large text) the icon is framed.
        if (crowded)
          IconButton(
            tooltip: 'Twoje dane',
            style: AppButtons.icon(),
            icon: const Icon(Icons.account_circle_outlined),
            onPressed: () => context.push('/twoje-dane'),
          )
        else
          BarButton(
            child: TextButton.icon(
              icon: const Icon(Icons.account_circle_outlined, size: 22),
              onPressed: () => context.push('/twoje-dane'),
              label: const Text('Twoje dane'),
            ),
          ),
      ],
    );
    final refreshing = onRefresh == null ? list : RefreshIndicator.adaptive(onRefresh: onRefresh!, child: list);
    Widget body = bottom == null
        ? refreshing
        : Column(
            children: [
              Expanded(child: refreshing),
              bottom!,
            ],
          );
    if (this.side != null) {
      body = Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: MediaQuery(
              data: MediaQuery.of(context).copyWith(size: Size(contentWidth, size.height)),
              child: body,
            ),
          ),
          const VerticalDivider(width: 1, thickness: 1),
          SizedBox(
            width: sidePanelWidth,
            // The panel's content pads like a phone's column.
            child: MediaQuery(
              data: MediaQuery.of(context).copyWith(size: Size(sidePanelWidth, size.height)),
              child: SingleChildScrollView(
                padding: EdgeInsets.only(top: 8, bottom: 16 + MediaQuery.paddingOf(context).bottom),
                child: this.side,
              ),
            ),
          ),
        ],
      );
    }
    return Scaffold(appBar: appBar, body: body);
  }
}

/// Whether [title] keeps its size, or nearly (a little smaller is not seen), with "Twoje dane" in words beside it on a
/// bar of [width]. Both grow with the phone's text only as far as the bar lets them (1.34, as in [BarButton]).
bool _wordsFit(BuildContext context, String title, double width) {
  final scaler = MediaQuery.textScalerOf(context).clamp(maxScaleFactor: 1.34);
  final theme = Theme.of(context);
  final words = theme.appBarTheme.titleTextStyle ?? const TextStyle();
  final button = theme.textButtonTheme.style?.textStyle?.resolve({}) ?? const TextStyle();
  // The icon with its gap (30), the button's padding (24), the end of the bar and the title's sides.
  final taken = textWidth(context, 'Twoje dane', button, scaler: scaler) + 30 + 24 + 3 * gutter;
  return textWidth(context, title, words, scaler: scaler) * 0.85 + taken <= width;
}
