/// The assistant's answer is plain text; its lists are lines that start with "- " or "1. " (docs/plan.md 104). The
/// same rules as on the website (`frontend/src/lib/answer-text.ts`).
sealed class AnswerBlock {
  const AnswerBlock();
}

/// A paragraph. [hint]: "Sprawdzisz to w „Grafik”." on a line of its own: where to look, not a part of the answer.
class AnswerWords extends AnswerBlock {
  const AnswerWords(this.text, {this.hint = false});

  final String text;
  final bool hint;
}

/// A list: the day or the person an item is about ('' = none) and the rest.
class AnswerList extends AnswerBlock {
  AnswerList();

  final List<({String label, String text})> items = [];
}

/// What to do, one step after another.
class AnswerSteps extends AnswerBlock {
  AnswerSteps();

  final List<String> items = [];
}

final _item = RegExp(r'^[-–—•*]\s+(\S.*)$');
final _step = RegExp(r'^(\d{1,2})[.)]\s+(\S.*)$');

/// "sob. 2.01: 14:00–21:00", "wt. 5.01, 6:00–14:00: Ewa": up to the first colon with a space after it.
final _label = RegExp(r'^(.{1,80}?):\s+(\S.*)$');
final _hint = RegExp(
  r'^(?=\S)(?:(?:Sprawdzisz|Zobaczysz|Znajdziesz) (?:to|je|ją|go) w [^.]+\.?)?\s*(?:\(Zakres: [^()]*\)\.?)?$',
);

/// The lines of an answer as what they are, in their order.
List<AnswerBlock> answerBlocks(String answer) {
  final blocks = <AnswerBlock>[];
  for (final line in answer.split('\n').map((part) => part.trim())) {
    if (line.isEmpty) continue;
    final last = blocks.lastOrNull;
    final item = _item.firstMatch(line)?[1];
    final step = _step.firstMatch(line);
    final number = step == null ? 0 : int.parse(step[1]!);
    if (item != null) {
      final labelled = _label.firstMatch(item);
      final list = last is AnswerList ? last : AnswerList();
      if (last is! AnswerList) blocks.add(list);
      list.items.add(labelled == null ? (label: '', text: item) : (label: labelled[1]!, text: labelled[2]!));
    } else if (step != null && last is AnswerSteps && number == last.items.length + 1) {
      last.items.add(step[2]!);
    } else if (step != null && number == 1) {
      blocks.add(AnswerSteps()..items.add(step[2]!));
    } else {
      blocks.add(AnswerWords(line, hint: _hint.hasMatch(line)));
    }
  }
  return blocks;
}
