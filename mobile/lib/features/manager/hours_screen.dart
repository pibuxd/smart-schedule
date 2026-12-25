import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/session.dart';
import '../../shared/dates.dart';
import '../../shared/money.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import '../schedule/schedule_data.dart';
import 'manager_data.dart';
import 'website_screen.dart';
import 'worked_hours.dart';

const _small = TextStyle(fontSize: 14, color: AppColors.inkMuted);
const _warning = TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.preferNot);

/// 81.5 -> "81,5", 1.25 -> "1,25", 8 -> "8" (the website's `toLocaleString('pl-PL', { maximumFractionDigits: 2 })`).
String hoursNumber(num value) {
  final hundredths = (value * 100).round();
  final whole = (hundredths.abs() ~/ 100).toString();
  final rest = (hundredths.abs() % 100).toString().padLeft(2, '0').replaceFirst(RegExp(r'0+$'), '');
  final grouped = whole.length < 5 ? whole : whole.replaceAllMapped(RegExp(r'\B(?=(\d{3})+$)'), (_) => ' ');
  return '${hundredths < 0 ? '−' : ''}$grouped${rest.isEmpty ? '' : ',$rest'}';
}

/// "Godziny" (the website's `HoursScreen`): reports of other hours to decide, the manager's own change of hours, and
/// the hours of published shifts in a month per person, with the pay. The CSV for payroll stays on the website.
class HoursTab extends ConsumerStatefulWidget {
  const HoursTab({super.key});

  @override
  ConsumerState<HoursTab> createState() => _HoursTabState();
}

class _HoursTabState extends ConsumerState<HoursTab> {
  /// The month picked with the arrows; null = this month. The tab lives as long as the app, so on 1 December "this
  /// month" must not stay November.
  String? _picked;

  @override
  Widget build(BuildContext context) {
    const title = 'Godziny';
    final company = managedCompany(ref.watch(sessionProvider));
    if (company == null) return const TabScreen(title: title, manager: true, children: []);
    final thisMonth = monthOf(toIsoDate(ref.read(clockProvider)()));
    final month = _picked ?? thisMonth;
    void showMonth(String value) => setState(() => _picked = value == thisMonth ? null : value);
    final key = (companyId: company.id, month: month);
    final report = ref.watch(hoursReportProvider(key));
    final data = report.value;

    final Widget hours;
    if (data == null) {
      hours = report.hasError
          ? ErrorView(
              errorMessage(report.error, 'Nie udało się policzyć godzin. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(hoursReportProvider(key)),
            )
          : const LoadingView('Liczę godziny…');
    } else {
      hours = _HoursList(data: data, thisMonth: thisMonth, onShowMonth: showMonth);
    }

    return TabScreen(
      title: title,
      manager: true,
      onRefresh: () async {
        refreshManager(ProviderScope.containerOf(context, listen: false));
        await ref.read(managerHoursProvider(company.id).future);
      },
      children: [
        HoursReports(companyId: company.id, readOnly: company.readOnly),
        const SizedBox(height: 16),
        ChangeHours(companyId: company.id, readOnly: company.readOnly),
        const SizedBox(height: 24),
        Semantics(header: true, child: Text('Godziny w miesiącu', style: Theme.of(context).textTheme.titleMedium)),
        const SizedBox(height: 4),
        const Text(
          'Zmiany z opublikowanych grafików, z zatwierdzonymi nadgodzinami i krótszymi zmianami.',
          style: _small,
        ),
        const SizedBox(height: 8),
        MonthSwitch(month: month, onChange: showMonth),
        const SizedBox(height: 8),
        hours,
        const SizedBox(height: 24),
        const Text('Plik CSV do wypłat zapiszesz na stronie, w „Godzinach”.', style: _small),
        const SizedBox(height: 8),
        WebsiteButton(
          path: Uri(path: '/kierownik/godziny', queryParameters: {'firma': company.id, 'miesiac': month}).toString(),
          label: 'Otwórz „Godziny” na stronie',
        ),
      ],
    );
  }
}

/// The month's hours per person, as cards instead of the website's wide table.
class _HoursList extends StatelessWidget {
  const _HoursList({required this.data, required this.thisMonth, required this.onShowMonth});

  final HoursReportOut data;
  final String thisMonth;
  final ValueChanged<String> onShowMonth;

  @override
  Widget build(BuildContext context) {
    if (data.rows.isEmpty) {
      final latest = data.latestMonth != null && data.latestMonth != data.month ? data.latestMonth : null;
      return EmptyView(
        title: 'W tym miesiącu nie ma opublikowanych zmian',
        children: [
          const Text('Godziny pojawią się tutaj, gdy opublikujesz grafik na ten miesiąc.'),
          if (latest != null)
            OutlinedButton(
              // The words wrap on a phone: room above and below them.
              style: OutlinedButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10)),
              onPressed: () => onShowMonth(latest),
              child: Text('Pokaż godziny za ${monthInText(latest)}'),
            ),
        ],
      );
    }
    final names = {for (final l in data.locations) l.id: l.name};
    final many = data.locations.length > 1;
    // Only when someone worked other hours than the schedule says.
    final other = data.rows.any((row) => row.longer > 0 || row.shorter > 0);
    // Only once some shift of the month has a rate (positions in the location settings).
    final pay = data.pay != null;
    // The month has not ended: its pay also counts published shifts still ahead.
    final open = pay && data.month.compareTo(thisMonth) >= 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final row in data.rows) ...[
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
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Text(row.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                    ),
                    Text('${hoursNumber(row.total)} h', style: const TextStyle(fontWeight: FontWeight.w700)),
                  ],
                ),
                Text('${row.homeLocationName} · ${shiftsWords(row.shifts)}', style: _small),
                if (many)
                  Text(
                    [for (final h in row.byLocation) '${names[h.locationId] ?? ''}: ${hoursNumber(h.hours)} h']
                        .join(' · '),
                    style: _small,
                  ),
                if (other && (row.longer > 0 || row.shorter > 0))
                  Text(
                    [
                      if (row.longer > 0) 'nadgodziny +${hoursNumber(row.longer)} h',
                      if (row.shorter > 0) 'krócej −${hoursNumber(row.shorter)} h',
                    ].join(' · '),
                    style: const TextStyle(fontSize: 14),
                  ),
                if (row.elsewhere)
                  const Text(
                    'Pracuje też w lokalach, których nie prowadzisz, więc suma jest niepełna.',
                    style: _warning,
                  ),
                if (pay) ...[
                  const SizedBox(height: 4),
                  Text(
                    'Wypłata brutto: ${row.pay != null ? moneyText(row.pay!) : '–'}',
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  if (row.unpricedHours > 0) Text('${hoursNumber(row.unpricedHours)} h bez stawki', style: _warning),
                  if (row.elsewhere && row.pay != null) const Text('bez innych lokali', style: _warning),
                ],
              ],
            ),
          ),
          const SizedBox(height: 8),
        ],
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: AppColors.surface,
            borderRadius: BorderRadius.circular(AppRadius.md),
            border: Border.all(color: AppColors.ink, width: 2),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  const Expanded(
                    child: Text('Razem', style: TextStyle(fontWeight: FontWeight.w800)),
                  ),
                  Text('${hoursNumber(data.total)} h', style: const TextStyle(fontWeight: FontWeight.w800)),
                ],
              ),
              if (pay) ...[
                Text(
                  'Wypłata brutto: ${moneyText(data.pay ?? 0)}',
                  style: const TextStyle(fontWeight: FontWeight.w800),
                ),
                if ((data.supplementsPay ?? 0) > 0)
                  Text('w tym dodatki ${moneyText(data.supplementsPay ?? 0)}', style: const TextStyle(fontSize: 14)),
              ],
            ],
          ),
        ),
        if (open || other) ...[
          const SizedBox(height: 8),
          Text(
            [
              if (open)
                data.month == thisMonth
                    ? 'Miesiąc jeszcze trwa: wypłata liczy też zmiany, które dopiero będą.'
                    : 'Ten miesiąc jeszcze się nie zaczął: wypłata liczy zmiany, które dopiero będą.',
              if (other)
                'Nadgodziny to tu godziny ponad grafik, nie nadgodziny z Kodeksu pracy. Do wypłaty sprawdź normy czasu '
                    'pracy.',
            ].join(' '),
            style: _small,
          ),
        ],
        if (!pay) ...[
          const SizedBox(height: 8),
          const Text(
            'Wpisz stawki na stronie, w ustawieniach lokalu przy stanowiskach, a zobaczysz tu wypłaty.',
            style: _small,
          ),
        ],
      ],
    );
  }
}
