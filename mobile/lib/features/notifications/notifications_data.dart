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
  final _seenHere = <String>{};

  @override
  Future<NotificationsOut> build() async {
    final timer = Timer(notificationsRefresh, ref.invalidateSelf);
    ref.onDispose(timer.cancel);
    final result = await ref.watch(apiProvider).notifications.myNotifications(companyId: companyId);
    _seenHere.clear();
    return result;
  }

  /// Take notifications off the list at once; the server confirms in the background.
  void drop(bool Function(NotificationOut notification) gone) {
    final data = state.value;
    if (data == null) return;
    final left = [
      for (final notification in data.notifications)
        if (!gone(notification)) notification,
    ];
    final removedUnread = data.notifications.where((n) => gone(n) && !n.read && !_seenHere.contains(n.id)).length;
    state = AsyncData(
      NotificationsOut(notifications: left, unread: (data.unread - removedUnread).clamp(0, data.unread)),
    );
  }

  void clearAll() {
    _seenHere.clear();
    state = AsyncData(NotificationsOut(notifications: [], unread: 0));
  }

  /// Keep highlighting newly seen cards until refresh. Unread items on older pages still count.
  void seen(List<String> ids) {
    final data = state.value;
    if (data == null) return;
    final count = data.notifications.where((n) => !n.read && ids.contains(n.id) && _seenHere.add(n.id)).length;
    state = AsyncData(
      NotificationsOut(notifications: data.notifications, unread: (data.unread - count).clamp(0, data.unread)),
    );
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
