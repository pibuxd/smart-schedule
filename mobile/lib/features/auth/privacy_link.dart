import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../native/phone.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';

/// The website's public pages the stores ask for (no login there): the privacy policy and how to delete an account.
const privacyPath = '/prywatnosc';
const accountDeletionPath = '/usuwanie-konta';

/// "Polityka prywatności": opens the website's policy in the phone's browser (the login screen, "Twoje dane", the
/// assistant's consent). When no browser takes it, the address to type in.
class PrivacyLink extends ConsumerStatefulWidget {
  const PrivacyLink({super.key, this.label = 'Polityka prywatności'});

  final String label;

  @override
  ConsumerState<PrivacyLink> createState() => _PrivacyLinkState();
}

class _PrivacyLinkState extends ConsumerState<PrivacyLink> {
  bool _failed = false;

  String get _url => '${ref.read(apiOriginProvider)}$privacyPath';

  Future<void> _open() async {
    final opened = await ref.read(phoneBridgeProvider).openWebsite(_url);
    if (mounted) setState(() => _failed = !opened);
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextButton(
          onPressed: _open,
          // It opens a page in the browser: a link, the only thing underlined (docs/spec.md "Przyciski odróżnione od
          // tekstu").
          style: AppButtons.link(),
          child: Text(widget.label),
        ),
        if (_failed) ...[
          const SizedBox(height: 4),
          InlineError('Nie udało się otworzyć przeglądarki. Wpisz w niej adres $_url.'),
        ],
      ],
    );
  }
}
