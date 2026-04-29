/// 메인 진입 전 온보딩/환자 등록 화면 전용 공통 스케일.
/// 첫 등록 화면 기준 타이포를 20% 줄여 전 화면에 동일 적용하고,
/// 캐릭터는 기존 대비 40% 키운 값을 공통 기준으로 사용한다.
class OnboardingMetrics {
  const OnboardingMetrics({
    required this.characterSize,
    required this.characterScale,
    required this.titleSize,
    required this.subtitleSize,
    required this.bodySize,
  });

  final double characterSize;
  final double characterScale;
  final double titleSize;
  final double subtitleSize;
  final double bodySize;

  factory OnboardingMetrics.fromHeight(double h) {
    return OnboardingMetrics(
      characterSize: h * 0.36,
      characterScale: 1.4,
      titleSize: h * 0.08,
      subtitleSize: h * 0.0496,
      bodySize: h * 0.0416,
    );
  }
}
