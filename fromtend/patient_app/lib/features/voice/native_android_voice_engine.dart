import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'armi_voice_engine.dart';

/// Android 네이티브 SpeechRecognizer + TextToSpeech를 MethodChannel로 연결한 엔진.
///
/// Channel: armi/native_voice
/// Android 이외 플랫폼에서는 각 메서드가 즉시 반환(no-op)된다.
class NativeAndroidVoiceEngine implements ArmiVoiceEngine {
  static const MethodChannel _channel = MethodChannel('armi/native_voice');

  @override
  Future<void> initialize() async {
    if (!Platform.isAndroid) {
      debugPrint('[NativeAndroidVoiceEngine] non-Android: initialize skipped');
      return;
    }
    await _channel.invokeMethod<void>('initializeVoice');
  }

  @override
  Future<void> speak(String text) async {
    if (!Platform.isAndroid) {
      debugPrint('[NativeAndroidVoiceEngine] non-Android: speak skipped');
      return;
    }
    await _channel.invokeMethod<void>('speak', {'text': text});
  }

  @override
  Future<String?> listenOnce({
    String localeId = 'ko-KR',
    Duration listenFor = const Duration(seconds: 8),
  }) async {
    if (!Platform.isAndroid) {
      debugPrint('[NativeAndroidVoiceEngine] non-Android: listenOnce skipped');
      return null;
    }
    final normalizedLocale = localeId.replaceAll('_', '-');
    final result = await _channel.invokeMethod<String>('listenOnce', {
      'localeId': normalizedLocale,
      'listenForMs': listenFor.inMilliseconds,
    });
    return result;
  }

  @override
  Future<void> stop() async {
    if (!Platform.isAndroid) return;
    await _channel.invokeMethod<void>('stopVoice');
  }

  @override
  Future<void> dispose() async {
    if (!Platform.isAndroid) return;
    await _channel.invokeMethod<void>('disposeVoice');
  }
}
