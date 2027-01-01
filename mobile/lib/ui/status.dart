import 'package:material_ui/material_ui.dart';

import 'card.dart';
import 'heading.dart';
import 'squares.dart';
import 'theme.dart';

/// Loading state: plain words and the squares of the mark filling in, never a spinner alone.
class LoadingView extends StatelessWidget {
  const LoadingView(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      label: text,
      excludeSemantics: true,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 24),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const MarkSquares(working: true),
            const SizedBox(width: 10),
            Flexible(
              child: Text(text, style: const TextStyle(color: AppColors.inkMuted)),
            ),
          ],
        ),
      ),
    );
  }
}

/// Error state: what went wrong in plain words, and a way to try again. The only tinted box: it stops the whole screen.
class ErrorView extends StatelessWidget {
  const ErrorView(this.text, {super.key, this.onRetry});

  final String text;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: AppColors.cannotSoft,
          border: Border.all(color: AppColors.cannot),
          borderRadius: BorderRadius.circular(AppRadius.lg),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(text, style: const TextStyle(color: AppColors.cannot)),
            if (onRetry != null) ...[
              const SizedBox(height: 12),
              OutlinedButton(onPressed: onRetry, child: const Text('Spróbuj jeszcze raz')),
            ],
          ],
        ),
      ),
    );
  }
}

/// Empty state: a sheet with nothing on it yet. Says what will appear here and what to do now.
class EmptyView extends StatelessWidget {
  const EmptyView({super.key, required this.title, this.children = const []});

  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return AppCard(
      child: DefaultTextStyle.merge(
        style: const TextStyle(color: AppColors.inkMuted),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Align(alignment: Alignment.centerLeft, child: MarkSquares(square: 14)),
            const SizedBox(height: 8),
            CardTitle(title),
            for (final child in children) ...[
              const SizedBox(height: 8),
              Align(alignment: Alignment.centerLeft, child: child),
            ],
          ],
        ),
      ),
    );
  }
}

/// What a note says (docs/plan.md 107): [info] explains, [warn] asks for a look before going on, [error] says what did
/// not work, [done] what is already settled.
enum NoteTone {
  info(AppColors.control, AppColors.inkMuted, Icons.info_outline),
  warn(AppColors.preferNot, AppColors.preferNot, Icons.warning_amber_rounded),
  error(AppColors.cannot, AppColors.cannot, Icons.error_outline),
  done(AppColors.prefer, AppColors.prefer, Icons.check);

  const NoteTone(this.stripe, this.mark, this.icon);

  final Color stripe;
  final Color mark;
  final IconData icon;
}

/// The one look of "the program tells me something", the website's `Note`: a white strip with a stripe and an icon in the
/// colour of its [tone], words always in ink. The answer to a tap is a [Slip]. Not a button: a pale blue box with bold
/// words was taken for one (docs/spec.md "Przyciski odróżnione od tekstu"). [small] words are 14 px. Said out loud as it
/// appears with [announce].
class NoteBox extends StatelessWidget {
  const NoteBox({
    super.key,
    required this.child,
    this.tone = NoteTone.info,
    this.icon,
    this.small = false,
    this.announce = false,
  });

  final Widget child;
  final NoteTone tone;

  /// The tone's own icon when left out.
  final IconData? icon;
  final bool small;
  final bool announce;

  @override
  Widget build(BuildContext context) {
    // A border with one side cannot have round corners, so the corners are cut around it.
    final note = ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.sm),
      child: Container(
        padding: const EdgeInsets.fromLTRB(10, 8, 12, 8),
        decoration: BoxDecoration(
          color: AppColors.surface,
          border: Border(left: BorderSide(color: tone.stripe, width: 4)),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: EdgeInsets.only(top: small ? 0 : 2),
              child: ExcludeSemantics(child: Icon(icon ?? tone.icon, size: 20, color: tone.mark)),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: DefaultTextStyle.merge(
                style: TextStyle(color: AppColors.ink, fontSize: small ? 14 : 16, height: small ? 1.4 : 1.45),
                child: child,
              ),
            ),
          ],
        ),
      ),
    );
    return announce ? Semantics(liveRegion: true, child: note) : note;
  }
}

/// What did not work, right under the field or the button it is about.
class InlineError extends StatelessWidget {
  const InlineError(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => NoteBox(tone: NoteTone.error, small: true, announce: true, child: Text(text));
}

/// A note at the top of a screen ("Sesja wygasła…").
class Notice extends StatelessWidget {
  const Notice(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => NoteBox(announce: true, child: Text(text));
}
