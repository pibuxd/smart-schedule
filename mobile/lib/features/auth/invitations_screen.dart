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

/// "2 zaproszenia", "5 zaproszeń"
String invitationsCount(int n) {
  if (n == 1) return '1 zaproszenie';
  final few = n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14);
  return '$n ${few ? 'zaproszenia' : 'zaproszeń'}';
}

/// The button over a screen that leads somebody who already works somewhere to [n] waiting invitations.
String newInvitationsWords(int n) =>
    n == 1 ? 'Masz nowe zaproszenie do pracy. Zobacz' : 'Masz ${invitationsCount(n)} do pracy. Zobacz';

/// Everything is read again after an answer; with [open], the company the person has just joined opens. [before] are
/// the companies they had. The screen or the card may be gone by now, so it asks nothing of them.
Future<void> _afterAnswer(
  ProviderContainer container,
  GoRouter router,
  Set<String> before, {
  required bool open,
}) async {
  container.invalidate(myInvitationsProvider);
  container.invalidate(meProvider);
  if (!open) return;
  final me = await container.read(meProvider.future);
  // Someone who has gone back to the schedule meanwhile stays there.
  if (router.state.matchedLocation != '/zaproszenia') return;
  // Someone who works elsewhere too sees the company they have just joined, not the one before.
  final joined = me?.companies.where((company) => !before.contains(company.id)).firstOrNull;
  if (joined != null) container.read(companyChoiceProvider.notifier).choose(joined.id);
  router.go('/');
}

Set<String> _companyIds(ProviderContainer container) => {
  for (final company in container.read(meProvider).value?.companies ?? <MyCompanyOut>[]) company.id,
};

/// Invitations waiting for this phone number. Also the screen of a person with no company yet, so it has its own
/// "Wyloguj" (someone who logged in with the wrong number must be able to try another one).
class InvitationsScreen extends ConsumerStatefulWidget {
  const InvitationsScreen({super.key});

  @override
  ConsumerState<InvitationsScreen> createState() => _InvitationsScreenState();
}

class _InvitationsScreenState extends ConsumerState<InvitationsScreen> {
  bool _acceptingAll = false;
  String? _problem;

  /// "Przyjmij wszystkie": one invitation after another. One that is gone meanwhile does not stop the rest, a lost
  /// connection does. With any problem the person stays here to read it, with whatever still waits.
  Future<void> _acceptAll(List<MyInvitationOut> invitations) async {
    final container = ProviderScope.containerOf(context, listen: false);
    final router = GoRouter.of(context);
    final tenancy = ref.read(apiProvider).tenancy;
    final before = _companyIds(container);
    setState(() {
      _acceptingAll = true;
      _problem = null;
    });
    String? problem;
    for (final invitation in invitations) {
      try {
        await tenancy.acceptInvitation(invitationId: invitation.id);
      } catch (error) {
        problem = '${invitation.locationName}: ${errorMessage(error, networkProblem)}';
        if (!const [404, 409].contains(errorStatus(error))) break;
      }
    }
    try {
      await _afterAnswer(container, router, before, open: problem == null);
    } catch (error) {
      problem = errorMessage(error, networkProblem);
    } finally {
      if (mounted) {
        setState(() {
          _acceptingAll = false;
          _problem = problem;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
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
            if (_problem != null) ...[InlineError(_problem!), const SizedBox(height: 16)],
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
                  if (value.length > 1) ...[
                    _AllInvitations(
                      invitations: value,
                      busy: _acceptingAll,
                      onAccept: () => unawaited(_acceptAll(value)),
                    ),
                    const SizedBox(height: 16),
                  ],
                  for (final invitation in value) ...[
                    _InvitationCard(key: ValueKey(invitation.id), invitation: invitation, acceptingAll: _acceptingAll),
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

/// The first thing on the screen when several invitations wait: how many there are and to which locations. A phone shows
/// one card at a time, so the next ones were easy to miss.
class _AllInvitations extends StatelessWidget {
  const _AllInvitations({required this.invitations, required this.busy, required this.onAccept});

  final List<MyInvitationOut> invitations;
  final bool busy;
  final VoidCallback onAccept;

  @override
  Widget build(BuildContext context) {
    final oneCompany = invitations.map((i) => i.companyName).toSet().length == 1;
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: _cardLook,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(
            header: true,
            child: Text('Masz ${invitationsCount(invitations.length)}', style: Theme.of(context).textTheme.titleMedium),
          ),
          const SizedBox(height: 12),
          for (final i in invitations)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Text.rich(
                TextSpan(
                  children: [
                    TextSpan(
                      text: i.locationName,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    TextSpan(text: '${oneCompany ? '' : ' (${i.companyName})'}, ${_roleWord(i.role)}'),
                  ],
                ),
              ),
            ),
          const SizedBox(height: 6),
          FilledButton(onPressed: busy ? null : onAccept, child: Text(busy ? 'Przyjmuję…' : 'Przyjmij wszystkie')),
          const SizedBox(height: 12),
          const Text('Niżej możesz odpowiedzieć na każde osobno.', style: TextStyle(color: AppColors.inkMuted)),
        ],
      ),
    );
  }
}

final _cardLook = BoxDecoration(
  color: AppColors.surface,
  border: Border.all(color: AppColors.line),
  borderRadius: BorderRadius.circular(AppRadius.lg),
);

class _InvitationCard extends ConsumerStatefulWidget {
  const _InvitationCard({super.key, required this.invitation, required this.acceptingAll});

  final MyInvitationOut invitation;

  /// "Przyjmij wszystkie" is on its way: this one gets its answer from there.
  final bool acceptingAll;

  @override
  ConsumerState<_InvitationCard> createState() => _InvitationCardState();
}

class _InvitationCardState extends ConsumerState<_InvitationCard> {
  bool _confirmDecline = false;
  bool _answering = false;
  String? _error;

  bool get _busy => _answering || widget.acceptingAll;

  Future<void> _answer({required bool accept}) async {
    final container = ProviderScope.containerOf(context, listen: false);
    final messenger = ScaffoldMessenger.of(context);
    final router = GoRouter.of(context);
    setState(() {
      _answering = true;
      _error = null;
    });
    final tenancy = ref.read(apiProvider).tenancy;
    final before = _companyIds(container);
    try {
      if (accept) {
        await tenancy.acceptInvitation(invitationId: widget.invitation.id);
      } else {
        await tenancy.declineInvitation(invitationId: widget.invitation.id);
      }
      // Not asked of this card: the invitations may be read first, and it is gone with them.
      await _afterAnswer(container, router, before, open: accept);
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(error, networkProblem));
      unawaited(tellIfGone(messenger, this, error, () => container.read(myInvitationsProvider.future)));
    } finally {
      if (mounted) setState(() => _answering = false);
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
      decoration: _cardLook,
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
