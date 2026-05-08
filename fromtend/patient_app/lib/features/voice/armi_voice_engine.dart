/// 음성 엔진 추상 인터페이스.
///
/// Android 네이티브 엔진([NativeAndroidVoiceEngine])과
/// Flutter 패키지 기반 폴백 엔진([FlutterVoiceEngine])이 이 인터페이스를 구현한다.
abstract class ArmiVoiceEngine {
  /// 엔진 초기화 (TTS + STT 모두 초기화).
  Future<void> initialize();

  /// 텍스트를 읽어준다. TTS 완료 후 Future가 완료된다.
  Future<void> speak(String text);

  /// 음성 인식을 시작하여 최종 인식 결과를 반환한다.
  ///
  /// 인식 실패·무음·타임아웃이면 null을 반환한다.
  Future<String?> listenOnce({
    String localeId = 'ko-KR',
    Duration listenFor = const Duration(seconds: 8),
  });

  /// 현재 진행 중인 TTS 또는 STT를 중단한다.
  Future<void> stop();

  /// 리소스를 해제한다.
  Future<void> dispose();
}
