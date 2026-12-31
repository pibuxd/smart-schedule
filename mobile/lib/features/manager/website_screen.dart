import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../native/phone.dart';
import '../../router.dart';
import '../../session/session.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import 'manager_data.dart';

final _location = RegExp(r'^/kierownik/lokal/([\w-]+)(?:/([\w-]+))?');

/// What a manager's screen of the website is called, from its address (`/kierownik/lokal/<id>/grafik`).
String websiteTitle(String path) {
  final address = Uri.parse(path).path;
  final location = _location.firstMatch(address);
  if (location != null) {
    return switch (location.group(2)) {
      'grafik' => 'Grafik lokalu',
      'dyspozycje' => 'Dyspozycje i prośby',
      'pracownicy' => 'Pracownicy lokalu',
      'ustawienia' => 'Ustawienia lokalu',
      'zasady' => 'Zasady lokalu',
      'asystent' => 'Ustalenia lokalu',
      _ => 'Lokal',
    };
  }
  if (address.startsWith('/kierownik/pracownicy')) return 'Pracownicy';
  if (address.startsWith('/kierownik/urlopy')) return 'Urlopy';
  if (address.startsWith('/kierownik/historia')) return 'Historia zmian';
  if (address.startsWith('/kierownik/grupa/')) return 'Zasady grupy lokali';
  return 'Panel kierownika';
}

/// "Na stronie": a manager's screen the app does not have (arranging and editing the schedule, availability,
/// locations, people, rules), opened from a notification or from "Zobacz szkic". It says so and opens the same
/// address in the phone's browser.
class WebsiteScreen extends ConsumerWidget {
  const WebsiteScreen({super.key, required this.path});

  /// The website's address of the screen: `/kierownik/lokal/<id>/grafik?okres=<id>`.
  final String path;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final company = managedCompany(ref.watch(sessionProvider));
    final locationId = _location.firstMatch(Uri.parse(path).path)?.group(1);
    final locations = company == null ? null : ref.watch(managerOverviewProvider(company.id)).value?.locations;
    final location = locations?.where((l) => l.id == locationId).firstOrNull;
    return Scaffold(
      appBar: AppBar(
        leading: BackButton(onPressed: () => context.canPop() ? context.pop() : context.go(managerHome)),
        titleSpacing: columnTitleSpacing(context, back: true),
        title: const Text('Na stronie'),
      ),
      body: ListView(
        padding: columnPadding(context, top: 8, bottom: 32),
        children: [
          Semantics(header: true, child: Text(websiteTitle(path), style: Theme.of(context).textTheme.titleLarge)),
          if (location != null) ...[
            const SizedBox(height: 4),
            Text(location.name, style: const TextStyle(color: AppColors.inkMuted)),
          ],
          const SizedBox(height: 12),
          const Text('Ten ekran jest na stronie Grafikomatu. Otwórz go w przeglądarce telefonu albo na komputerze.'),
          const SizedBox(height: 16),
          WebsiteButton(path: path, label: 'Otwórz na stronie'),
        ],
      ),
    );
  }
}

/// Opens [path] of the website in the phone's browser, with a line about logging in there (the browser does not
/// share the app's login). When no browser takes it, the address to type in.
class WebsiteButton extends ConsumerStatefulWidget {
  const WebsiteButton({super.key, required this.path, required this.label});

  final String path;
  final String label;

  @override
  ConsumerState<WebsiteButton> createState() => _WebsiteButtonState();
}

class _WebsiteButtonState extends ConsumerState<WebsiteButton> {
  bool _failed = false;

  Future<void> _open() async {
    final url = '${ref.read(apiOriginProvider)}${widget.path}';
    final opened = await ref.read(phoneBridgeProvider).openWebsite(url);
    if (mounted) setState(() => _failed = !opened);
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        OutlinedButton.icon(onPressed: _open, icon: const Icon(Icons.open_in_new, size: 20), label: Text(widget.label)),
        const SizedBox(height: 8),
        const Text(
          'Zaloguj się tam tym samym numerem telefonu.',
          style: TextStyle(fontSize: 14, color: AppColors.inkMuted),
        ),
        if (_failed) ...[
          const SizedBox(height: 8),
          InlineError('Nie udało się otworzyć przeglądarki. Wpisz w niej adres ${ref.read(apiOriginProvider)}.'),
        ],
      ],
    );
  }
}
