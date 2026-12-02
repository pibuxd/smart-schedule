import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../auth/privacy_link.dart';
import '../schedule/schedule_data.dart';

/// The person's consent to the AI assistant on this phone (Apple 5.1.2(i): before the first message goes to an
/// outside model, the app names who gets what and asks). Kept per person in the app's storage, like the push choice;
/// the date it was given is the stored value. Withdrawn in "Twoje dane".
enum AiScope { employee, manager }

class AiConsent extends AsyncNotifier<Set<AiScope>> {
  AiConsent(this.person);

  final String person;

  // Older receipts did not record which disclosure the person saw.
  static String key(String person, AiScope scope) => 'grafikomat.ai-consent.v2.$person.${scope.name}';

  @override
  Future<Set<AiScope>> build() async {
    final prefs = ref.watch(prefsProvider);
    final scopes = <AiScope>{};
    for (final scope in AiScope.values) {
      if (await prefs.read(key(person, scope)) != null) scopes.add(scope);
    }
    return scopes;
  }

  Future<void> give(AiScope scope) async {
    final scopes = state.value;
    if (scopes == null || state.isLoading || state.hasError) return;
    state = const AsyncLoading();
    try {
      final date = ref.read(clockProvider)().toUtc().toIso8601String();
      await ref.read(prefsProvider).persist(key(person, scope), date);
      state = AsyncData({...scopes, scope});
    } catch (error, stack) {
      state = AsyncError(error, stack);
    }
  }

  Future<void> withdraw() async {
    if (state.isLoading) return;
    // Riverpod retains the previous data during loading and on error. Revoke local access first.
    state = const AsyncData({});
    state = const AsyncLoading();
    final prefs = ref.read(prefsProvider);
    try {
      await Future.wait([for (final scope in AiScope.values) prefs.persist(key(person, scope), null)]);
      state = const AsyncData({});
    } catch (_, stack) {
      state = AsyncError(const _WithdrawalFailure(), stack);
    }
  }
}

class _WithdrawalFailure {
  const _WithdrawalFailure();
}

final aiConsentProvider = AsyncNotifierProvider.family<AiConsent, Set<AiScope>, String>(AiConsent.new);

/// What the model reads for whom (docs/spec.md, "Wydanie w sklepach"; the website's privacy policy says the same).
const _employeeData =
    'Twój grafik, godziny, wypłatę, dyspozycje, prośby i powiadomienia oraz imiona i nazwiska osób z '
    'Twoich lokali.';
const _managerData =
    'Dane Twoich lokali: grafik, dyspozycje i prośby pracowników, godziny, stawki i wypłaty oraz imiona '
    'i nazwiska.';

/// The chat of [person] when they agreed to the assistant (or it does not read messages: [needed] false), else the
/// question first. "Nie teraz" closes the chat page.
class AiConsentGate extends ConsumerWidget {
  const AiConsentGate({
    super.key,
    required this.person,
    required this.manager,
    required this.needed,
    required this.child,
  });

  final String person;
  final bool manager;
  final bool needed;
  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!needed) return child;
    final consent = ref.watch(aiConsentProvider(person));
    final scope = manager ? AiScope.manager : AiScope.employee;
    if (consent.isLoading) return const LoadingView('Sprawdzam zgodę…');
    if (consent.error is _WithdrawalFailure) {
      return ErrorView(
        'Nie udało się wycofać zgody na tym urządzeniu.',
        onRetry: () => ref.read(aiConsentProvider(person).notifier).withdraw(),
      );
    }
    if (consent.hasError) {
      return ErrorView('Nie udało się zapisać zgody.', onRetry: () => ref.invalidate(aiConsentProvider(person)));
    }
    return switch (consent.value?.contains(scope)) {
      true => child,
      false => AiConsentView(manager: manager, onAgree: () => ref.read(aiConsentProvider(person).notifier).give(scope)),
      null => const LoadingView('Otwieram rozmowę…'),
    };
  }
}

/// "Zgoda na asystenta AI": who gets what, and the choice.
class AiConsentView extends StatelessWidget {
  const AiConsentView({super.key, required this.manager, required this.onAgree});

  final bool manager;
  final VoidCallback onAgree;

  @override
  Widget build(BuildContext context) {
    const line = TextStyle(height: 1.45);
    Widget point(String text) => Padding(
      padding: const EdgeInsets.only(top: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('•  ', style: line),
          Expanded(child: Text(text, style: line)),
        ],
      ),
    );
    return Column(
      children: [
        Expanded(
          child: ListView(
            padding: columnPadding(context, top: gutter, bottom: gutter),
            children: [
              Semantics(
                header: true,
                child: Text('Zgoda na asystenta AI', style: Theme.of(context).textTheme.titleLarge),
              ),
              const SizedBox(height: 12),
              const Text('Asystent to model AI zewnętrznej firmy. Gdy do niego piszesz, dostaje:', style: line),
              point('Twoją wiadomość i kilka poprzednich z tej rozmowy.'),
              point(manager ? _managerData : _employeeData),
              const SizedBox(height: 12),
              const Text(
                'Pola telefonu i rachunku pomijamy. Nie wpisuj danych kontaktowych ani bankowych do czatu.',
                style: line,
              ),
              const SizedBox(height: 12),
              const Text(
                'Wiadomości idą przez OpenRouter do dostawcy modelu, który nie zapisuje ich treści i nie uczy '
                'na nich modelu.',
                style: line,
              ),
              const SizedBox(height: 12),
              Text(
                manager
                    ? 'Zgodę wycofasz w „Twoje dane”.'
                    : 'Zgodę wycofasz w „Twoje dane”. Bez asystenta dyspozycje zaznaczysz w „Kiedy mogę”.',
                style: line.copyWith(color: AppColors.inkMuted),
              ),
              const SizedBox(height: 8),
              const PrivacyLink(),
            ],
          ),
        ),
        // The choice stays in view under the text, like the chat's field.
        DecoratedBox(
          decoration: const BoxDecoration(
            color: AppColors.surface,
            border: Border(top: BorderSide(color: AppColors.grid)),
          ),
          child: SafeArea(
            top: false,
            child: Padding(
              padding: columnPadding(context, top: 12, bottom: 12),
              child: Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () => Navigator.of(context).maybePop(),
                      child: const Text('Nie teraz'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(onPressed: onAgree, child: const Text('Zgadzam się')),
                  ),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}
