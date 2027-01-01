import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../shared/chat_draft.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../schedule/schedule_data.dart';
import 'about_requests.dart';
import 'chat_parts.dart';
import 'chat_start.dart';
import 'days_to_mark.dart';
import 'leave_to_ask.dart';
import 'request_status.dart';
import 'request_words.dart';
import 'requests_data.dart';
import 'shifts_to_give.dart';
import 'shifts_to_take.dart';

const _muted = TextStyle(fontSize: 14, color: AppColors.inkMuted);

/// The conversation (the website's `RequestsChat`): every message with the assistant's answer, newest at the bottom,
/// and the field to write. The message being written lives outside ([draft]), so leaving the chat does not lose it.
class RequestsChat extends ConsumerStatefulWidget {
  const RequestsChat({
    super.key,
    required this.companyId,
    required this.scope,
    required this.assistantReads,
    required this.only,
    required this.draft,
    this.readOnly = false,
  });

  final String companyId;
  final ChatScope scope;
  final bool assistantReads;

  /// "w grudniu": the month (or days of the period) of this chat, for "Tylko w grudniu" / "Na stałe".
  final String only;

  /// The field's text, kept by the caller for this conversation (not disposed here).
  final ChatDraft draft;

  /// The company's access has expired: the conversation can be read, but nothing written.
  final bool readOnly;

  @override
  ConsumerState<RequestsChat> createState() => _RequestsChatState();
}

class _RequestsChatState extends ConsumerState<RequestsChat> {
  TextEditingController get _text => widget.draft;
  final _feed = ScrollController();
  final _field = FocusNode();

  bool _creating = false;
  bool _updating = false;
  bool _marking = false;
  bool _deleting = false;
  String? _removing;
  Object? _error;

  RequestsKey get _key => requestsKey(widget.companyId, widget.scope);

  @override
  void dispose() {
    _feed.dispose();
    _field.dispose();
    super.dispose();
  }

  /// Runs one change, then waits for the fresh list, so a card never shows its old state after the button. When the
  /// chat was closed before the server answered, the other screens are still told (the calendar after "Zaznacz").
  Future<bool> _change(Future<void> Function() call, void Function(bool busy) busy, {bool calendar = false}) async {
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      busy(true);
      _error = null;
    });
    try {
      await call();
      refreshAfterRequest(container, calendar: calendar);
      if (!mounted) return true;
      try {
        await ref.read(myRequestsProvider(_key).future);
      } catch (_) {
        // The list shows its own error.
      }
      return true;
    } catch (error) {
      if (mounted) setState(() => _error = error);
      return false;
    } finally {
      if (mounted) setState(() => busy(false));
    }
  }

  void _toBottom() {
    if (_feed.hasClients) _feed.jumpTo(0);
  }

  /// An example from the empty chat: written in the field, for the person to end and send.
  void _start(String text) {
    _text.value = TextEditingValue(
      text: text,
      selection: TextSelection.collapsed(offset: text.length),
    );
    _field.requestFocus();
  }

  Future<void> _send() async {
    final draft = widget.draft;
    final text = draft.text.trim();
    if (text.isEmpty || _creating) return;
    final id = draft.messageId(text);
    final scope = widget.scope;
    final sent = await _change(
      () => ref
          .read(apiProvider)
          .availability
          .createMyRequest(
            body: RequestIn(
              clientMessageId: id,
              companyId: widget.companyId,
              periodId: scope.periodId,
              month: scope.periodId == null ? scope.month : null,
              text: text,
            ),
          ),
      (busy) => _creating = busy,
    );
    if (!sent) return;
    // Also when the chat was closed meanwhile: the draft is kept outside it and must not be sent twice. Text written
    // after the message went (in a chat opened again) stays.
    draft.delivered(id);
    if (mounted) _toBottom();
  }

  Future<void> _update(MyRequestOut request, RequestChangeIn change) => _change(
    () => ref.read(apiProvider).availability.updateMyRequest(requestId: request.id, body: change),
    (busy) => _updating = busy,
  );

  Future<void> _remove(MyRequestOut request) async {
    await _change(
      () => ref.read(apiProvider).availability.deleteMyRequest(requestId: request.id),
      (busy) => _deleting = busy,
    );
    if (mounted) setState(() => _removing = null);
  }

  /// "Zapisz w kalendarzu": the same save as a tap in the calendar, so "Kiedy mogę" shows it too.
  Future<void> _markCannot(CannotMarkOut mark) => _change(
    () => ref
        .read(apiProvider)
        .availability
        .saveMyCalendar(
          body: CalendarIn(companyId: widget.companyId, days: markedDays(mark)),
        ),
    (busy) => _marking = busy,
    calendar: true,
  );

  /// What the assistant prepared for one message; the button of each does it.
  List<Widget> _cards(MyRequestOut request) {
    final companyId = widget.companyId;
    final readOnly = widget.readOnly;
    return [
      if (request.hoursReports?.isNotEmpty ?? false) HoursProposals(request: request, readOnly: readOnly),
      if (request.giveAway case final shifts? when shifts.isNotEmpty) ShiftsToGive(shifts: shifts, readOnly: readOnly),
      if (request.takeShifts case final shifts? when shifts.isNotEmpty)
        ShiftsToTake(shifts: shifts, readOnly: readOnly),
      if (request.calendarMarks case final marks?) DaysToMark(companyId: companyId, marks: marks, readOnly: readOnly),
      if (request.leaveAsk case final leave?) LeaveToAsk(companyId: companyId, leave: leave, readOnly: readOnly),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final requests = ref.watch(myRequestsProvider(_key));
    final all = requests.value;
    final editable = widget.scope.editable;
    final assistantReads = widget.assistantReads;
    // Lasting requests from earlier months belong to those months' chats ("Twoje prośby" lists them here too).
    final list = (all ?? const <MyRequestOut>[]).where((request) => !isCarried(request)).toList();
    // A question the assistant still remembers waits for an answer: the next message may be it.
    final asking = list.any((request) => request.canAnswer);
    // The list is asked for again while a fresh message is being read, so this is read anew after `readingTime` too.
    final now = ref.read(clockProvider)();

    final Widget feed;
    if (all == null) {
      feed = SingleChildScrollView(
        padding: columnPadding(context, top: gutter, bottom: gutter),
        child: requests.hasError
            ? ErrorView(
                errorMessage(requests.error, 'Nie udało się wczytać rozmowy. Sprawdź internet i spróbuj jeszcze raz.'),
                onRetry: () => ref.invalidate(myRequestsProvider(_key)),
              )
            : const LoadingView('Wczytuję rozmowę…'),
      );
    } else if (list.isEmpty) {
      feed = ListView(
        padding: columnPadding(context, top: gutter, bottom: gutter),
        children: [ChatStart(assistantReads: assistantReads, onStart: editable ? _start : null)],
      );
    } else {
      // Upside down, so the chat opens at the newest message and stays there while answers grow.
      feed = Semantics(
        label: 'Twoje prośby o grafiku',
        container: true,
        child: ListView.separated(
          controller: _feed,
          reverse: true,
          padding: columnPadding(context, top: gutter, bottom: gutter),
          itemCount: list.length,
          separatorBuilder: (context, _) => const SizedBox(height: 24),
          itemBuilder: (context, index) {
            final request = list[list.length - 1 - index];
            return _Exchange(
              key: ValueKey(request.id),
              request: request,
              assistantReads: assistantReads,
              status: RequestStatus(
                request: request,
                cards: _cards(request),
                editable: editable && !request.closed && request.status != MyRequestOutStatus.superseded,
                waiting: editable && !request.closed && request.canAnswer,
                busy: _updating,
                marking: _marking,
                only: widget.only,
                late: now.difference(request.createdAt) >= readingTime,
                onCheck: () => ref.invalidate(myRequestsProvider(_key)),
                actions: RequestActions(
                  rewrite: (text) => _update(request, RequestChangeIn(text: text)),
                  toManager: () => _update(request, const RequestChangeIn(understood: false)),
                  markCannot: _markCannot,
                  setLasting: (lasting) => _update(request, RequestChangeIn(lasting: lasting)),
                ),
              ),
              remove: editable && !request.closed && !isSaved(request)
                  ? RemoveControl(
                      inChat: true,
                      asking: _removing == request.id,
                      busy: _deleting,
                      onAsk: () => setState(() => _removing = request.id),
                      onCancel: () => setState(() => _removing = null),
                      onRemove: () => _remove(request),
                    )
                  : null,
            );
          },
        ),
      );
    }

    return ChatColumn(
      feed: feed,
      panel: [
        if (_error != null) ...[InlineError(errorMessage(_error, networkProblem)), const SizedBox(height: 8)],
        if (editable)
          ChatComposer(
            controller: _text,
            focusNode: _field,
            onSend: _send,
            label: assistantReads ? 'Twoja wiadomość' : 'Twoja prośba',
            sendLabel: 'Wyślij',
            placeholder: asking
                ? 'Odpowiedz asystentowi…'
                : assistantReads
                ? 'Zapytaj albo opisz prośbę…'
                : 'Opisz swoją prośbę…',
            disabled: all == null,
            sending: _creating,
            footer: assistantReads ? null : 'Wiadomość dla kierownika.',
          )
        else
          Text(
            widget.readOnly
                ? 'Firma ma teraz wstrzymany dostęp do aplikacji, więc nie napiszesz nowej prośby. Jeśli coś '
                      'się zmieniło, porozmawiaj z kierownikiem.'
                : 'Prośby na ten okres są już zamknięte. Jeśli coś się zmieniło, porozmawiaj z kierownikiem.',
            style: _muted,
          ),
        // Who reads the messages stays one tap away under the field, as on the website.
        const SizedBox(height: 4),
        Align(
          alignment: Alignment.centerLeft,
          child: AboutRequests(assistantReads: assistantReads, monthly: widget.scope.periodId == null),
        ),
      ],
    );
  }
}

/// Under a message: what became of it. An answer right below speaks for itself.
String _savedAs(MyRequestOut request, bool assistantReads) => switch (request.status) {
  MyRequestOutStatus.answered => '',
  MyRequestOutStatus.superseded => 'Historia prośby',
  MyRequestOutStatus.rejected => 'Odrzucona',
  MyRequestOutStatus.new2 when assistantReads => 'Wysłane',
  _ => 'Zapisane w Twoich prośbach',
};

/// One message with what became of it: my words, a line saying where they went, and the assistant's answer.
class _Exchange extends StatelessWidget {
  const _Exchange({
    super.key,
    required this.request,
    required this.assistantReads,
    required this.status,
    required this.remove,
  });

  final MyRequestOut request;
  final bool assistantReads;
  final Widget status;
  final Widget? remove;

  @override
  Widget build(BuildContext context) {
    final state = request.status;
    final where = _savedAs(request, assistantReads);
    final fromAssistant =
        state == MyRequestOutStatus.interpreted ||
        state == MyRequestOutStatus.answered ||
        (state == MyRequestOutStatus.new2 && assistantReads);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ChatMessage(mine: true, at: request.createdAt, child: Text(request.text)),
        if (where.isNotEmpty || remove != null)
          Align(
            alignment: Alignment.centerRight,
            child: Wrap(
              alignment: WrapAlignment.end,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 8,
              children: [
                if (where.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Text(where, style: const TextStyle(fontSize: 13, color: AppColors.inkMuted)),
                  ),
                ?remove,
              ],
            ),
          ),
        const SizedBox(height: 4),
        if (fromAssistant)
          ChatMessage(mine: false, child: status)
        else
          Container(
            padding: const EdgeInsets.only(left: 12),
            decoration: const BoxDecoration(
              border: Border(left: BorderSide(color: AppColors.line, width: 2)),
            ),
            child: status,
          ),
      ],
    );
  }
}
