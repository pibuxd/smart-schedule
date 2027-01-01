import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/client.dart';
import '../../api/generated/exports.dart';
import '../../session/session.dart';
import '../../shared/dates.dart';

/// How often "Oddane zmiany", "Urlopy" and "Godziny" (and their badges on the tabs) look for new volunteers, requests
/// and reports while the app is open, like the website's header.
const managerRefresh = Duration(seconds: 60);

/// Given-away shifts of my locations with their volunteers; [ManagerOffersOut.waiting] is the badge.
final managerOffersProvider = FutureProvider.autoDispose.family<ManagerOffersOut, String>((ref, companyId) {
  final timer = Timer(managerRefresh, ref.invalidateSelf);
  ref.onDispose(timer.cancel);
  return ref.watch(apiProvider).marketplace.managerOffers(companyId: companyId);
});

/// Leaves of the people whose main location I manage: waiting, approved ahead, refused lately;
/// [ManagerLeavesOut.waiting] is the badge.
final managerLeavesProvider = FutureProvider.autoDispose.family<ManagerLeavesOut, String>((ref, companyId) {
  final timer = Timer(managerRefresh, ref.invalidateSelf);
  ref.onDispose(timer.cancel);
  return ref.watch(apiProvider).leave.managerLeaves(companyId: companyId);
});

/// Reports of other hours waiting for my decision and what was decided lately; [ManagerHoursChangesOut.waiting] is
/// the badge.
final managerHoursProvider = FutureProvider.autoDispose.family<ManagerHoursChangesOut, String>((ref, companyId) {
  final timer = Timer(managerRefresh, ref.invalidateSelf);
  ref.onDispose(timer.cancel);
  return ref.watch(apiProvider).worktime.managerHoursChanges(companyId: companyId);
});

/// The locations I manage (for "Lokal" in the pickers and the assistant).
final managerOverviewProvider = FutureProvider.autoDispose.family<ManagerOverviewOut, String>(
  (ref, companyId) => ref.watch(apiProvider).tenancy.managerOverview(companyId: companyId),
);

typedef ShiftsKey = ({String locationId, String? month});

/// Published shifts of a location: from about two weeks back on, or of one month ([ShiftsKey.month], "2026-11").
final handoverShiftsProvider = FutureProvider.autoDispose.family<List<ManagerShiftOut>, ShiftsKey>(
  (ref, key) => ref.watch(apiProvider).marketplace.handoverShifts(locationId: key.locationId, month: key.month),
);

/// Who could be put on one published shift, in the server's order (can come, wants it, name).
final handoverCandidatesProvider = FutureProvider.autoDispose.family<List<HandoverCandidateOut>, String>(
  (ref, assignmentId) => ref.watch(apiProvider).marketplace.handoverCandidates(assignmentId: assignmentId),
);

typedef ReportKey = ({String companyId, String month});

/// Hours of published shifts in a month, per person, with the pay.
final hoursReportProvider = FutureProvider.autoDispose.family<HoursReportOut, ReportKey>(
  (ref, key) => ref.watch(apiProvider).reports.hoursReport(companyId: key.companyId, month: key.month),
);

/// After the manager changed something (a handover, a swap, a leave, hours): everything that may show it. Through the app's
/// container, so it also works after the sheet that sent it has closed.
void refreshManager(ProviderContainer container) {
  container.invalidate(managerOffersProvider);
  container.invalidate(managerLeavesProvider);
  container.invalidate(managerHoursProvider);
  container.invalidate(handoverShiftsProvider);
  container.invalidate(handoverCandidatesProvider);
  container.invalidate(hoursReportProvider);
}

/// The company of the manager's screens, or null while it is not known (or the person does not manage it).
MyCompanyOut? managedCompany(Session session) => session is SessionReady && session.isManager ? session.company : null;

/// "pt 4 grudnia" (the website's `shortDay`).
String shortDay(String iso) {
  final day = parseDate(iso);
  return '${weekdayShort(day)} ${dayAndMonth(day)}';
}

/// "6:00–14:00"
String timeRange(String start, String end) => '${shortTime(start)}–${shortTime(end)}';

/// "1 zmiana", "3 zmiany", "5 zmian"
String shiftsWords(int n) {
  if (n == 1) return '1 zmiana';
  final last = n % 10;
  final teen = n % 100 >= 12 && n % 100 <= 14;
  return '$n ${last >= 2 && last <= 4 && !teen ? 'zmiany' : 'zmian'}';
}
