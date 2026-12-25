import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/beside_button.dart';
import '../../ui/fold.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../schedule/schedule_data.dart';
import 'manager_data.dart';

const _small = TextStyle(fontSize: 14, color: AppColors.inkMuted);
const _problem = TextStyle(fontSize: 14, color: AppColors.cannot);

const notPinned = 'Zmiana wbrew zasadom nie będzie przypięta. Ponowne układanie grafiku może ją zmienić.';

/// The shift the manager changes: a row of "Zmień obsadę sam" or the shift of an offer.
class ShiftTarget {
  const ShiftTarget({
    required this.id,
    required this.shift,
    required this.employeeName,
    required this.started,
    this.offerId,
  });

  ShiftTarget.of(ManagerShiftOut row)
    : this(id: row.id, shift: row.shift, employeeName: row.employeeName, started: row.started, offerId: row.offerId);

  /// The published assignment.
  final String id;
  final OfferShiftOut shift;
  final String employeeName;
  final bool started;
  final String? offerId;
}

/// "Sprzedawca, ranna, Rynek"
String shiftLine(OfferShiftOut shift) =>
    '${shift.positionName}${shift.shiftTypeName.isEmpty ? '' : ', ${shift.shiftTypeName.toLowerCase()}'}, '
    '${shift.locationName}';

/// Days that have shifts, and the one to open first: today, or the nearest day after it (else the last one).
({List<String> days, String first}) daysOf(Iterable<ManagerShiftOut> shifts, String today) {
  final days = {for (final s in shifts) s.shift.date}.toList()..sort();
  final first = days.where((d) => d.compareTo(today) >= 0).firstOrNull ?? days.lastOrNull ?? '';
  return (days: days, first: first);
}

/// A field to choose one of a few values ("Lokal", "Dzień"), like the website's `SelectField`.
class ChoiceField extends StatelessWidget {
  const ChoiceField({
    super.key,
    required this.label,
    required this.value,
    required this.options,
    required this.onChanged,
  });

  final String label;
  final String value;
  final List<({String value, String text})> options;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    return DropdownButtonFormField<String>(
      key: ValueKey('$label:$value'),
      initialValue: value,
      isExpanded: true,
      decoration: InputDecoration(labelText: label),
      items: [
        for (final option in options)
          DropdownMenuItem(
            value: option.value,
            child: Text(option.text, overflow: TextOverflow.ellipsis),
          ),
      ],
      onChanged: (chosen) {
        if (chosen != null) onChanged(chosen);
      },
    );
  }
}

/// A small label next to a name ("chce wziąć", the person's home location).
class Tag extends StatelessWidget {
  const Tag(this.text, {super.key, this.accent = false});

  final String text;
  final bool accent;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: accent ? AppColors.accentSoft : AppColors.paper,
        borderRadius: BorderRadius.circular(99),
        border: Border.all(color: accent ? AppColors.accent : AppColors.line),
      ),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 13,
          fontWeight: FontWeight.w600,
          color: accent ? AppColors.accent : AppColors.inkMuted,
        ),
      ),
    );
  }
}

/// The location to work on: a choice when the manager has several, the only one otherwise. [builder] gets its id.
class LocationChoice extends ConsumerStatefulWidget {
  const LocationChoice({super.key, required this.companyId, required this.builder});

  final String companyId;
  final Widget Function(String locationId) builder;

  @override
  ConsumerState<LocationChoice> createState() => _LocationChoiceState();
}

class _LocationChoiceState extends ConsumerState<LocationChoice> {
  String? _chosen;

  @override
  Widget build(BuildContext context) {
    final overview = ref.watch(managerOverviewProvider(widget.companyId));
    final locations = overview.value?.locations;
    if (locations == null) {
      return overview.hasError
          ? ErrorView(
              errorMessage(overview.error, 'Nie udało się wczytać lokali. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(managerOverviewProvider(widget.companyId)),
            )
          : const LoadingView('Wczytuję lokale…');
    }
    if (locations.isEmpty) return const Text('Nie masz jeszcze żadnego lokalu.', style: _small);
    final locationId = locations.any((l) => l.id == _chosen) ? _chosen! : locations.first.id;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (locations.length > 1) ...[
          ChoiceField(
            label: 'Lokal',
            value: locationId,
            options: [for (final l in locations) (value: l.id, text: l.name)],
            onChanged: (id) => setState(() => _chosen = id),
          ),
          const SizedBox(height: 12),
        ],
        KeyedSubtree(key: ValueKey(locationId), child: widget.builder(locationId)),
      ],
    );
  }
}

/// "Zmień obsadę sam": the manager picks a published shift of a location and changes who works it, without anyone's
/// "Weź zmianę". Also for shifts that have already passed, so the hours say who really worked.
class ChangeStaffing extends StatelessWidget {
  const ChangeStaffing({super.key, required this.companyId, required this.readOnly});

  final String companyId;
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(header: true, child: Text('Zmień obsadę sam', style: Theme.of(context).textTheme.titleMedium)),
        const SizedBox(height: 4),
        const Text('Wpisz inną osobę albo zamień dwie osoby w opublikowanym grafiku. Także po fakcie.', style: _small),
        const SizedBox(height: 12),
        LocationChoice(
          companyId: companyId,
          builder: (locationId) => _LocationShifts(locationId: locationId, readOnly: readOnly),
        ),
      ],
    );
  }
}

class _LocationShifts extends ConsumerStatefulWidget {
  const _LocationShifts({required this.locationId, required this.readOnly});

  final String locationId;
  final bool readOnly;

  @override
  ConsumerState<_LocationShifts> createState() => _LocationShiftsState();
}

class _LocationShiftsState extends ConsumerState<_LocationShifts> {
  String? _day;

  @override
  Widget build(BuildContext context) {
    final key = (locationId: widget.locationId, month: null);
    final shifts = ref.watch(handoverShiftsProvider(key));
    final rows = shifts.value;
    if (rows == null) {
      return shifts.hasError
          ? ErrorView(
              errorMessage(shifts.error, 'Nie udało się wczytać zmian. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(handoverShiftsProvider(key)),
            )
          : const LoadingView('Wczytuję zmiany…');
    }
    final (:days, :first) = daysOf(rows, toIsoDate(ref.read(clockProvider)()));
    if (days.isEmpty) return const Text('Ten lokal nie ma opublikowanego grafiku.', style: _small);
    final shown = days.contains(_day) ? _day! : first;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ChoiceField(
          label: 'Dzień',
          value: shown,
          options: [for (final d in days) (value: d, text: shortDay(d))],
          onChanged: (day) => setState(() => _day = day),
        ),
        const SizedBox(height: 12),
        for (final s in rows.where((s) => s.shift.date == shown)) ...[
          _ShiftRow(row: s, readOnly: widget.readOnly),
          const SizedBox(height: 8),
        ],
      ],
    );
  }
}

class _ShiftRow extends StatelessWidget {
  const _ShiftRow({required this.row, required this.readOnly});

  final ManagerShiftOut row;
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    final who = row.employeeName.isEmpty ? 'Bez obsady' : row.employeeName;
    final hours = timeRange(row.shift.startTime, row.shift.endTime);
    return Container(
      padding: const EdgeInsets.fromLTRB(12, 8, 8, 8),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.line),
      ),
      child: BesideButton(
        room: 230,
        gap: 8,
        button: OutlinedButton(
          onPressed: readOnly ? null : () => showShiftChangeSheet(context, ShiftTarget.of(row)),
          child: Semantics(
            label: 'Zmień: ${row.employeeName.isEmpty ? 'bez obsady' : row.employeeName}, $hours',
            excludeSemantics: true,
            child: const Text('Zmień'),
          ),
        ),
        // Read as one: a line shorter than the name would otherwise be read before it.
        child: MergeSemantics(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(who, style: const TextStyle(fontWeight: FontWeight.w700)),
              Text('$hours, ${row.shift.positionName}${row.offerId != null ? ' · oddawana' : ''}', style: _small),
            ],
          ),
        ),
      ),
    );
  }
}

/// One published shift: put another person on it, swap it with another shift, or look for volunteers.
Future<void> showShiftChangeSheet(BuildContext context, ShiftTarget target) {
  final shift = target.shift;
  return showAppSheet<void>(
    context,
    title: 'Zmień osobę',
    description:
        '${shortDay(shift.date)}, ${timeRange(shift.startTime, shift.endTime)}, ${shift.positionName}. Teraz: '
        '${target.employeeName.isEmpty ? 'bez obsady' : target.employeeName}.',
    builder: (context) => _ShiftChange(target: target),
  );
}

class _ShiftChange extends StatefulWidget {
  const _ShiftChange({required this.target});

  final ShiftTarget target;

  @override
  State<_ShiftChange> createState() => _ShiftChangeState();
}

class _ShiftChangeState extends State<_ShiftChange> {
  bool _swapping = false;

  @override
  Widget build(BuildContext context) {
    return _swapping
        ? _SwapPicker(target: widget.target, onBack: () => setState(() => _swapping = false))
        : _PersonPicker(target: widget.target, onSwap: () => setState(() => _swapping = true));
  }
}

/// Runs a change of the published schedule from a sheet: busy while it goes, the lists asked again and the sheet
/// closed after it, the error kept on the sheet.
mixin _SheetChange<T extends ConsumerStatefulWidget> on ConsumerState<T> {
  bool busy = false;
  Object? error;

  Future<void> change(Future<void> Function() call) async {
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await call();
      refreshManager(container);
      if (mounted) closeSheet(context);
    } catch (failure) {
      if (mounted) setState(() => error = failure);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }
}

class _PersonPicker extends ConsumerStatefulWidget {
  const _PersonPicker({required this.target, required this.onSwap});

  final ShiftTarget target;
  final VoidCallback onSwap;

  @override
  ConsumerState<_PersonPicker> createState() => _PersonPickerState();
}

class _PersonPickerState extends ConsumerState<_PersonPicker> with _SheetChange {
  @override
  Widget build(BuildContext context) {
    final target = widget.target;
    final api = ref.read(apiProvider);
    final candidates = ref.watch(handoverCandidatesProvider(target.id));
    final all = candidates.value ?? const <HandoverCandidateOut>[];
    final canOffer = target.employeeName.isNotEmpty && !target.started && target.offerId == null;
    void put(HandoverCandidateOut c) => change(
      () => api.marketplace.reassignShift(
        assignmentId: target.id,
        body: ReassignIn(employeeId: c.employeeId, force: c.problems.isNotEmpty),
      ),
    );

    final Widget list;
    if (candidates.value == null) {
      list = candidates.hasError
          ? ErrorView(
              errorMessage(candidates.error, 'Nie udało się sprawdzić osób. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(handoverCandidatesProvider(target.id)),
            )
          : const LoadingView('Sprawdzam, kto może przyjść…');
    } else if (all.isEmpty) {
      list = const Text('Nie ma innej osoby, którą można tu wpisać.', style: _small);
    } else {
      // The server's order (can come, wants it, name) holds inside each group.
      final here = all.where((c) => c.here).toList();
      final away = all.where((c) => !c.here).toList();
      final wantingAway = away.where((c) => c.wants).length;
      final freeAway = away.where((c) => c.problems.isEmpty).length;
      list = Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (here.isNotEmpty)
            _CandidateList(candidates: here, busy: busy, onPut: put)
          else
            const Text('Z tego lokalu nie ma kogo tu wpisać.', style: _small),
          if (away.isNotEmpty) ...[
            const SizedBox(height: 12),
            // People who do not work in the shift's location: folded, so the location's own people come first. Open
            // at once when there is nobody else to pick.
            Fold(
              title: 'Z innych lokali (${away.length})',
              initiallyOpen: here.isEmpty,
              status: TextSpan(
                children: [
                  if (wantingAway > 0)
                    WidgetSpan(
                      alignment: PlaceholderAlignment.middle,
                      child: Padding(
                        padding: const EdgeInsets.only(right: 6),
                        child: Tag('chce wziąć: $wantingAway', accent: true),
                      ),
                    ),
                  if (freeAway > 0)
                    WidgetSpan(alignment: PlaceholderAlignment.middle, child: Tag('mogą przyjść: $freeAway')),
                ],
              ),
              child: _CandidateList(candidates: away, busy: busy, onPut: put),
            ),
          ],
        ],
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        list,
        if (all.any((c) => c.problems.isNotEmpty)) ...[
          const SizedBox(height: 12),
          const Text(notPinned, style: _small),
        ],
        if (error != null) ...[const SizedBox(height: 12), InlineError(errorMessage(error, networkProblem))],
        const SizedBox(height: 16),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            if (target.employeeName.isNotEmpty)
              OutlinedButton(onPressed: busy ? null : widget.onSwap, child: const Text('Zamień z inną zmianą')),
            if (canOffer)
              OutlinedButton(
                onPressed: busy
                    ? null
                    : () => change(() => api.marketplace.offerShiftForEmployee(assignmentId: target.id)),
                child: const Text('Poszukaj chętnych'),
              ),
          ],
        ),
      ],
    );
  }
}

class _CandidateList extends StatelessWidget {
  const _CandidateList({required this.candidates, required this.busy, required this.onPut});

  final List<HandoverCandidateOut> candidates;
  final bool busy;
  final void Function(HandoverCandidateOut candidate) onPut;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final c in candidates) ...[
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: AppColors.surface,
              borderRadius: BorderRadius.circular(AppRadius.md),
              border: Border.all(color: AppColors.line),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Text(c.name, style: const TextStyle(fontWeight: FontWeight.w600)),
                    if (c.wants) const Tag('chce wziąć', accent: true),
                    if (!c.here) Tag(c.homeLocationName),
                  ],
                ),
                for (final problem in c.problems) Text(problem, style: _problem),
                const SizedBox(height: 8),
                FilledButton(
                  style: c.problems.isEmpty
                      ? null
                      : FilledButton.styleFrom(backgroundColor: AppColors.cannot, foregroundColor: AppColors.accentInk),
                  onPressed: busy ? null : () => onPut(c),
                  child: Text('${c.problems.isEmpty ? 'Wpisz' : 'Wpisz mimo to'}: ${c.name}'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),
        ],
      ],
    );
  }
}

class _SwapPicker extends ConsumerStatefulWidget {
  const _SwapPicker({required this.target, required this.onBack});

  final ShiftTarget target;
  final VoidCallback onBack;

  @override
  ConsumerState<_SwapPicker> createState() => _SwapPickerState();
}

class _SwapPickerState extends ConsumerState<_SwapPicker> with _SheetChange {
  String? _day;
  ManagerShiftOut? _other;
  List<String>? _problems;
  Object? _checkError;

  Future<void> _pick(ManagerShiftOut other) async {
    setState(() {
      _other = other;
      _problems = null;
      _checkError = null;
      error = null;
    });
    try {
      final check = await ref
          .read(apiProvider)
          .marketplace
          .checkShiftSwap(
            body: SwapIn(firstId: widget.target.id, secondId: other.id),
          );
      if (mounted && _other == other) setState(() => _problems = check.problems);
    } catch (failure) {
      if (mounted && _other == other) setState(() => _checkError = failure);
    }
  }

  @override
  Widget build(BuildContext context) {
    final target = widget.target;
    final key = (locationId: target.shift.locationId, month: null);
    final shifts = ref.watch(handoverShiftsProvider(key));
    final all = shifts.value;
    final back = Align(
      alignment: Alignment.centerLeft,
      child: TextButton(onPressed: widget.onBack, child: const Text('Wróć do wyboru osoby')),
    );
    if (all == null) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (shifts.hasError)
            ErrorView(
              errorMessage(shifts.error, 'Nie udało się wczytać zmian. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(handoverShiftsProvider(key)),
            )
          else
            const LoadingView('Wczytuję zmiany…'),
          back,
        ],
      );
    }
    final mine = all.where((s) => s.id == target.id).firstOrNull;
    // Only shifts of the same published schedule, held by someone else.
    final rows = all
        .where(
          (s) =>
              s.id != target.id &&
              s.employeeId != null &&
              s.employeeId != mine?.employeeId &&
              s.versionId == mine?.versionId,
        )
        .toList();
    final (:days, first: _) = daysOf(rows, target.shift.date);
    final shown = days.contains(_day)
        ? _day!
        : (days.contains(target.shift.date) ? target.shift.date : days.firstOrNull);
    final other = _other;
    final problems = _problems;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(header: true, child: Text('Zamień z inną zmianą', style: Theme.of(context).textTheme.titleMedium)),
        const SizedBox(height: 12),
        if (shown == null)
          const Text('W tym grafiku nie ma zmiany innej osoby do zamiany.', style: _small)
        else ...[
          ChoiceField(
            label: 'Dzień drugiej zmiany',
            value: shown,
            options: [for (final d in days) (value: d, text: shortDay(d))],
            onChanged: (day) => setState(() => _day = day),
          ),
          const SizedBox(height: 12),
          for (final s in rows.where((s) => s.shift.date == shown)) ...[
            OutlinedButton(
              style: OutlinedButton.styleFrom(
                backgroundColor: other?.id == s.id ? AppColors.accentSoft : null,
                alignment: Alignment.centerLeft,
              ),
              onPressed: () => _pick(s),
              child: Semantics(
                selected: other?.id == s.id,
                child: Text(
                  '${s.employeeName}, ${timeRange(s.shift.startTime, s.shift.endTime)}, ${s.shift.positionName}',
                ),
              ),
            ),
            const SizedBox(height: 8),
          ],
        ],
        if (other != null) ...[
          const SizedBox(height: 4),
          Semantics(
            liveRegion: true,
            child: Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(AppRadius.md),
                border: Border.all(color: AppColors.line),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    '${target.employeeName} ↔ ${other.employeeName}',
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  Text(
                    '${target.employeeName}: ${shortDay(other.shift.date)}, '
                    '${timeRange(other.shift.startTime, other.shift.endTime)}. ${other.employeeName}: '
                    '${shortDay(target.shift.date)}, ${timeRange(target.shift.startTime, target.shift.endTime)}.',
                    style: _small,
                  ),
                  if (problems == null && _checkError == null) const Text('Sprawdzam zamianę…', style: _small),
                  for (final problem in problems ?? const <String>[]) Text(problem, style: _problem),
                  if (problems != null && problems.isNotEmpty) const Text(notPinned, style: _small),
                  if (problems != null) ...[
                    const SizedBox(height: 8),
                    FilledButton(
                      style: problems.isEmpty
                          ? null
                          : FilledButton.styleFrom(
                              backgroundColor: AppColors.cannot,
                              foregroundColor: AppColors.accentInk,
                            ),
                      onPressed: busy
                          ? null
                          : () => change(
                              () => ref
                                  .read(apiProvider)
                                  .marketplace
                                  .swapShifts(
                                    body: SwapIn(firstId: target.id, secondId: other.id, force: problems.isNotEmpty),
                                  ),
                            ),
                      child: Text(problems.isEmpty ? 'Zamień' : 'Zamień mimo to'),
                    ),
                  ],
                  if ((_checkError ?? error) != null) ...[
                    const SizedBox(height: 8),
                    InlineError(errorMessage(_checkError ?? error, networkProblem)),
                  ],
                ],
              ),
            ),
          ),
        ],
        const SizedBox(height: 8),
        back,
      ],
    );
  }
}
