import 'package:material_ui/material_ui.dart';

import '../api/errors.dart';
import 'theme.dart';

/// After a change refused because someone else was first (404, 409), [reread] brings the list as it is now. When the
/// [row] that was tapped is not in it any more, its own error went away with it and the tap would look like a success:
/// the reason then shows at the bottom of the screen.
Future<void> tellIfGone(
  ScaffoldMessengerState messenger,
  State row,
  Object error,
  Future<Object?> Function() reread,
) async {
  if (!const [404, 409].contains(errorStatus(error))) return;
  try {
    await reread();
  } catch (_) {
    return;
  }
  await WidgetsBinding.instance.endOfFrame;
  if (row.mounted || !messenger.mounted) return;
  messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(errorMessage(error, networkProblem)),
        backgroundColor: AppColors.cannot,
        behavior: SnackBarBehavior.floating,
        duration: const Duration(seconds: 8),
      ),
    );
}
