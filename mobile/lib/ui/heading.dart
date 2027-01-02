import 'package:material_ui/material_ui.dart';

// A screen has one title (its bar's, or [PageTitle]) and two levels of headings under it, each with one size, so what is
// a part of what is seen before it is read: the website's `components/ui/heading.tsx`.

/// The title of a page that has none in its bar.
class PageTitle extends StatelessWidget {
  const PageTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => _Heading(text, Theme.of(context).textTheme.headlineSmall);
}

/// A section of a screen, or the title of a sheet.
class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => _Heading(text, Theme.of(context).textTheme.titleLarge);
}

/// A heading inside a card, a sheet or a section.
class CardTitle extends StatelessWidget {
  const CardTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => _Heading(text, Theme.of(context).textTheme.titleMedium);
}

class _Heading extends StatelessWidget {
  const _Heading(this.text, this.style);

  final String text;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) => Semantics(header: true, child: Text(text, style: style));
}
