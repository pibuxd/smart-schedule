import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../ui/fold.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import 'manager_data.dart';

const _small = TextStyle(fontSize: 14, color: AppColors.inkMuted);

/// What "Urlopy" says under its title, which depends on how many of my locations approve leaves by themselves.
String leavesIntro(List<AutoLeaveLocationOut> locations) {
  final automatic = locations.where((location) => location.leaveWithoutApproval).length;
  if (automatic == 0) return 'Gdy pracownik poprosi o urlop, decydujesz tutaj.';
  if (automatic == locations.length) return 'Urlopy zatwierdzają się automatycznie. Zgodę możesz tu cofnąć.';
  return 'W części lokali urlopy zatwierdzają się automatycznie. O pozostałych decydujesz tutaj.';
}

String _summary(List<AutoLeaveLocationOut> locations) {
  final on = locations.where((location) => location.leaveWithoutApproval).length;
  if (on == 0) return 'wyłączone';
  return on == locations.length ? 'włączone' : 'włączone w $on z ${locations.length} lokali';
}

/// "Automatyczne zatwierdzanie" at the end of "Urlopy" (the website's `AutomaticLeaves`): in which of my locations a
/// leave waits for nobody. Each location has its own switch, saved at once.
class AutomaticLeaves extends StatelessWidget {
  const AutomaticLeaves({super.key, required this.companyId, required this.locations, required this.readOnly});

  final String companyId;
  final List<AutoLeaveLocationOut> locations;
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    if (locations.isEmpty) return const SizedBox.shrink();
    final several = locations.length > 1;
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: Fold(
        title: 'Automatyczne zatwierdzanie',
        status: TextSpan(text: _summary(locations)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Urlop zatwierdza się od razu, gdy pracownik o niego poprosi. Dostaniesz powiadomienie i możesz cofnąć '
              'zgodę.',
            ),
            for (final location in locations) ...[
              const SizedBox(height: 8),
              _Switch(
                key: ValueKey(location.id),
                companyId: companyId,
                location: location,
                label: several ? location.name : 'Zatwierdzaj urlopy automatycznie',
                readOnly: readOnly,
              ),
            ],
            const SizedBox(height: 12),
            const Text('Także po włączeniu decydujesz o prośbach:', style: _small),
            for (final which in const [
              'wysłanych wcześniej,',
              'na dni, w które ta osoba ma już zmianę w grafiku,',
              'na dni, na które wcześniej nie było zgody.',
            ])
              Padding(
                padding: const EdgeInsets.only(left: 8),
                child: Text('•  $which', style: _small),
              ),
            const SizedBox(height: 4),
            Text(
              'Nie ma limitu osób na urlopie tego samego dnia.${several ? ' Liczy się główny lokal pracownika.' : ''}',
              style: _small,
            ),
          ],
        ),
      ),
    );
  }
}

class _Switch extends ConsumerStatefulWidget {
  const _Switch({
    super.key,
    required this.companyId,
    required this.location,
    required this.label,
    required this.readOnly,
  });

  final String companyId;
  final AutoLeaveLocationOut location;
  final String label;
  final bool readOnly;

  @override
  ConsumerState<_Switch> createState() => _SwitchState();
}

class _SwitchState extends ConsumerState<_Switch> {
  /// What was just picked, until the list is read again, so the switch does not jump back for a moment.
  bool? _picked;
  Object? _error;

  Future<void> _turn(bool on) async {
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      _picked = on;
      _error = null;
    });
    try {
      await ref
          .read(apiProvider)
          .tenancy
          .updateLocation(
            locationId: widget.location.id,
            body: LocationUpdateIn(leaveWithoutApproval: on),
          );
      refreshManager(container);
      if (mounted) await ref.read(managerLeavesProvider(widget.companyId).future);
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _picked = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Its own Material, so the tap's ripple shows on the card.
        Material(
          color: AppColors.surface,
          shape: RoundedRectangleBorder(
            side: const BorderSide(color: AppColors.line),
            borderRadius: BorderRadius.circular(AppRadius.lg),
          ),
          clipBehavior: Clip.antiAlias,
          child: SwitchListTile.adaptive(
            title: Text(widget.label, style: const TextStyle(fontWeight: FontWeight.w600)),
            value: _picked ?? widget.location.leaveWithoutApproval,
            onChanged: widget.readOnly || _picked != null ? null : _turn,
            activeTrackColor: AppColors.accent,
            contentPadding: const EdgeInsets.symmetric(horizontal: 16),
          ),
        ),
        if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
      ],
    );
  }
}
