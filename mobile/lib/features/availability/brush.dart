import 'marks.dart';

/// What a tap or a stroke on the calendar marks ([mark]): a state for the whole day, or "Mogę"/"Chętnie" in chosen
/// hours ("Godziny"). [hours] are the hours chosen last, offered again after another state. The website's `Brush` in
/// `painting.ts`.
class Brush {
  const Brush({
    this.mark = const Mark(AvailabilityState.cannot),
    this.hours = const Mark(AvailabilityState.neutral, from: '14:00', to: '22:00'),
  });

  /// Hours chosen in "Wybierz godziny".
  const Brush.withHours(Mark chosen) : mark = chosen, hours = chosen;

  final Mark mark;
  final Mark hours;

  Brush withState(AvailabilityState state) => Brush(mark: Mark(state), hours: hours);

  /// Whether [day] already is what the brush marks. A state for the whole day leaves the hours of a day that has it.
  bool covers(Mark day) => hasHours(mark) ? day == mark : day.state == mark.state;
}
