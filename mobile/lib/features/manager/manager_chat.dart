import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../api/polling.dart';
import '../../session/session.dart';
import '../../shared/dates.dart';
import '../../shared/chat_draft.dart';
import '../../ui/bar_line.dart';
import '../../ui/fold.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../requests/ai_consent.dart';
import '../requests/chat_parts.dart';
import '../schedule/schedule_data.dart';
import 'manager_data.dart';
import 'website_screen.dart';

const _muted = TextStyle(fontSize: 14, color: AppColors.inkMuted);
const _divider = TextStyle(fontSize: 12, color: AppColors.inkMuted);

/// How long an answer usually takes; after that the chat says it takes longer and stops asking. A list of people
/// (a file sent from the website) takes the model longer.
const answerWait = Duration(seconds: 90);
const fileAnswerWait = Duration(seconds: 180);

Duration waitFor(AssistantCommandOut row) => row.fileName != null ? fileAnswerWait : answerWait;

/// The assistant reads this many earlier messages of the chat (backend `context.MAX_CONVERSATION`).
const memoryCount = 10;

const _starters = [
  (icon: Icons.checklist, title: 'Ustal odpoczynek', text: 'Ustaw co najmniej 11 godzin odpoczynku między zmianami.'),
  (
    icon: Icons.groups_outlined,
    title: 'Ustal pracę osób',
    text: 'Chcę ustalić, kto powinien pracować razem, a kto osobno.',
  ),
  (icon: Icons.event_note_outlined, title: 'Sprawdź dyspozycje', text: 'Kto jeszcze nie wysłał dyspozycji?'),
  (icon: Icons.edit_calendar_outlined, title: 'Zmień dyspozycje', text: 'Zmień dyspozycje osoby: '),
  (icon: Icons.person_pin_outlined, title: 'Wpisz na zmianę', text: 'Wpisz na zmianę osobę: '),
];

/// The fine print of the manager's chat ("Jak działa asystent"), as on the website.
const aboutManagerAssistant =
    'Ty decydujesz: to, co proponuje asystent, zapisze się dopiero, gdy to zatwierdzisz. Polecenia o osobach są '
    'preferencjami, bez gwarancji przydziału.\n\n'
    'Asystent to zewnętrzna usługa AI. Czyta Twoje wiadomości i dołączone pliki, listy zasad, osób i zmian tego lokalu, '
    'a żeby odpowiedzieć na pytanie, sprawdza w aplikacji to, co Ty widzisz: grafik, godziny, stawki i wypłaty, oddane '
    'zmiany oraz dyspozycje i prośby pracowników. Nie dostaje numerów telefonów i niczego nie zmienia sam. Może się '
    'pomylić, więc ważne dane sprawdź na ekranie. Pamięta $memoryCount ostatnich wiadomości z tego okresu, więc starszą '
    'sprawę opisz ponownie. W historii widzisz ostatnie 50 wiadomości.';

Future<void> showAboutManagerAssistant(BuildContext context) => showAppSheet<void>(
  context,
  title: 'Jak działa asystent',
  builder: (context) => const Text(aboutManagerAssistant, style: TextStyle(height: 1.5)),
);

/// What the manager's chat keeps while the app is open: the location it was last about, and the unsent message of
/// every location's chat. A new login starts it afresh.
class ManagerChatMemory {
  String? location;
  final Map<String, ChatDraft> _drafts = {};

  ChatDraft draft(String locationId) => _drafts.putIfAbsent(locationId, ChatDraft.new);

  void dispose() {
    for (final draft in _drafts.values) {
      draft.dispose();
    }
  }
}

final managerChatMemoryProvider = Provider<ManagerChatMemory>((ref) {
  ref.watch(sessionProvider.select((session) => session is SessionReady ? session.me.id : null));
  final memory = ManagerChatMemory();
  ref.onDispose(memory.dispose);
  return memory;
});

/// The chat of one location, oldest first (the server keeps the last 50). While the assistant is still preparing a
/// fresh answer, it is asked again every 1.5 seconds (as long as the chat is open).
class AssistantHistory extends AsyncNotifier<List<AssistantCommandOut>> {
  AssistantHistory(this.locationId);

  final String locationId;

  @override
  Future<List<AssistantCommandOut>> build() async {
    final assistant = ref.watch(apiProvider).assistant;
    final rows = await readUntilDone(ref, () => assistant.assistantHistory(locationId: locationId));
    final now = ref.read(clockProvider)();
    final preparing = rows.any(
      (row) => row.status == AssistantCommandOutStatus.queued && now.difference(row.createdAt) < waitFor(row),
    );
    if (preparing) askAgainIn(ref, const Duration(milliseconds: 1500));
    return rows;
  }

  /// A message sent or a proposal decided: on the list at once, in its place.
  void remember(AssistantCommandOut row) {
    final rows = [
      for (final old in state.value ?? const <AssistantCommandOut>[])
        if (old.id != row.id) old,
      row,
    ]..sort((a, b) => a.createdAt.compareTo(b.createdAt));
    state = AsyncData(rows.length > 50 ? rows.sublist(rows.length - 50) : rows);
    // A queued answer is asked for again.
    if (row.status == AssistantCommandOutStatus.queued) askAgainIn(ref, const Duration(milliseconds: 1500));
  }
}

final assistantHistoryProvider = AsyncNotifierProvider.autoDispose
    .family<AssistantHistory, List<AssistantCommandOut>, String>(AssistantHistory.new);

/// Whether the assistant is on for the location, the period its agreements are for, and whether that period closed.
final locationInstructionsProvider = FutureProvider.autoDispose.family<InstructionsOut, String>(
  (ref, locationId) => ref.watch(apiProvider).assistant.locationInstructions(locationId: locationId),
);

/// Opens the manager's chat as a page of its own, over the tabs.
Future<void> openManagerChat(BuildContext context) =>
    Navigator.of(context, rootNavigator: true).push(MaterialPageRoute<void>(builder: (_) => const ManagerChatPage()));

/// The manager's assistant (the website's chat that slides in from the right): about one location, the last one
/// (or the only one); with several and none chosen yet, the manager picks one first. With several the button above
/// the chat names its location and opens the list of them (the website's list "Lokal", docs/plan.md 95).
class ManagerChatPage extends ConsumerStatefulWidget {
  const ManagerChatPage({super.key});

  @override
  ConsumerState<ManagerChatPage> createState() => _ManagerChatPageState();
}

class _ManagerChatPageState extends ConsumerState<ManagerChatPage> {
  void _choose(String locationId) => setState(() => ref.read(managerChatMemoryProvider).location = locationId);

  /// The list of locations in a sheet from the bottom; a tap moves to that location's chat.
  Future<void> _pick(List<LocationSummaryOut> live, String current) async {
    final chosen = await showAppSheet<String>(
      context,
      title: 'O którym lokalu rozmawiamy?',
      builder: (sheet) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final location in live) ...[
            Semantics(
              selected: location.id == current,
              child: OutlinedButton(
                style: OutlinedButton.styleFrom(alignment: Alignment.centerLeft),
                onPressed: () => Navigator.of(sheet).pop(location.id),
                child: Row(
                  children: [
                    Expanded(child: Text(location.name)),
                    if (location.id == current) const Icon(Icons.check, size: 20),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 8),
          ],
        ],
      ),
    );
    if (chosen != null && mounted) _choose(chosen);
  }

  /// A message about another location goes into the field of that location's chat, for the manager to send.
  void _move(String locationId, String text) {
    final draft = ref.read(managerChatMemoryProvider).draft(locationId);
    draft.text = text;
    draft.selection = TextSelection.collapsed(offset: text.length);
    _choose(locationId);
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionProvider);
    final company = managedCompany(session);
    if (company == null || session is! SessionReady) return Scaffold(appBar: AppBar(title: const Text('Asystent')));
    final memory = ref.watch(managerChatMemoryProvider);
    final overview = ref.watch(managerOverviewProvider(company.id));
    final live = overview.value?.locations;
    final current = live == null
        ? null
        : live.where((l) => l.id == memory.location).firstOrNull ?? (live.length == 1 ? live.first : null);
    final many = (live?.length ?? 0) > 1;

    final Widget body;
    if (current != null) {
      body = Column(
        children: [
          if (many)
            DecoratedBox(
              decoration: const BoxDecoration(
                border: Border(bottom: BorderSide(color: AppColors.grid)),
              ),
              child: Padding(
                padding: EdgeInsets.symmetric(horizontal: sideGutter(context)),
                child: Row(
                  children: [
                    const Text('Lokal', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 6),
                        child: OutlinedButton(
                          style: OutlinedButton.styleFrom(alignment: Alignment.centerLeft),
                          onPressed: () => _pick(live!, current.id),
                          child: Row(
                            children: [
                              Expanded(child: Text(current.name, overflow: TextOverflow.ellipsis)),
                              const Icon(Icons.expand_more, size: 20),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          Expanded(
            // Before the first message to the model, the manager agrees to it (Apple 5.1.2(i)); a location whose
            // assistant is off sends nothing.
            child: AiConsentGate(
              person: session.me.id,
              manager: true,
              needed: ref.watch(locationInstructionsProvider(current.id)).value?.assistantEnabled ?? true,
              child: ManagerAssistantChat(
                key: ValueKey(current.id),
                locationId: current.id,
                draft: memory.draft(current.id),
                readOnly: company.readOnly,
                places: {for (final location in live!) location.id: location.name},
                onMove: _move,
              ),
            ),
          ),
        ],
      );
    } else if (overview.hasError && live == null) {
      body = Padding(
        padding: columnPadding(context, top: gutter, bottom: gutter),
        child: ErrorView(
          errorMessage(overview.error, 'Nie udało się wczytać lokali. Sprawdź internet i spróbuj jeszcze raz.'),
          onRetry: () => ref.invalidate(managerOverviewProvider(company.id)),
        ),
      );
    } else if (live == null) {
      body = const LoadingView('Wczytuję lokale…');
    } else if (live.isEmpty) {
      body = Padding(
        padding: columnPadding(context, top: gutter, bottom: gutter),
        child: const EmptyView(
          title: 'Nie masz jeszcze lokalu',
          children: [Text('Asystent pomaga w grafiku lokalu. Dodaj lokal na stronie, na ekranie „Lokale”.')],
        ),
      );
    } else {
      body = ListView(
        padding: columnPadding(context, top: gutter, bottom: gutter),
        children: [
          Semantics(
            header: true,
            child: Text('O którym lokalu rozmawiamy?', style: Theme.of(context).textTheme.titleMedium),
          ),
          const SizedBox(height: 12),
          for (final location in live) ...[
            OutlinedButton(
              style: OutlinedButton.styleFrom(alignment: Alignment.centerLeft),
              onPressed: () => _choose(location.id),
              child: Text(location.name),
            ),
            const SizedBox(height: 8),
          ],
        ],
      );
    }

    return Scaffold(
      appBar: AppBar(
        titleSpacing: columnTitleSpacing(context, back: true),
        title: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            BarLine('Asystent'),
            BarLine(
              'Ustal zasadę w rozmowie i zatwierdź ją.',
              style: TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: AppColors.inkMuted),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Jak działa asystent',
            icon: const Icon(Icons.info_outline),
            onPressed: () => showAboutManagerAssistant(context),
          ),
        ],
      ),
      body: body,
    );
  }
}

/// The conversation with the assistant about one location (the website's `AssistantPanel`): every command with its
/// answer, newest at the bottom, and the field to write. Approved proposals land in the period's agreements, which
/// the manager sees and changes on the website. The message being written lives outside ([draft]).
class ManagerAssistantChat extends ConsumerStatefulWidget {
  const ManagerAssistantChat({
    super.key,
    required this.locationId,
    required this.draft,
    this.readOnly = false,
    this.places = const {},
    this.onMove,
  });

  final String locationId;
  final ChatDraft draft;

  /// The manager's live locations (id: name) and the way to another one's chat with a message in its field: for
  /// "Przejdź do rozmowy: …" under an answer about another location.
  final Map<String, String> places;
  final void Function(String locationId, String text)? onMove;

  /// The company's access has expired.
  final bool readOnly;

  @override
  ConsumerState<ManagerAssistantChat> createState() => _ManagerAssistantChatState();
}

class _ManagerAssistantChatState extends ConsumerState<ManagerAssistantChat> {
  final _feed = ScrollController();
  final _field = FocusNode();
  String? _sending;
  Object? _sendError;

  @override
  void dispose() {
    _feed.dispose();
    _field.dispose();
    super.dispose();
  }

  void _write(String text) {
    widget.draft.text = text;
    _field.requestFocus();
  }

  Future<void> _send() async {
    final draft = widget.draft;
    final text = draft.text.trim();
    if (text.isEmpty || _sending != null) return;
    final id = draft.messageId(text);
    final history = ref.read(assistantHistoryProvider(widget.locationId).notifier);
    setState(() {
      _sending = text;
      _sendError = null;
    });
    try {
      final row = await ref
          .read(apiProvider)
          .assistant
          .sendAssistantCommand(
            locationId: widget.locationId,
            body: CommandIn(text: text, clientMessageId: id),
          );
      // Also when the chat was closed meanwhile: the draft is kept outside it and must not be sent twice.
      draft.delivered(id);
      if (!mounted) return;
      history.remember(row);
      if (_feed.hasClients) _feed.jumpTo(0);
    } catch (error) {
      if (mounted) setState(() => _sendError = error);
    } finally {
      if (mounted) setState(() => _sending = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final history = ref.watch(assistantHistoryProvider(widget.locationId));
    final instructions = ref.watch(locationInstructionsProvider(widget.locationId));
    final data = instructions.value;
    final rows = history.value;
    final readOnly = widget.readOnly || (data?.closed ?? false);
    final enabled = data?.assistantEnabled ?? false;
    final now = ref.read(clockProvider)();
    final waiting = (rows ?? const <AssistantCommandOut>[]).any(
      (row) => row.status == AssistantCommandOutStatus.queued && now.difference(row.createdAt) < waitFor(row),
    );
    final done = (rows ?? const <AssistantCommandOut>[])
        .where((row) => row.status != AssistantCommandOutStatus.queued && row.ruleSetId == data?.ruleSetId)
        .toList();
    final remembered = {
      for (final row in done.length > memoryCount ? done.sublist(done.length - memoryCount) : done) row.id,
    };

    final Widget feed;
    if (rows == null) {
      feed = SingleChildScrollView(
        padding: columnPadding(context, top: gutter, bottom: gutter),
        child: history.hasError
            ? ErrorView(
                errorMessage(history.error, 'Nie udało się wczytać rozmowy.'),
                onRetry: () => ref.invalidate(assistantHistoryProvider(widget.locationId)),
              )
            : const LoadingView('Wczytuję rozmowę…'),
      );
    } else if (rows.isEmpty && _sending == null) {
      feed = ListView(
        padding: columnPadding(context, top: gutter, bottom: gutter),
        children: [
          Semantics(header: true, child: Text('W czym mogę pomóc?', style: Theme.of(context).textTheme.titleMedium)),
          const SizedBox(height: 8),
          const Text('Zapytaj o grafik, dyspozycje i godziny albo opisz zasadę układania grafiku.', style: _muted),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            children: [
              for (final starter in _starters)
                TextButton.icon(
                  style: AppButtons.helper(),
                  onPressed: !enabled || readOnly ? null : () => _write(starter.text),
                  icon: Icon(starter.icon),
                  label: Text(starter.title),
                ),
            ],
          ),
        ],
      );
    } else {
      final items = <Widget>[];
      for (final (i, row) in rows.indexed) {
        final before = i == 0 ? null : rows[i - 1];
        final day = row.createdAt.toLocal();
        if (before == null || !_sameDay(before.createdAt.toLocal(), day)) {
          items.add(_Divider('${dayAndMonth(day)} ${day.year}'));
        }
        if (row.status != AssistantCommandOutStatus.queued &&
            !remembered.contains(row.id) &&
            (before == null || remembered.contains(before.id))) {
          items.add(const _Divider('Starsze wiadomości. Asystent ich nie pamięta.'));
        }
        if (row.periodLabel.isNotEmpty &&
            (before == null ||
                before.periodLabel != row.periodLabel ||
                (before.consumedAt != null) != (row.consumedAt != null))) {
          items.add(_Divider('${row.periodLabel}${row.consumedAt != null ? ' · wykorzystane' : ''}'));
        }
        items.add(
          _Exchange(
            key: ValueKey(row.id),
            row: row,
            locationId: widget.locationId,
            now: now,
            readOnly: row.outsideAgreements ? widget.readOnly : readOnly || row.consumedAt != null,
            onRewrite: () => _write(row.text),
            places: widget.places,
            onMove: widget.onMove,
          ),
        );
      }
      final sending = _sending;
      if (sending != null) {
        items.add(
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              ChatMessage(mine: true, child: Text(sending)),
              const SizedBox(height: 16),
              const ChatMessage(mine: false, child: ChatTyping()),
            ],
          ),
        );
      }
      // Upside down, so the chat opens at the newest message and stays there while answers grow.
      feed = Semantics(
        label: 'Rozmowa z asystentem',
        container: true,
        child: ListView.separated(
          controller: _feed,
          reverse: true,
          padding: columnPadding(context, top: gutter, bottom: gutter),
          itemCount: items.length,
          separatorBuilder: (context, _) => const SizedBox(height: 20),
          itemBuilder: (context, index) => items[items.length - 1 - index],
        ),
      );
    }

    return ChatColumn(
      feed: feed,
      panel: [
        if (_sendError != null) ...[
          InlineError('${errorMessage(_sendError, networkProblem)} Tekst pozostał w polu wiadomości.'),
          const SizedBox(height: 8),
        ],
        if (instructions.hasError && data == null) ...[
          const InlineError('Nie udało się sprawdzić dostępności asystenta.'),
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton(
              onPressed: () => ref.invalidate(locationInstructionsProvider(widget.locationId)),
              child: const Text('Spróbuj ponownie'),
            ),
          ),
        ],
        if (data != null && !enabled) ...[
          const Text('Asystent jest wyłączony. Możesz przejrzeć rozmowę, a zasady zmienić na stronie.', style: _muted),
          const SizedBox(height: 8),
        ],
        if (readOnly) ...[
          Text(
            data?.closed ?? false
                ? 'Te ustalenia wykorzystano w opublikowanym grafiku. Zachowano je dla korekt tego okresu.'
                : 'Masz dostęp tylko do odczytu.',
            style: _muted,
          ),
          const SizedBox(height: 8),
        ],
        if (data != null) ...[
          Text(
            data.periodRequested
                ? 'Zasady na ${data.periodLabel}'
                : 'Jeszcze bez okresu. Ustalenia zadziałają, gdy na stronie klikniesz „Poproś o dyspozycje”.',
            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 8),
        ],
        ChatComposer(
          controller: widget.draft,
          focusNode: _field,
          onSend: _send,
          label: 'Twoja wiadomość',
          sendLabel: 'Wyślij',
          placeholder: 'Zapytaj albo opisz zasadę…',
          disabled: readOnly || !enabled || rows == null,
          sending: _sending != null,
          waiting: waiting,
        ),
        Align(
          alignment: Alignment.centerLeft,
          // A small button with an "i", not grey words that read as a footnote.
          child: TextButton.icon(
            style: AppButtons.helper(),
            icon: const Icon(Icons.info_outline),
            onPressed: () => showAboutManagerAssistant(context),
            label: const Text('Jak działa asystent'),
          ),
        ),
      ],
    );
  }
}

bool _sameDay(DateTime a, DateTime b) => a.year == b.year && a.month == b.month && a.day == b.day;

class _Divider extends StatelessWidget {
  const _Divider(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Text(text, textAlign: TextAlign.center, style: _divider);
}

/// One command: my words (with the file sent from the website) and the assistant's answer.
class _Exchange extends StatelessWidget {
  const _Exchange({
    super.key,
    required this.row,
    required this.locationId,
    required this.now,
    required this.readOnly,
    required this.onRewrite,
    this.places = const {},
    this.onMove,
  });

  final AssistantCommandOut row;
  final String locationId;
  final DateTime now;
  final bool readOnly;
  final VoidCallback onRewrite;
  final Map<String, String> places;
  final void Function(String locationId, String text)? onMove;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ChatMessage(
          mine: true,
          at: row.createdAt,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (row.fileName != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.description_outlined, size: 18, color: AppColors.accent),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          row.fileName!,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ],
                  ),
                ),
              Text(row.text),
            ],
          ),
        ),
        const SizedBox(height: 16),
        ChatMessage(
          mine: false,
          child: CommandReply(
            row: row,
            locationId: locationId,
            late: now.difference(row.createdAt) >= waitFor(row),
            expired: !now.isBefore(row.expiresAt),
            readOnly: readOnly,
            onRewrite: onRewrite,
            places: places,
            onMove: onMove,
          ),
        ),
      ],
    );
  }
}

/// The assistant's answer to one command (the website's `CommandReply`): the reply, a question, a proposal to approve
/// or reject, what happened after approving, warnings and the comparison from when it was prepared.
class CommandReply extends ConsumerStatefulWidget {
  const CommandReply({
    super.key,
    required this.row,
    required this.locationId,
    required this.late,
    required this.expired,
    required this.readOnly,
    required this.onRewrite,
    this.places = const {},
    this.onMove,
  });

  final AssistantCommandOut row;
  final String locationId;
  final bool late;
  final bool expired;
  final bool readOnly;
  final VoidCallback onRewrite;
  final Map<String, String> places;
  final void Function(String locationId, String text)? onMove;

  @override
  ConsumerState<CommandReply> createState() => _CommandReplyState();
}

class _CommandReplyState extends ConsumerState<CommandReply> {
  bool _busy = false;
  bool _applying = false;
  int? _confirming; // the number of the change whose own button was pressed
  Object? _error;

  Future<void> _decide({bool apply = true, int? confirm}) async {
    final history = ref.read(assistantHistoryProvider(widget.locationId).notifier);
    final container = ProviderScope.containerOf(context, listen: false);
    final api = ref.read(apiProvider).assistant;
    setState(() {
      _busy = true;
      _applying = apply;
      _confirming = confirm;
      _error = null;
    });
    try {
      final row = confirm != null
          ? await api.confirmAssistantChange(commandId: widget.row.id, number: confirm)
          : apply
          ? await api.applyAssistantCommand(commandId: widget.row.id)
          : await api.dismissAssistantCommand(commandId: widget.row.id);
      history.remember(row);
      // Hours and handovers may have changed with it.
      if (apply) refreshManager(container);
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final row = widget.row;
    final status = row.status;
    if (status == AssistantCommandOutStatus.queued) {
      if (!widget.late) return const ChatTyping();
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Odpowiedź zajmuje więcej czasu niż zwykle.'),
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: () => ref.invalidate(assistantHistoryProvider(widget.locationId)),
            child: const Text('Sprawdź odpowiedź'),
          ),
        ],
      );
    }
    if (status == AssistantCommandOutStatus.failed || status == AssistantCommandOutStatus.unavailable) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Semantics(
            liveRegion: true,
            child: Text(
              status == AssistantCommandOutStatus.failed
                  ? 'Nie udało się przygotować odpowiedzi. Nic się nie zmieniło.'
                  : 'Asystent jest teraz niedostępny. Spróbuj później.',
            ),
          ),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: widget.readOnly ? null : widget.onRewrite, child: const Text('Wpisz ponownie')),
        ],
      );
    }
    final applied = status == AssistantCommandOutStatus.applied;
    final dismissed = status == AssistantCommandOutStatus.dismissed;
    final ready = status == AssistantCommandOutStatus.ready;
    // Hours and invitations do not depend on the period's agreements: publishing does not close such a plan.
    final closedProposal = ready && row.consumedAt != null && !row.outsideAgreements;
    final needsRefresh = ready && row.changes.isNotEmpty && widget.expired && !closedProposal;
    final disabled = widget.readOnly || _busy;
    final alone = row.toConfirm;
    final waits = !widget.expired && alone.any((change) => change.state == ToConfirmOutState.waiting);
    final children = <Widget>[
      if (row.reply != null && row.reply!.isNotEmpty) AnswerText(row.reply!),
      for (final sentence in row.already) Text(sentence),
      if (row.question != null && row.question!.isNotEmpty)
        Text(row.question!, style: const TextStyle(fontWeight: FontWeight.w600)),
      // The message is about another location of this manager: its chat opens with the same words in the field.
      if (row.otherLocation != null &&
          row.otherLocation!.id != widget.locationId &&
          widget.onMove != null &&
          widget.places.containsKey(row.otherLocation!.id))
        Align(
          alignment: Alignment.centerLeft,
          child: OutlinedButton(
            onPressed: () => widget.onMove!(row.otherLocation!.id, row.text),
            child: Text('Przejdź do rozmowy: ${widget.places[row.otherLocation!.id]}'),
          ),
        ),
      if (row.warnings.isNotEmpty && row.changes.isEmpty) _Warnings(row.warnings),
      if (row.changes.isNotEmpty)
        _Proposal(
          row: row,
          label: applied
              ? null
              : dismissed
              ? null
              : closedProposal
              ? 'Okres zamknięty'
              : needsRefresh
              ? 'Wygasła'
              : 'Do zatwierdzenia',
          applied: applied,
          dismissed: dismissed,
          footer: [
            if (closedProposal)
              const Text(
                'Grafik tego okresu został opublikowany. Ta propozycja nie została zatwierdzona.',
                style: _muted,
              ),
            if (needsRefresh) ...[
              const Text(
                'Propozycja wygasła po 24 godzinach. Wyślij polecenie ponownie, aby sprawdzić aktualne dane.',
                style: _muted,
              ),
              const SizedBox(height: 8),
              OutlinedButton(
                onPressed: widget.readOnly ? null : widget.onRewrite,
                child: const Text('Przygotuj ponownie'),
              ),
            ],
            if (row.canApply && ready && !needsRefresh && !closedProposal)
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  FilledButton.icon(
                    onPressed: disabled ? null : () => _decide(apply: true),
                    icon: const Icon(Icons.check, size: 18),
                    label: Text(_busy && _applying && _confirming == null ? 'Zapisuję…' : 'Zatwierdź zmiany'),
                  ),
                  TextButton(onPressed: disabled ? null : () => _decide(apply: false), child: const Text('Odrzuć')),
                ],
              ),
          ],
        ),
      if (alone.isNotEmpty)
        _ConfirmedAlone(
          changes: alone,
          dismissed: dismissed,
          expired: widget.expired,
          disabled: disabled,
          saving: _busy ? _confirming : null,
          onConfirm: (number) => _decide(confirm: number),
          // With other lines above, "Odrzuć" is next to "Zatwierdź zmiany".
          onDismiss: waits && ready && !row.canApply ? () => _decide(apply: false) : null,
        ),
      if (row.info.isNotEmpty && !widget.expired && !closedProposal) _Info(row.info),
      // The app's own sentences about what was saved and where to find it: the server words them for the phone,
      // one for each action of the plan.
      if (applied)
        for (final sentence in row.outcome)
          Text(sentence, style: const TextStyle(fontSize: 14, color: AppColors.prefer)),
      if (applied && row.runId != null) RunProgress(runId: row.runId!, locationId: widget.locationId),
      if (dismissed)
        for (final sentence in row.outcome) Text(sentence, style: _muted),
      if (row.effects.isNotEmpty)
        InlineFold(
          helper: true,
          summary: const Text('Porównanie z chwili przygotowania propozycji'),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [for (final effect in row.effects) Text('• $effect', style: _muted)],
          ),
        ),
      if ((row.reply ?? '').isEmpty &&
          (row.question ?? '').isEmpty &&
          row.changes.isEmpty &&
          alone.isEmpty &&
          !applied &&
          !dismissed)
        const Text('Nie mam jeszcze propozycji. Opisz dokładniej, co chcesz zmienić.', style: _muted),
      if (_error != null) InlineError(errorMessage(_error, networkProblem)),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (i, child) in children.indexed) ...[if (i > 0) const SizedBox(height: 12), child],
      ],
    );
  }
}

/// "Propozycja zmian": the numbered changes, what to watch out for and whether they were approved.
class _Proposal extends StatelessWidget {
  const _Proposal({
    required this.row,
    required this.label,
    required this.applied,
    required this.dismissed,
    required this.footer,
  });

  final AssistantCommandOut row;
  final String? label;
  final bool applied;
  final bool dismissed;
  final List<Widget> footer;

  @override
  Widget build(BuildContext context) {
    final Widget state = applied
        ? const Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.check, size: 16, color: AppColors.prefer),
              SizedBox(width: 4),
              Text(
                'Zatwierdzona',
                style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.prefer),
              ),
            ],
          )
        : dismissed
        ? const Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.close, size: 16, color: AppColors.inkMuted),
              SizedBox(width: 4),
              Text('Odrzucona', style: TextStyle(fontSize: 12, color: AppColors.inkMuted)),
            ],
          )
        : Text(label ?? '', style: const TextStyle(fontSize: 12, color: AppColors.inkMuted));
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.grid),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            color: AppColors.paper,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            child: Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 12,
              runSpacing: 4,
              children: [
                const Text('Propozycja zmian', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                state,
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final (i, change) in row.changes.indexed) ...[
                  if (i > 0) const SizedBox(height: 12),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      ExcludeSemantics(
                        child: Container(
                          width: 22,
                          height: 22,
                          margin: const EdgeInsets.only(top: 1),
                          alignment: Alignment.center,
                          decoration: const BoxDecoration(color: AppColors.accentSoft, shape: BoxShape.circle),
                          child: Text(
                            '${i + 1}',
                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.ink),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Text.rich(
                              TextSpan(
                                children: [
                                  if (change.title.isNotEmpty)
                                    TextSpan(
                                      text: '${change.title}: ',
                                      style: const TextStyle(fontWeight: FontWeight.w600),
                                    ),
                                  TextSpan(text: change.text),
                                ],
                              ),
                            ),
                            if (change.before.isNotEmpty) Text(change.before, style: _muted),
                          ],
                        ),
                      ),
                    ],
                  ),
                ],
                if (row.warnings.isNotEmpty) ...[const SizedBox(height: 16), _Warnings(row.warnings)],
              ],
            ),
          ),
          if (footer.isNotEmpty)
            DecoratedBox(
              decoration: const BoxDecoration(
                border: Border(top: BorderSide(color: AppColors.grid)),
              ),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: footer),
              ),
            ),
        ],
      ),
    );
  }
}

/// What was left out, will not work or has a cost: the only thing in the chat on yellow (docs/plan.md 105).
class _Warnings extends StatelessWidget {
  const _Warnings(this.warnings);

  final List<String> warnings;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: AppColors.preferNotSoft, borderRadius: BorderRadius.circular(AppRadius.md)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Padding(
            padding: EdgeInsets.only(top: 1),
            child: Icon(Icons.warning_amber_rounded, size: 18, color: AppColors.preferNot, semanticLabel: 'Uwaga'),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final (i, warning) in warnings.indexed) ...[
                  if (i > 0) const SizedBox(height: 8),
                  Text(warning, style: const TextStyle(fontSize: 14, color: AppColors.preferNot)),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// How the proposal will be saved and who will hear about it.
class _Info extends StatelessWidget {
  const _Info(this.info);

  final List<String> info;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text('Po zatwierdzeniu', style: _muted.copyWith(fontWeight: FontWeight.w600)),
        for (final sentence in info)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const SizedBox(
                  width: 16,
                  child: ExcludeSemantics(child: Text('•', style: _muted)),
                ),
                Expanded(child: Text(sentence, style: _muted)),
              ],
            ),
          ),
      ],
    );
  }
}

/// Changes "Zatwierdź zmiany" never saves (who manages a location…): each has a button that says what it does.
class _ConfirmedAlone extends StatelessWidget {
  const _ConfirmedAlone({
    required this.changes,
    required this.dismissed,
    required this.expired,
    required this.disabled,
    required this.saving,
    required this.onConfirm,
    required this.onDismiss,
  });

  final List<ToConfirmOut> changes;
  final bool dismissed;
  final bool expired;
  final bool disabled;
  final int? saving;
  final ValueChanged<int> onConfirm;
  final VoidCallback? onDismiss;

  @override
  Widget build(BuildContext context) {
    const line = Border(top: BorderSide(color: AppColors.grid));
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.grid),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            color: AppColors.paper,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            child: const Text('Do osobnego potwierdzenia', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
          ),
          for (final change in changes)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: const BoxDecoration(border: line),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(change.line),
                  if (change.before.isNotEmpty || change.after.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(
                      'Teraz: ${_value(change.before)}. Po zmianie: ${_value(change.after)}.',
                      style: const TextStyle(fontSize: 14),
                    ),
                  ],
                  const SizedBox(height: 8),
                  if (change.state == ToConfirmOutState.done)
                    Semantics(
                      liveRegion: true,
                      child: Text(change.saved, style: const TextStyle(fontSize: 14, color: AppColors.prefer)),
                    )
                  else if (change.state != ToConfirmOutState.waiting || expired)
                    Text(
                      dismissed ? 'Odrzucone.' : 'Nikt tego nie potwierdził na czas. Napisz polecenie jeszcze raz.',
                      style: _muted,
                    )
                  else
                    FilledButton(
                      onPressed: disabled ? null : () => onConfirm(change.number),
                      child: Text(saving == change.number ? 'Zapisuję…' : change.button),
                    ),
                ],
              ),
            ),
          if (onDismiss != null)
            Container(
              alignment: Alignment.centerLeft,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: const BoxDecoration(border: line),
              child: TextButton(onPressed: disabled ? null : onDismiss, child: const Text('Odrzuć')),
            ),
        ],
      ),
    );
  }

  static String _value(String text) => text.isEmpty ? 'brak' : text;
}

/// How long a run usually takes; after this the chat says it takes longer.
const _slowRun = Duration(minutes: 2);

final _generationRunProvider = FutureProvider.autoDispose.family<GenerationRunOut, String>((ref, runId) async {
  final scheduling = ref.watch(apiProvider).scheduling;
  final run = await readUntilDone(ref, () => scheduling.generationRun(runId: runId));
  if (!_ended(run)) askAgainIn(ref, const Duration(milliseconds: 1500));
  return run;
});

bool _ended(GenerationRunOut run) =>
    run.status == GenerationRunOutStatus.succeeded ||
    run.status == GenerationRunOutStatus.failed ||
    run.status == GenerationRunOutStatus.cancelled;

/// The schedule the assistant was asked to arrange (the website's `RunProgress`, compact): waiting, with "Anuluj";
/// then the result and the draft on the website.
class RunProgress extends ConsumerStatefulWidget {
  const RunProgress({super.key, required this.runId, required this.locationId});

  final String runId;
  final String locationId;

  @override
  ConsumerState<RunProgress> createState() => _RunProgressState();
}

class _RunProgressState extends ConsumerState<RunProgress> {
  bool _cancelling = false;
  bool _cancelled = false;
  Object? _cancelError;

  Future<void> _cancel() async {
    setState(() {
      _cancelling = true;
      _cancelError = null;
    });
    try {
      await ref.read(apiProvider).scheduling.cancelGenerationRun(runId: widget.runId);
      _cancelled = true;
    } catch (error) {
      // A 409 means the run ended a moment ago: the next answer shows its result.
      if (errorStatus(error) != 409 && mounted) setState(() => _cancelError = error);
    } finally {
      if (mounted) setState(() => _cancelling = false);
      ref.invalidate(_generationRunProvider(widget.runId));
    }
  }

  @override
  Widget build(BuildContext context) {
    final run = ref.watch(_generationRunProvider(widget.runId));
    final data = run.value;
    if (data == null && run.hasError) {
      return InlineError(errorMessage(run.error, 'Nie udało się sprawdzić, czy grafik jest już ułożony.'));
    }
    if (data == null || !_ended(data)) {
      final readOnly = managedCompany(ref.watch(sessionProvider))?.readOnly ?? true;
      final slow = data != null && ref.read(clockProvider)().difference(data.createdAt) > _slowRun;
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Semantics(
                  liveRegion: true,
                  child: Text(
                    _cancelling
                        ? 'Anuluję…'
                        : data?.status == GenerationRunOutStatus.running
                        ? 'Układam grafik…'
                        : 'Grafik czeka w kolejce…',
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                ),
              ),
              if (!readOnly)
                TextButton(onPressed: _cancelling || _cancelled ? null : _cancel, child: const Text('Anuluj')),
            ],
          ),
          if (slow && !_cancelling)
            const Text(
              'Trwa dłużej niż zwykle. Możesz poczekać albo nacisnąć „Anuluj” i spróbować za chwilę.',
              style: _muted,
            ),
          if (_cancelError != null) InlineError(errorMessage(_cancelError, networkProblem)),
        ],
      );
    }
    if (data.status == GenerationRunOutStatus.cancelled) {
      return const Text('Anulowane. Nic się nie zmieniło.', style: TextStyle(fontWeight: FontWeight.w600));
    }
    if (data.status == GenerationRunOutStatus.failed) {
      return Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(color: AppColors.cannotSoft, borderRadius: BorderRadius.circular(AppRadius.sm)),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Nie udało się ułożyć grafiku.',
              style: TextStyle(fontWeight: FontWeight.w600, color: AppColors.cannot),
            ),
            for (final line in data.error.split('\n'))
              if (line.isNotEmpty) Text(line, style: const TextStyle(color: AppColors.cannot)),
          ],
        ),
      );
    }
    final version = data.versions.firstOrNull;
    final holes = version?.scores.holes ?? 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Grafik ułożony${holes > 0 ? ', ale bez obsady: ${shiftsWords(holes)}.' : '.'}',
          style: const TextStyle(fontWeight: FontWeight.w600),
        ),
        const SizedBox(height: 8),
        WebsiteButton(path: '/kierownik/lokal/${widget.locationId}/grafik', label: 'Zobacz szkic na stronie'),
      ],
    );
  }
}
