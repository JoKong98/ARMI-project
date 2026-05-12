/// 음성 기능 관련 피처 플래그.
///
/// 기능이 안정화되면 해당 플래그를 true로 전환한다.
class VoiceFeatureFlags {
  VoiceFeatureFlags._();

  /// Native 발화자 검증(Android Kotlin 브리지)을 사용할지 여부.
  /// false = 기존 Flutter PoC(speaker_verification_service.dart) 유지
  static const bool useNativeSpeakerVerification = false;

  /// 디버그 빌드에서 Native 오디오 캡처 테스트를 실행할지 여부.
  /// true = _runNativeBridgeTest() 내 오디오 캡처 2초 녹음 → 중지 → 메타 로그 수행
  static const bool runNativeAudioCaptureDebugTest = false;

  /// 디버그 빌드에서 실제 임베딩 기반 등록/검증 테스트를 실행할지 여부.
  /// true = 2회 캡처(등록/검증) → cosine similarity → 결과 로그 수행
  static const bool runNativeEmbeddingDebugTest = false;
}
