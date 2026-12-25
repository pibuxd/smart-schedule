import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/sign_out.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';

/// What deleting the account needs: a manager to take over each company only this person owns, and whether their
/// shifts stay in saved schedules (as "Osoba usunięta").
final accountDeletionProvider = FutureProvider.autoDispose<AccountDeletionOut>(
  (ref) => ref.watch(apiProvider).auth.accountDeletion(),
);

/// "Twoje dane" → "Usuń konto" (docs/spec.md, "Usuwanie konta"; App Store guideline 5.1.1(v)). Says what goes and
/// what stays, lets an owner pick who takes the company over, and after "Usuń konto na zawsze" deletes the account
/// and opens the login screen.
class DeleteAccountScreen extends ConsumerStatefulWidget {
  const DeleteAccountScreen({super.key});

  @override
  ConsumerState<DeleteAccountScreen> createState() => _DeleteAccountScreenState();
}

class _DeleteAccountScreenState extends ConsumerState<DeleteAccountScreen> {
  final _heirs = <String, String>{};
  bool _deleting = false;
  String? _error;

  Future<void> _delete(AccountDeletionOut check) async {
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      _deleting = true;
      _error = null;
    });
    try {
      await ref
          .read(apiProvider)
          .auth
          .deleteAccount(
            body: DeleteAccountIn(
              newOwners: [
                for (final h in check.handovers) NewOwnerIn(companyId: h.companyId, userId: _heirs[h.companyId]!),
              ],
            ),
          );
      forgetSessionHere(container);
    } catch (error) {
      if (mounted) {
        setState(() {
          _deleting = false;
          _error = errorMessage(error, networkProblem);
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final check = ref.watch(accountDeletionProvider);
    return Scaffold(
      appBar: AppBar(titleSpacing: columnTitleSpacing(context, back: true), title: const Text('Usuń konto')),
      body: switch (check) {
        AsyncData(:final value) => _body(context, value),
        AsyncError() => Padding(
          padding: columnPadding(context, top: gutter, bottom: gutter),
          child: ErrorView(
            'Nie udało się tego sprawdzić. Sprawdź internet i spróbuj jeszcze raz.',
            onRetry: () => ref.invalidate(accountDeletionProvider),
          ),
        ),
        _ => const Center(child: LoadingView('Sprawdzam, co się stanie z Twoimi danymi…')),
      },
    );
  }

  Widget _body(BuildContext context, AccountDeletionOut check) {
    final blocked = check.handovers.any((h) => h.candidates.isEmpty);
    final ready = !blocked && check.handovers.every((h) => _heirs[h.companyId] != null);
    return ListView(
      padding: columnPadding(context, top: 8, bottom: 32),
      children: [
        Semantics(header: true, child: Text('Usunąć konto na zawsze?', style: Theme.of(context).textTheme.titleLarge)),
        const SizedBox(height: 8),
        const Text(
          'Znikną Twoje imię i nazwisko, numer telefonu, numer konta, dyspozycje i prośby. Tego nie da się cofnąć.',
        ),
        if (check.keepsHistory) ...[
          const SizedBox(height: 8),
          const Text(
            'Twoje zmiany w zapisanych grafikach zostaną u kierownika jako „Osoba usunięta”, żeby godziny się zgadzały.',
          ),
        ],
        for (final handover in check.handovers) ...[
          const SizedBox(height: 20),
          if (handover.candidates.isEmpty)
            InlineError(
              'W firmie „${handover.companyName}” nie ma innego kierownika. Najpierw zaproś kierownika, a potem '
              'przekaż mu firmę tutaj.',
            )
          else ...[
            Semantics(
              header: true,
              child: Text(
                'Kto przejmie firmę „${handover.companyName}”?',
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ),
            RadioGroup<String>(
              groupValue: _heirs[handover.companyId],
              onChanged: (id) {
                if (id != null) setState(() => _heirs[handover.companyId] = id);
              },
              child: Column(
                children: [
                  for (final c in handover.candidates)
                    RadioListTile<String>.adaptive(
                      value: c.userId,
                      title: Text(c.name),
                      contentPadding: EdgeInsets.zero,
                    ),
                ],
              ),
            ),
          ],
        ],
        if (_error != null) ...[const SizedBox(height: 16), InlineError(_error!)],
        const SizedBox(height: 24),
        FilledButton(
          onPressed: ready && !_deleting ? () => _delete(check) : null,
          style: FilledButton.styleFrom(backgroundColor: AppColors.cannot, foregroundColor: AppColors.accentInk),
          child: Text(_deleting ? 'Usuwam konto…' : 'Usuń konto na zawsze'),
        ),
        const SizedBox(height: 8),
        OutlinedButton(
          onPressed: _deleting ? null : () => Navigator.of(context).maybePop(),
          child: const Text('Nie usuwaj'),
        ),
      ],
    );
  }
}
