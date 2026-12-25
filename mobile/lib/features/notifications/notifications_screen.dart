import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../router.dart';
import '../../session/session.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import '../schedule/schedule_data.dart';
import 'notifications_data.dart';
import 'phone_push_switch.dart';

/// "Powiadomienia" (the website's `NotificationsScreen`): newest first, the switch for this phone on top. Opening
/// the tab marks them as seen; new ones stay highlighted until the next refresh. The manager has the same list on
/// their own tabs ([forManager], `/kierownik/powiadomienia`).
class NotificationsTab extends ConsumerWidget {
  const NotificationsTab({super.key, this.forManager = false});

  final bool forManager;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(sessionProvider);
    final company = session is SessionReady ? session.company : null;
    return TabScreen(
      title: 'Powiadomienia',
      manager: forManager,
      onRefresh: company == null ? null : () => ref.refresh(notificationsProvider(company.id).future),
      children: [
        if (company != null) ...[
          const PhonePushSwitch(),
          NotificationsList(key: ValueKey(company.id), companyId: company.id, forManager: forManager),
        ],
      ],
    );
  }
}

/// Where a notification's link goes.
({String to, String label})? notificationLink(NotificationOut notification) {
  final link = notification.link;
  if (link is! NotificationOutLinkKnown) return null;
  return switch (link.value) {
    NotificationOutLinkValue.schedule => (to: '/grafik', label: 'Zobacz „Mój grafik”'),
    NotificationOutLinkValue.availability => (
      // A request for availability opens "Kiedy mogę" on its month, not on today's.
      to: notification.month == null ? '/kiedy-moge' : '/kiedy-moge?miesiac=${notification.month}',
      label: 'Zaznacz, kiedy możesz',
    ),
    NotificationOutLinkValue.offers => (to: '/kierownik/oddane-zmiany', label: 'Otwórz „Oddane zmiany”'),
    NotificationOutLinkValue.hours => (to: '/kierownik/godziny', label: 'Otwórz „Godziny”'),
    NotificationOutLinkValue.none => null,
  };
}

class NotificationsList extends ConsumerStatefulWidget {
  const NotificationsList({super.key, required this.companyId, this.forManager = false});

  final String companyId;
  final bool forManager;

  @override
  ConsumerState<NotificationsList> createState() => _NotificationsListState();
}

class _NotificationsListState extends ConsumerState<NotificationsList> {
  /// The unseen notifications already sent to the server as seen (once per set, like the website).
  String? _marked;
  String? _error;
  bool _dismissingAll = false;
  bool _markingAll = false;

  AsyncNotifierProvider<Notifications, NotificationsOut> get _provider => notificationsProvider(widget.companyId);

  /// Seen only when the person looks: this tab is the one on screen (the others stay alive in the background) and
  /// the app is open.
  void _markSeen(List<String> unseen) {
    final key = unseen.join(',');
    if (unseen.isEmpty || key == _marked) return;
    _marked = key;
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      // Unknown (the first moments of the app): counts as open.
      final state = WidgetsBinding.instance.lifecycleState;
      if (!mounted || (state != null && state != AppLifecycleState.resumed)) {
        _marked = null;
        return;
      }
      try {
        await ref
            .read(apiProvider)
            .notifications
            .markNotificationsRead(
              body: MarkReadIn(companyId: widget.companyId, ids: unseen),
            );
        if (mounted) ref.read(_provider.notifier).seen(unseen);
      } catch (_) {
        // Tried again with the next refresh.
        if (_marked == key) _marked = null;
      }
    });
  }

  Future<void> _markAllRead() async {
    setState(() {
      _error = null;
      _markingAll = true;
    });
    try {
      await ref.read(apiProvider).notifications.markNotificationsRead(body: MarkReadIn(companyId: widget.companyId));
      if (mounted) ref.invalidate(_provider);
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(error, networkProblem));
    } finally {
      if (mounted) setState(() => _markingAll = false);
    }
  }

  Future<void> _dismiss(NotificationOut notification) async {
    setState(() => _error = null);
    ref.read(_provider.notifier).drop((n) => n.id == notification.id);
    try {
      await ref.read(apiProvider).notifications.dismissNotification(notificationId: notification.id);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = errorMessage(error, networkProblem));
      ref.invalidate(_provider);
    }
  }

  Future<void> _dismissAll() async {
    setState(() {
      _error = null;
      _dismissingAll = true;
    });
    try {
      await ref.read(apiProvider).notifications.dismissAllNotifications(companyId: widget.companyId);
      if (mounted) ref.read(_provider.notifier).clearAll();
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = errorMessage(error, networkProblem));
      ref.invalidate(_provider);
    } finally {
      if (mounted) setState(() => _dismissingAll = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final notifications = ref.watch(_provider);
    final data = notifications.value;
    if (data == null) {
      if (notifications.hasError) {
        return ErrorView(
          errorMessage(
            notifications.error,
            'Nie udało się wczytać powiadomień. Sprawdź internet i spróbuj jeszcze raz.',
          ),
          onRetry: () => ref.invalidate(_provider),
        );
      }
      return const LoadingView('Wczytuję powiadomienia…');
    }
    if (TickerMode.valuesOf(context).enabled) {
      _markSeen([
        for (final notification in data.notifications)
          if (!notification.read) notification.id,
      ]);
    }
    if (data.notifications.isEmpty) {
      return EmptyView(
        title: 'Nie masz powiadomień',
        children: [
          Text(
            widget.forManager
                ? 'Damy Ci tu znać, gdy ktoś odda zmianę albo zgłosi się, żeby ją wziąć.'
                : 'Damy Ci tu znać, gdy kierownik poprosi o dyspozycje, pokaże nowy grafik albo ktoś odda zmianę, '
                      'którą możesz wziąć.',
            style: const TextStyle(color: AppColors.inkMuted),
          ),
        ],
      );
    }
    final now = ref.read(clockProvider)();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_error != null) ...[InlineError(_error!), const SizedBox(height: 8)],
        if (data.unread > 0)
          Align(
            alignment: Alignment.centerRight,
            child: TextButton(
              onPressed: _markingAll ? null : _markAllRead,
              child: const Text('Oznacz wszystkie jako przeczytane'),
            ),
          ),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton(
            onPressed: _dismissingAll ? null : _dismissAll,
            style: TextButton.styleFrom(
              foregroundColor: AppColors.inkMuted,
              textStyle: const TextStyle(fontFamily: appFont, fontSize: 16, fontWeight: FontWeight.w600),
            ),
            child: const Text('Usuń wszystkie'),
          ),
        ),
        const SizedBox(height: 4),
        for (final notification in data.notifications) ...[
          _NotificationCard(
            key: ValueKey(notification.id),
            notification: notification,
            now: now,
            onDismiss: () => unawaited(_dismiss(notification)),
          ),
          const SizedBox(height: 12),
        ],
      ],
    );
  }
}

class _NotificationCard extends StatelessWidget {
  const _NotificationCard({super.key, required this.notification, required this.now, required this.onDismiss});

  final NotificationOut notification;
  final DateTime now;
  final VoidCallback onDismiss;

  @override
  Widget build(BuildContext context) {
    final link = notificationLink(notification);
    final fresh = !notification.read;
    return Container(
      padding: EdgeInsets.fromLTRB(fresh ? 12 : 16, 8, 4, link == null ? 12 : 4),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.lg),
        border: fresh
            ? const Border(
                left: BorderSide(color: AppColors.accent, width: 8),
                top: BorderSide(color: AppColors.accent),
                right: BorderSide(color: AppColors.accent),
                bottom: BorderSide(color: AppColors.accent),
              )
            : Border.all(color: AppColors.line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Wrap(
                        spacing: 12,
                        children: [
                          Text(
                            whenText(notification.createdAt, now),
                            style: const TextStyle(fontSize: 14, color: AppColors.inkMuted),
                          ),
                          if (fresh)
                            const Text(
                              'Nowe',
                              style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.accent),
                            ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text(notification.text),
                    ],
                  ),
                ),
              ),
              IconButton(
                tooltip: 'Usuń powiadomienie',
                onPressed: onDismiss,
                color: AppColors.inkMuted,
                icon: const Icon(Icons.close),
              ),
            ],
          ),
          if (link != null)
            TextButton(
              onPressed: () => openLink(GoRouter.of(context), link.to),
              style: TextButton.styleFrom(padding: EdgeInsets.zero, alignment: Alignment.centerLeft),
              child: Text(link.label),
            ),
        ],
      ),
    );
  }
}
