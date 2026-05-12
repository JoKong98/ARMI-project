/// 음성 기능 관련 피처 플래그.
///
/// 기능이 안정화되면 해당 플래그를 true로 전환한다.
class VoiceFeatureFlags {
  VoiceFeatureFlags._();

  /// Native 발화자 검증(Android Kotlin 브리지)을 사용할지 여부.
  /// false = 기존 Flutter PoC(speaker_verification_service.dart) 유지
  static const bool useNativeSpeakerVerification = false;
}
