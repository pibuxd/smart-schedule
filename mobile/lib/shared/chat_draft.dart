import 'package:material_ui/material_ui.dart';
import 'package:uuid/uuid.dart';

/// One logical send, including retries after the chat is reopened or a response is lost.
class ChatDraft extends TextEditingController {
  ({String text, String id})? _attempt;

  String messageId(String message) {
    final attempt = _attempt;
    if (attempt != null && attempt.text == message) return attempt.id;
    final id = const Uuid().v4();
    _attempt = (text: message, id: id);
    return id;
  }

  void delivered(String id) {
    final attempt = _attempt;
    if (attempt == null || attempt.id != id) return;
    _attempt = null;
    if (text.trim() == attempt.text) clear();
  }

  @override
  void dispose() {
    _attempt = null;
    super.dispose();
  }
}
