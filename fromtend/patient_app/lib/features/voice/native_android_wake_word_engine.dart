import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'armi_wake_word_engine.dart';

/// Android 네이티브 SpeechRecognizer 기반 Wake Word 엔진.
///
/// MethodChannel  : armi/wake_word  (start / pause / resume / stop)
/// EventChannel   : armi/wake_word_events  (감지 이벤트 스트림)
///
/// 생명주기 매핑:
///  [startListening] → 서비스 미기동 시 startWakeWord (서비스 기동 + 루프 시작),
///                     서비스 기동 중이면 resumeWakeWord (루프만 재개)
///  [stopListening]  → pauseWakeWord (서비스 유지, 루프 일시 정지)
///  [dispose]        → stopWakeWord  (서비스 종료 + 루프 완전 해제)
class NativeAndroidWakeWordEngine implements ArmiWakeWordEngine {
  static const _methodChannel = MethodChannel('armi/wake_word');
  static const _eventChannel = EventChannel('armi/wake_word_events');

  bool _isListening = false;
  bool _serviceStarted = false;

  StreamSubscription<dynamic>? _subscription;
  Future<void> Function()? _onWakeWordDetected;

  String? _lastDetectedCommandText;

  /// 마지막으로 감지된 commandText를 소비하고 반환한다 (한 번만 읽을 수 있음).
  String? consumeLastDetectedCommandText() {
    final value = _lastDetectedCommandText?.trim();
    _lastDetectedCommandText = null;
    return (value != null && value.isNotEmpty) ? value : null;
  }

  /// 웨이크워드 발화 중 캡처된 PCM 16-bit 오디오 바이트 (한 번만 읽을 수 있음).
  /// Android SpeechRecognizer의 onBufferReceived 가 지원되지 않는 기기에서는 null.
  Uint8List? _lastDetectedAudioBytes;

  Uint8List? consumeLastDetectedAudioBytes() {
    final bytes = _lastDetectedAudioBytes;
    _lastDetectedAudioBytes = null;
    return bytes;
  }

  @override
  bool get isListening => _isListening;

  @override
  Future<void> initialize() async {
    // 서비스는 startListening 시점에 기동하므로 여기서는 아무것도 하지 않는다.
  }

  @override
  Future<void> startListening({
    required Future<void> Function() onWakeWordDetected,
  }) async {
    _onWakeWordDetected = onWakeWordDetected;
    _isListening = true;

    if (_serviceStarted) {
      // 서비스는 살아있으므로 루프만 재개
      await _methodChannel.invokeMethod<void>('resumeWakeWord');
    } else {
      // EventChannel 구독 시작
      _subscription = _eventChannel.receiveBroadcastStream().listen(
        _handleEvent,
        onError: (Object err) {
          // 채널 에러는 무시 — 루프가 자동으로 재시작함
        },
      );
      await _methodChannel.invokeMethod<void>('startWakeWord');
      _serviceStarted = true;
    }
  }

  @override
  Future<void> stopListening() async {
    _isListening = false;
    if (_serviceStarted) {
      await _methodChannel.invokeMethod<void>('pauseWakeWord');
    }
  }

  @override
  Future<void> dispose() async {
    _isListening = false;
    _serviceStarted = false;
    _onWakeWordDetected = null;

    await _subscription?.cancel();
    _subscription = null;

    await _methodChannel.invokeMethod<void>('stopWakeWord');
  }

  /// EventChannel로 수신한 이벤트를 파싱한다.
  /// - Map 형식: { type, text, wakeWord, commandText }
  /// - String 형식: 구버전 호환 (commandText=null 처리)
  void _handleEvent(dynamic event) {
    if (!_isListening) return;

    if (event is Map) {
      final commandText = event['commandText'] as String?;
      _lastDetectedCommandText =
          (commandText != null && commandText.isNotEmpty) ? commandText : null;

      // PCM 오디오 바이트 (Kotlin ByteArray → Dart Uint8List)
      final dynamic rawBytes = event['audioBytes'];
      _lastDetectedAudioBytes = rawBytes is Uint8List ? rawBytes : null;

      debugPrint(
        '[ARMI WakeWord] detected commandText=$_lastDetectedCommandText '
        'audioBytes=${_lastDetectedAudioBytes?.length ?? 0}',
      );
    } else {
      // String "wakeWord" — 구버전 호환
      _lastDetectedCommandText = null;
      _lastDetectedAudioBytes = null;
      debugPrint('[ARMI WakeWord] detected (legacy string event)');
    }

    unawaited(_onWakeWordDetected?.call() ?? Future<void>.value());
  }
}
