import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/session.dart';
import '../../shared/phone.dart';
import '../../ui/bar_line.dart';
import '../../ui/beside_button.dart';
import '../../ui/refusal.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import 'profile_name_form.dart';
import 'sign_out_button.dart';

final myInvitationsProvider = FutureProvider.autoDispose<List<MyInvitationOut>>(
  (ref) => ref.watch(apiProvider).tenancy.myInvitations(),
);

String _roleWord(MyInvitationOutRole role) => switch (role) {
  MyInvitationOutRole.owner => 'właściciel firmy',
  MyInvitationOutRole.manager => 'kierownik',
  _ => 'pracownik',
};

/// Invitations waiting for this phone number. Also the screen of a person with no company yet, so it has its own
/// "Wyloguj" (someone who logged in with the wrong number must be able to try another one).
class InvitationsScreen extends ConsumerWidget {
  const InvitationsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(sessionProvider);
    if (session is! SessionReady) return const Scaffold(body: Center(child: LoadingView('Otwieram Grafikomat…')));
    final me = session.me;
    final invitations = ref.watch(myInvitationsProvider);
    final phone = prettyPhone(me.phone);
    return Scaffold(
      appBar: AppBar(
        titleSpacing: columnTitleSpacing(context, back: Navigator.canPop(context)),
        title: const BarLine('Zaproszenia do pracy'),
        actions: const [BarButton(child: SignOutButton())],
      ),
      body: RefreshIndicator.adaptive(
        onRefresh: () => ref.refresh(myInvitationsProvider.future),
        child: ListView(
          padding: columnPadding(context, top: 8, bottom: 32),
          children: [
            if (session.name.isEmpty && me.companies.isNotEmpty) ...[
              ProfileNameForm(me: me),
              const SizedBox(height: 16),
            ],
            switch (invitations) {
              AsyncValue(:final value?) when value.isEmpty => EmptyView(
                title: 'Nie masz żadnych zaproszeń',
                children: [
                  Text(
                    'Gdy kierownik zaprosi Cię na numer $phone, zaproszenie pojawi się tutaj.',
                    style: const TextStyle(color: AppColors.inkMuted),
                  ),
                  if (me.companies.isNotEmpty)
                    Align(
                      alignment: Alignment.centerLeft,
                      child: TextButton(onPressed: () => context.go('/grafik'), child: const Text('Wróć do grafiku')),
                    )
                  else
                    // Companies are set up only on the website (no link: nothing in the app leads to paying elsewhere).
                    const Text('Prowadzisz lokal? Firmę założysz na stronie Grafikomatu.'),
                ],
              ),
              AsyncValue(:final value?) => Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (final invitation in value) ...[
                    _InvitationCard(invitation: invitation),
                    const SizedBox(height: 16),
                  ],
                  // The app has no address bar: someone who already works somewhere can decide later.
                  if (me.companies.isNotEmpty)
                    Align(
                      alignment: Alignment.centerLeft,
                      child: TextButton(onPressed: () => context.go('/grafik'), child: const Text('Wróć do grafiku')),
                    ),
                ],
              ),
              AsyncValue(:final error?) => ErrorView(
                errorMessage(error, 'Nie udało się wczytać zaproszeń. Sprawdź internet i spróbuj jeszcze raz.'),
                onRetry: () => ref.invalidate(myInvitationsProvider),
              ),
              _ => const LoadingView('Sprawdzam zaproszenia…'),
            },
          ],
        ),
      ),
    );
  }
}

class _InvitationCard extends ConsumerStatefulWidget {
  const _InvitationCard({required this.invitation});

  final MyInvitationOut invitation;

  @override
  ConsumerState<_InvitationCard> createState() => _InvitationCardState();
}

class _InvitationCardState extends ConsumerState<_InvitationCard> {
  bool _confirmDecline = false;
  bool _busy = false;
  String? _error;

  Future<void> _answer({required bool accept}) async {
    final container = ProviderScope.containerOf(context, listen: false);
    final messenger = ScaffoldMessenger.of(context);
    final router = GoRouter.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    final tenancy = ref.read(apiProvider).tenancy;
    final before = {for (final company in container.read(meProvider).value?.companies ?? <MyCompanyOut>[]) company.id};
    try {
      if (accept) {
        await tenancy.acceptInvitation(invitationId: widget.invitation.id);
      } else {
        await tenancy.declineInvitation(invitationId: widget.invitation.id);
      }
      container.invalidate(myInvitationsProvider);
      container.invalidate(meProvider);
      if (accept) {
        final me = await container.read(meProvider.future);
        // Not asked of this card: the invitations may be read first, and it is gone with them. Someone who has gone back
        // to the schedule meanwhile stays there.
        if (router.state.matchedLocation != '/zaproszenia') return;
        // Someone who works elsewhere too sees the company they have just joined, not the one before.
        final joined = me?.companies.where((company) => !before.contains(company.id)).firstOrNull;
        if (joined != null) container.read(companyChoiceProvider.notifier).choose(joined.id);
        router.go('/');
      }
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(error, networkProblem));
      unawaited(tellIfGone(messenger, this, error, () => container.read(myInvitationsProvider.future)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final invitation = widget.invitation;
    final rows = <(String, String)>[
      ('Lokal', invitation.locationName),
      if (invitation.locationAddress.isNotEmpty) ('Adres', invitation.locationAddress),
      if (invitation.invitedByName.isNotEmpty) ('Zaprasza', invitation.invitedByName),
      ('Jako', _roleWord(invitation.role)),
    ];
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.line),
        borderRadius: BorderRadius.circular(AppRadius.lg),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(header: true, child: Text(invitation.companyName, style: Theme.of(context).textTheme.titleMedium)),
          const SizedBox(height: 12),
          for (final (label, value) in rows)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: LayoutBuilder(
                builder: (context, box) {
                  final name = Text(label, style: const TextStyle(color: AppColors.inkMuted));
                  final words = Text(value, style: const TextStyle(fontWeight: FontWeight.w600));
                  final column = widthForText(context, 88);
                  // Large text: the name of the row above the words, which need the whole width.
                  return box.maxWidth < column + widthForText(context, 150)
                      ? Column(crossAxisAlignment: CrossAxisAlignment.start, children: [name, words])
                      : Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            SizedBox(width: column, child: name),
                            Expanded(child: words),
                          ],
                        );
                },
              ),
            ),
          const SizedBox(height: 10),
          if (_confirmDecline)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(color: AppColors.cannotSoft, borderRadius: BorderRadius.circular(AppRadius.md)),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text(
                    'Na pewno odrzucić? Jeśli zmienisz zdanie, kierownik będzie musiał zaprosić Cię jeszcze raz.',
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton(
                    style: AppButtons.dangerOutlined(),
                    onPressed: _busy ? null : () => _answer(accept: false),
                    child: const Text('Tak, odrzucam'),
                  ),
                  const SizedBox(height: 8),
                  OutlinedButton(
                    onPressed: _busy ? null : () => setState(() => _confirmDecline = false),
                    child: const Text('Wróć'),
                  ),
                ],
              ),
            )
          else ...[
            Text(
              invitation.role == MyInvitationOutRole.employee
                  ? 'Gdy przyjmiesz zaproszenie, zobaczysz swój grafik i zaznaczysz, kiedy możesz pracować.'
                  : 'Gdy przyjmiesz zaproszenie, ułożysz grafik i zaprosisz pracowników.',
              style: const TextStyle(color: AppColors.inkMuted),
            ),
            const SizedBox(height: 12),
            FilledButton(
              onPressed: _busy ? null : () => _answer(accept: true),
              child: Text(_busy ? 'Przyjmuję…' : 'Przyjmij zaproszenie'),
            ),
            const SizedBox(height: 8),
            OutlinedButton(
              onPressed: _busy ? null : () => setState(() => _confirmDecline = true),
              child: const Text('Odrzucam'),
            ),
          ],
          if (_error != null) ...[const SizedBox(height: 12), InlineError(_error!)],
        ],
      ),
    );
  }
}
