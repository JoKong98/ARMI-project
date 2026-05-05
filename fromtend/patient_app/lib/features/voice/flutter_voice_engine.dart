import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_to_text.dart';

import 'armi_voice_engine.dart';

/// speech_to_text / flutter_tts 패키지를 사용하는 폴백 엔진.
///
/// [NativeAndroidVoiceEngine]을 사용할 수 없는 환경이나 테스트 목적으로 사용한다.
class FlutterVoiceEngine implements ArmiVoiceEngine {
  FlutterVoiceEngine();

  final SpeechToText _stt = SpeechToText();
  final FlutterTts _tts = FlutterTts();

  bool _sttAvailable = false;
  String? _latestText;
  Completer<String?>? _listenCompleter;

  void _onSttStatus(String status) {
    debugPrint('[FlutterVoiceEngine] STT status: $status');
    if ((status == 'done' || status == 'notListening') &&
        _listenCompleter != null &&
        !_listenCompleter!.isCompleted) {
      _listenCompleter!.complete(_latestText);
    }
  }

  @override
  Future<void> initialize() async {
    try {
      await _tts.setLanguage('ko-KR');
      await _tts.setSpeechRate(0.45);
      await _tts.setPitch(1.0);
      await _tts.setVolume(1.0);
      await _tts.awaitSpeakCompletion(true);
    } catch (e) {
      debugPrint('[FlutterVoiceEngine] TTS init error: $e');
    }

    try {
      _sttAvailable = await _stt.initialize(
        onStatus: _onSttStatus,
        onError: (error) =>
            debugPrint('[FlutterVoiceEngine] STT error: ${error.errorMsg}'),
      );
    } catch (e) {
      debugPrint('[FlutterVoiceEngine] STT init error: $e');
      _sttAvailable = false;
    }
  }

  @override
  Future<void> speak(String text) async {
    try {
      await _tts.stop();
      await _tts.speak(text);
    } catch (e) {
      debugPrint('[FlutterVoiceEngine] speak error: $e');
    }
  }

  @override
  Future<String?> listenOnce({
    String localeId = 'ko-KR',
    Duration listenFor = const Duration(seconds: 8),
  }) async {
    if (!_sttAvailable) return null;

    _latestText = null;
    _listenCompleter = Completer<String?>();

    try {
      await _stt.listen(
        onResult: (result) {
          if (result.recognizedWords.trim().isNotEmpty) {
            _latestText = result.recognizedWords.trim();
          }
          if (result.finalResult &&
              _listenCompleter != null &&
              !_listenCompleter!.isCompleted) {
            _listenCompleter!.complete(_latestText);
          }
        },
        localeId: localeId,
        listenFor: listenFor,
        pauseFor: const Duration(seconds: 4),
      );
    } catch (e) {
      debugPrint('[FlutterVoiceEngine] listen error: $e');
      if (_listenCompleter != null && !_listenCompleter!.isCompleted) {
        _listenCompleter!.complete(null);
      }
    }

    final result = await _listenCompleter!.future.timeout(
      listenFor + const Duration(seconds: 3),
      onTimeout: () => _latestText,
    );

    _listenCompleter = null;
    _latestText = null;
    return result;
  }

  @override
  Future<void> stop() async {
    try {
      await _stt.stop();
    } catch (_) {}
    try {
      await _tts.stop();
    } catch (_) {}
    if (_listenCompleter != null && !_listenCompleter!.isCompleted) {
      _listenCompleter!.complete(_latestText);
    }
  }

  @override
  Future<void> dispose() async {
    await stop();
  }
}
