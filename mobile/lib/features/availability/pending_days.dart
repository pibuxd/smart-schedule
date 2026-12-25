import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/client.dart';
import '../../api/generated/exports.dart';
import '../../session/prefs.dart';
import 'marks.dart';

typedef CalendarOwner = ({String person, String company, String month});

/// The last unconfirmed choice per day. Disk writes and HTTP writes each keep their own order:
/// a slow request must never delay recording a newer tap on the phone.
class PendingDays {
  PendingDays(this.prefs, this.key, this.marks);

  final Prefs prefs;
  final String key;
  final Marks marks;
  Future<void> _disk = Future.value();
  Future<void> _network = Future.value();

  Future<void> _persist() {
    final value = marks.isEmpty
        ? null
        : jsonEncode([for (final item in marks.entries) toDayIn(item.key, item.value).toJson()]);
    final write = _disk.then((_) => prefs.persist(key, value));
    _disk = write.catchError((Object _) {});
    return write;
  }

  Future<void> discard(Marks changes) async {
    final removed = {
      for (final e in changes.entries)
        if (marks[e.key] == e.value) e.key: e.value,
    };
    for (final date in removed.keys) {
      marks.remove(date);
    }
    try {
      await _persist();
    } catch (_) {
      for (final entry in removed.entries) {
        marks.putIfAbsent(entry.key, () => entry.value);
      }
      rethrow;
    }
  }

  Future<void> save(Marks changes, Future<void> Function(Marks) send) {
    marks.addAll(changes);
    final persisted = _persist();
    final previous = _network;
    final result = () async {
      await persisted;
      await previous;
      final current = {
        for (final e in changes.entries)
          if (marks[e.key] == e.value) e.key: e.value,
      };
      if (current.isEmpty) return;
      await send(current);
      await discard(current);
    }();
    _network = result.catchError((Object _) {});
    return result;
  }
}

final pendingDaysProvider = FutureProvider.family<PendingDays, CalendarOwner>((ref, owner) async {
  final prefs = ref.watch(prefsProvider);
  final key = 'grafikomat.pending-days.${owner.person}.${owner.company}.${owner.month}';
  final stored = await prefs.readStored(key);
  var days = <AvailabilityDayOut>[];
  if (stored != null) {
    try {
      days = [for (final day in jsonDecode(stored) as List) AvailabilityDayOut.fromJson(day as Map<String, dynamic>)];
    } catch (_) {
      // Damaged, or written by another version of the app: trying again would never open the calendar.
      prefs.set(key, null);
    }
  }
  return PendingDays(prefs, key, marksFromServer(days));
});
