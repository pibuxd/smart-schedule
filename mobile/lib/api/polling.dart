import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'errors.dart';

/// How long a read that waits for something rests after it got no answer (the quick retries of `retryDelay` over).
const askAgainAfter = Duration(seconds: 10);

/// A read that is asked again and again while a screen waits for something: the assistant's answer, a schedule being
/// arranged. No network or a restarting server only puts the next question off; without that, one longer break would
/// end the asking and the screen would wait for ever.
Future<T> readUntilDone<T>(Ref ref, Future<T> Function() read) async {
  try {
    return await read();
  } on DioException catch (error) {
    final status = errorStatus(error);
    if (ref.mounted && (status == null || status >= 500)) askAgainIn(ref, askAgainAfter);
    rethrow;
  }
}

/// Reads the provider again after [delay], unless it was read again or left before.
void askAgainIn(Ref ref, Duration delay) {
  final timer = Timer(delay, ref.invalidateSelf);
  ref.onDispose(timer.cancel);
}
