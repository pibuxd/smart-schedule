import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/client.dart';
import '../../api/generated/exports.dart';

/// How often the badge and the list look for new notifications while the app is open (push only wakes the phone;
/// the list also changes when a notification is read on another device).
const notificationsRefresh = Duration(seconds: 60);

/// My newest notifications in one company and how many I have not seen. Asked again every minute, when a push comes
/// in while the app is open, and on return to the app.
class Notifications extends AsyncNotifier<NotificationsOut> {
  Notifications(this.companyId);

  final String companyId;

  @override
  Future<NotificationsOut> build() async {
    final timer = Timer(notificationsRefresh, ref.invalidateSelf);
    ref.onDispose(timer.cancel);
    return ref.watch(apiProvider).notifications.myNotifications(companyId: companyId);
  }

  /// Take notifications off the list at once; the server confirms in the background.
  void drop(bool Function(NotificationOut notification) gone) {
    final data = state.value;
    if (data == null) return;
    final left = [
      for (final notification in data.notifications)
        if (!gone(notification)) notification,
    ];
    state = AsyncData(NotificationsOut(notifications: left, unread: left.where((n) => !n.read).length));
  }

  /// Marked as seen: the badge drops to zero now; the list keeps "Nowe" on what was new until the next refresh.
  void seen() {
    final data = state.value;
    if (data == null) return;
    state = AsyncData(NotificationsOut(notifications: data.notifications, unread: 0));
  }
}

final notificationsProvider = AsyncNotifierProvider.autoDispose.family<Notifications, NotificationsOut, String>(
  Notifications.new,
);

/// "dzisiaj, 14:05", "wczoraj, 9:30", "3.12, 18:00", in the phone's time.
String whenText(DateTime at, DateTime now) {
  final local = at.toLocal();
  final today = now.toLocal();
  final time = '${local.hour}:${local.minute.toString().padLeft(2, '0')}';
  final days = DateTime.utc(
    today.year,
    today.month,
    today.day,
  ).difference(DateTime.utc(local.year, local.month, local.day)).inDays;
  if (days == 0) return 'dzisiaj, $time';
  if (days == 1) return 'wczoraj, $time';
  return '${local.day}.${local.month.toString().padLeft(2, '0')}, $time';
}
