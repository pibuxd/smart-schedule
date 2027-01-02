import 'package:material_ui/material_ui.dart';

import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import 'marks.dart';
import 'state_look.dart';

/// Where the strip with "Nie mogę / Mogę / Chętnie / Godziny" goes: at the bottom of the screen while the calendar
/// scrolls; beside the column on a wide screen (it would cover the last weeks there); in the list right above the
/// calendar on a phone on its side, where a fixed strip would leave no room for the calendar.
enum BarPlace {
  bottom,
  side,
  inline;

  static BarPlace of(BuildContext context) => hasRoomBeside(context)
      ? side
      : isLowScreen(context)
      ? inline
      : bottom;
}

/// The strip of "Kiedy mogę" that stays on the screen (the website's `AvailabilityBar`): answers to what was just tapped,
/// the brush and the one thing the manager waits for. What a finger marks and what came of it are always in sight.
class AvailabilityBar extends StatelessWidget {
  const AvailabilityBar({super.key, required this.place, required this.children});

  final BarPlace place;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final compact = _compact(context, place);
    final size = MediaQuery.sizeOf(context);
    final content = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      spacing: compact ? 6 : 8,
      children: children,
    );
    if (place == BarPlace.inline) return content;
    if (place == BarPlace.side) {
      return Padding(
        padding: const EdgeInsets.symmetric(horizontal: gutter, vertical: 8),
        child: content,
      );
    }
    return Container(
      decoration: const BoxDecoration(
        color: AppColors.paper,
        border: Border(top: BorderSide(color: AppColors.line)),
      ),
      // With large text on a small phone it scrolls by itself instead of taking the calendar away.
      constraints: BoxConstraints(maxHeight: size.height * 0.55),
      child: SingleChildScrollView(
        // Above the system's gesture bar where no tab bar takes it (a tablet: the tabs are at the left edge).
        padding: columnPadding(
          context,
          top: compact ? 6 : 8,
          bottom: (compact ? 6 : 10) + MediaQuery.paddingOf(context).bottom,
        ),
        child: content,
      ),
    );
  }
}

/// A short phone screen keeps more of the calendar in sight.
bool _compact(BuildContext context, BarPlace place) =>
    MediaQuery.sizeOf(context).height < 800 && place != BarPlace.side;

/// What a tap or a stroke marks: the website's `BrushPicker`. The line above says what to do now ("w bok", because a
/// finger that goes up or down scrolls); a short screen shows it only with hours, which are not written anywhere else,
/// and gets lower buttons.
class BrushPicker extends StatelessWidget {
  const BrushPicker({super.key, required this.place, required this.mark, required this.onState, required this.onHours});

  final BarPlace place;

  /// What the brush marks now.
  final Mark mark;
  final ValueChanged<AvailabilityState> onState;
  final VoidCallback onHours;

  @override
  Widget build(BuildContext context) {
    final compact = _compact(context, place);
    final hours = cellHours(mark);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      spacing: 6,
      children: [
        if (hours != null || !compact)
          Text(
            hours == null
                ? 'Wybierz i stuknij dni albo przejedź po nich w bok:'
                : '${mark.state.label} $hours: przejedź w bok po dniach',
            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
          ),
        StateButtons(value: hours == null ? mark.state : null, onChanged: onState, onHours: onHours, compact: compact),
      ],
    );
  }
}

/// "Wyślij kierownikowi", and in the same place what came of it.
class SendToManager extends StatelessWidget {
  const SendToManager({
    super.key,
    required this.period,
    required this.sent,
    required this.byManager,
    required this.sending,
    required this.error,
    required this.onSend,
  });

  final AvailabilityPeriodOut period;
  final bool sent;
  final bool byManager;

  /// Also while a tap waits for the last marks to be saved.
  final bool sending;
  final String? error;
  final VoidCallback onSend;

  @override
  Widget build(BuildContext context) {
    if (sent) {
      return Semantics(
        liveRegion: true,
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Padding(
              padding: EdgeInsets.only(top: 2),
              child: Icon(Icons.check, size: 16, color: AppColors.prefer),
            ),
            const SizedBox(width: 6),
            Expanded(
              child: Text(
                '${byManager ? 'Kierownik ma już' : 'Wysłane. Kierownik ma'} Twoje dyspozycje na '
                '${periodFor(period.start, period.end)}.',
                style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.prefer),
              ),
            ),
          ],
        ),
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      spacing: 8,
      children: [
        if (error case final error?) InlineError(error),
        FilledButton(onPressed: sending ? null : onSend, child: Text(sending ? 'Wysyłam…' : 'Wyślij kierownikowi')),
      ],
    );
  }
}
