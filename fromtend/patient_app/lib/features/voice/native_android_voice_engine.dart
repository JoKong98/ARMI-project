import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'armi_voice_engine.dart';

/// Android 네이티브 SpeechRecognizer + Android TextToSpeech를 사용하는 음성 엔진.
///
/// - TTS: Android 네이티브 TextToSpeech (MethodChannel)
/// - STT: Android 네이티브 SpeechRecognizer (MethodChannel)
/// Android 이외 플랫폼에서는 각 메서드가 즉시 반환(no-op)된다.
class NativeAndroidVoiceEngine implements ArmiVoiceEngine {
  static const MethodChannel _channel = MethodChannel('armi/native_voice');

  Uint8List? _lastListenAudioBytes;

  /// 마지막 listenOnce 세션의 오디오 바이트 (한 번만 읽을 수 있음).
  /// 기기가 onBufferReceived 를 지원하지 않으면 null.
  Uint8List? consumeLastListenAudioBytes() {
    final bytes = _lastListenAudioBytes;
    _lastListenAudioBytes = null;
    return bytes;
  }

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
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>('listenOnce', {
      'localeId': normalizedLocale,
      'listenForMs': listenFor.inMilliseconds,
    });
    if (raw == null) return null;

    final text = raw['text'] as String?;
    final dynamic rawBytes = raw['audioBytes'];
    _lastListenAudioBytes = rawBytes is Uint8List ? rawBytes : null;

    debugPrint(
      '[NativeAndroidVoiceEngine] listenOnce text=$text '
      'audioBytes=${_lastListenAudioBytes?.length ?? 0}',
    );
    return text;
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
