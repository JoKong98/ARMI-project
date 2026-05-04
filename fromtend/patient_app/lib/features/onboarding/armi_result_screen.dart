import 'dart:math' show min;

import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../screens/patient_tesseract_home_screen.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import 'armi_voice_screen.dart';
import 'onboarding_metrics.dart';
import 'onboarding_reveal_line.dart';
import 'toss_page_route.dart';

class ArmiResultScreen extends StatefulWidget {
  const ArmiResultScreen({
    super.key,
    required this.success,
    this.name = '',
  });

  final bool success;
  final String name;

  @override
  State<ArmiResultScreen> createState() => _ArmiResultScreenState();
}

class _ArmiResultScreenState extends State<ArmiResultScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;
  late final Animation<double> _fade;
  late final Animation<double> _scale;

  @override
  void initState() {
    super.initState();

    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 650),
    );

    _fade = CurvedAnimation(parent: _ctrl, curve: Curves.easeOut);

    _scale = Tween<double>(begin: 0.88, end: 1.0).animate(
      CurvedAnimation(parent: _ctrl, curve: Curves.easeOutBack),
    );

    _ctrl.forward();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  void _proceed() {
    Navigator.of(context).pushAndRemoveUntil(
      TossPageRoute(page: const PatientTesseractHomeScreen()),
      (_) => false,
    );
  }

  void _retry() {
    Navigator.of(context).pushReplacement(
      TossPageRoute(page: const ArmiVoiceScreen()),
    );
  }

  void _goHome() {
    Navigator.of(context).popUntil((r) => r.isFirst);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (ctx, c) {
            final w = c.maxWidth;
            final h = c.maxHeight;

            final metrics = OnboardingMetrics.fromHeight(h);

            // 웰컴/음성 화면과 동일한 기준:
            // 메인 페이지급 테서렉트 존재감을 유지한다.
            final avatarSize = min(w * 0.62, h * 0.88).clamp(220.0, 820.0);

            return FadeTransition(
              opacity: _fade,
              child: ScaleTransition(
                scale: _scale,
                child: widget.success
                    ? _SuccessBody(
                        w: w,
                        h: h,
                        metrics: metrics,
                        avatarSize: avatarSize,
                        name: widget.name,
                        onProceed: _proceed,
                      )
                    : _FailureBody(
                        w: w,
                        h: h,
                        metrics: metrics,
                        avatarSize: avatarSize,
                        onRetry: _retry,
                        onHome: _goHome,
                      ),
              ),
            );
          },
        ),
      ),
    );
  }
}

class _SuccessBody extends StatelessWidget {
  const _SuccessBody({
    required this.w,
    required this.h,
    required this.metrics,
    required this.avatarSize,
    required this.name,
    required this.onProceed,
  });

  final double w;
  final double h;
  final OnboardingMetrics metrics;
  final double avatarSize;
  final String name;
  final VoidCallback onProceed;

  @override
  Widget build(BuildContext context) {
    final greeting = name.isEmpty ? '인식 성공!' : '$name 님\n반갑습니다.';

    // 성공 화면은 안정감 있게 중앙보다 약간 위
    final avatarCY = h * 0.36;
    final hPad = w * 0.08;

    final badgeFontSize = h * 0.020;
    final titleSize = metrics.titleSize;
    final bodySize = metrics.bodySize;
    final buttonH = (h * 0.086).clamp(54.0, 82.0);

    return Stack(
      clipBehavior: Clip.hardEdge,
      children: [
        const _OnboardingBackground(),

        Positioned.fill(
          child: DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  Colors.white.withValues(alpha: 0.06),
                  Colors.white.withValues(alpha: 0.00),
                  Colors.white.withValues(alpha: 0.34),
                ],
                stops: const [0.0, 0.48, 1.0],
              ),
            ),
          ),
        ),

        Positioned(
          left: (w - avatarSize) / 2,
          top: avatarCY - avatarSize / 2,
          width: avatarSize,
          height: avatarSize,
          child: const ArmiAvatarWebView(
            initialState: ArmiAvatarState.confirm,
          ),
        ),

        Positioned(
          left: 0,
          right: 0,
          bottom: 0,
          child: Container(
            padding: EdgeInsets.fromLTRB(
              hPad,
              h * 0.018,
              hPad,
              h * 0.018,
            ),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  Colors.white.withValues(alpha: 0.00),
                  Colors.white.withValues(alpha: 0.76),
                  Colors.white.withValues(alpha: 0.95),
                ],
                stops: const [0.0, 0.38, 1.0],
              ),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 220),
                  child: Container(
                    padding: EdgeInsets.symmetric(
                      horizontal: h * 0.020,
                      vertical: h * 0.009,
                    ),
                    decoration: BoxDecoration(
                      color: ArmiColors.primary,
                      borderRadius: BorderRadius.circular(30),
                      boxShadow: [
                        BoxShadow(
                          color: ArmiColors.primary.withValues(alpha: 0.18),
                          blurRadius: 18,
                          offset: const Offset(0, 8),
                        ),
                      ],
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          Icons.check_circle_rounded,
                          color: Colors.white,
                          size: h * 0.023,
                        ),
                        const SizedBox(width: 6),
                        Text(
                          '음성 인식 완료',
                          style: TextStyle(
                            fontSize: badgeFontSize,
                            fontWeight: FontWeight.w700,
                            color: Colors.white,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),

                SizedBox(height: h * 0.014),

                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 420),
                  child: Text(
                    greeting,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: titleSize,
                      fontWeight: FontWeight.w800,
                      color: ArmiColors.primaryDeep,
                      letterSpacing: -1.0,
                      height: 1.12,
                    ),
                  ),
                ),

                SizedBox(height: h * 0.008),

                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 620),
                  child: Text(
                    'ARMI가 곧 메인 화면으로 안내해드릴게요',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: bodySize,
                      fontWeight: FontWeight.w500,
                      color: ArmiColors.textSecondary,
                      height: 1.42,
                    ),
                  ),
                ),

                SizedBox(height: h * 0.018),

                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 820),
                  beginOffset: const Offset(0, 0.24),
                  child: SizedBox(
                    width: double.infinity,
                    height: buttonH,
                    child: ElevatedButton.icon(
                      onPressed: onProceed,
                      icon: Icon(
                        Icons.arrow_forward_rounded,
                        size: h * 0.034,
                      ),
                      label: Text(
                        '시작하기',
                        style: TextStyle(
                          fontSize: h * 0.029,
                          fontWeight: FontWeight.w800,
                          letterSpacing: -0.5,
                        ),
                      ),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: ArmiColors.primary,
                        foregroundColor: Colors.white,
                        elevation: 0,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(buttonH / 2),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _FailureBody extends StatelessWidget {
  const _FailureBody({
    required this.w,
    required this.h,
    required this.metrics,
    required this.avatarSize,
    required this.onRetry,
    required this.onHome,
  });

  final double w;
  final double h;
  final OnboardingMetrics metrics;
  final double avatarSize;
  final VoidCallback onRetry;
  final VoidCallback onHome;

  @override
  Widget build(BuildContext context) {
    // 실패 화면은 confused 테서렉트를 조금 더 위에 두고,
    // 하단 버튼 2개 영역을 확보한다.
    final avatarCY = h * 0.32;
    final hPad = w * 0.08;

    final badgeFontSize = h * 0.020;
    final titleSize = metrics.titleSize;
    final bodySize = metrics.bodySize;
    final primaryButtonH = (h * 0.080).clamp(52.0, 78.0);
    final secondaryButtonH = (h * 0.066).clamp(46.0, 66.0);

    return Stack(
      clipBehavior: Clip.hardEdge,
      children: [
        const _OnboardingBackground(),

        Positioned.fill(
          child: DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  const Color(0xFFFFF7F7).withValues(alpha: 0.10),
                  Colors.white.withValues(alpha: 0.00),
                  Colors.white.withValues(alpha: 0.38),
                ],
                stops: const [0.0, 0.48, 1.0],
              ),
            ),
          ),
        ),

        Positioned(
          left: (w - avatarSize) / 2,
          top: avatarCY - avatarSize / 2,
          width: avatarSize,
          height: avatarSize,
          child: const ArmiAvatarWebView(
            initialState: ArmiAvatarState.confused,
          ),
        ),

        Positioned(
          left: 0,
          right: 0,
          bottom: 0,
          child: Container(
            padding: EdgeInsets.fromLTRB(
              hPad,
              h * 0.016,
              hPad,
              h * 0.014,
            ),
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  Colors.white.withValues(alpha: 0.00),
                  Colors.white.withValues(alpha: 0.78),
                  Colors.white.withValues(alpha: 0.96),
                ],
                stops: const [0.0, 0.36, 1.0],
              ),
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 220),
                  child: Container(
                    padding: EdgeInsets.symmetric(
                      horizontal: h * 0.020,
                      vertical: h * 0.009,
                    ),
                    decoration: BoxDecoration(
                      color: ArmiColors.nurseCall,
                      borderRadius: BorderRadius.circular(30),
                      boxShadow: [
                        BoxShadow(
                          color: ArmiColors.nurseCall.withValues(alpha: 0.16),
                          blurRadius: 18,
                          offset: const Offset(0, 8),
                        ),
                      ],
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          Icons.error_outline_rounded,
                          color: Colors.white,
                          size: h * 0.023,
                        ),
                        const SizedBox(width: 6),
                        Text(
                          '인식 실패',
                          style: TextStyle(
                            fontSize: badgeFontSize,
                            fontWeight: FontWeight.w700,
                            color: Colors.white,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),

                SizedBox(height: h * 0.012),

                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 420),
                  child: Text(
                    '인식하지 못했어요',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: titleSize,
                      fontWeight: FontWeight.w800,
                      color: ArmiColors.emergency,
                      letterSpacing: -1.0,
                      height: 1.12,
                    ),
                  ),
                ),

                SizedBox(height: h * 0.008),

                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 620),
                  child: Text(
                    '다시 한 번 말씀해 주세요.\n이름을 크고 명확하게 말씀해 주시면 더 잘 들을 수 있어요.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: bodySize,
                      fontWeight: FontWeight.w500,
                      color: ArmiColors.textSecondary,
                      height: 1.38,
                    ),
                  ),
                ),

                SizedBox(height: h * 0.014),

                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 820),
                  beginOffset: const Offset(0, 0.24),
                  child: SizedBox(
                    width: double.infinity,
                    height: primaryButtonH,
                    child: ElevatedButton.icon(
                      onPressed: onRetry,
                      icon: Icon(
                        Icons.mic_rounded,
                        size: h * 0.033,
                      ),
                      label: Text(
                        '다시 시도하기',
                        style: TextStyle(
                          fontSize: h * 0.028,
                          fontWeight: FontWeight.w800,
                          letterSpacing: -0.5,
                        ),
                      ),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: ArmiColors.nurseCall,
                        foregroundColor: Colors.white,
                        elevation: 0,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(
                            primaryButtonH / 2,
                          ),
                        ),
                      ),
                    ),
                  ),
                ),

                SizedBox(height: h * 0.010),

                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 980),
                  beginOffset: const Offset(0, 0.24),
                  child: SizedBox(
                    width: double.infinity,
                    height: secondaryButtonH,
                    child: OutlinedButton.icon(
                      onPressed: onHome,
                      icon: Icon(
                        Icons.home_rounded,
                        size: h * 0.029,
                      ),
                      label: Text(
                        '처음으로',
                        style: TextStyle(
                          fontSize: h * 0.024,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      style: OutlinedButton.styleFrom(
                        side: BorderSide(
                          color: ArmiColors.border.withValues(alpha: 0.9),
                          width: 1.8,
                        ),
                        backgroundColor: Colors.white.withValues(alpha: 0.72),
                        foregroundColor: ArmiColors.textSecondary,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(
                            secondaryButtonH / 2,
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _OnboardingBackground extends StatelessWidget {
  const _OnboardingBackground();

  @override
  Widget build(BuildContext context) {
    return Positioned.fill(
      child: Image.asset(
        'assets/images/armi_onboarding_bg_blue.png',
        fit: BoxFit.cover,
        alignment: Alignment.center,
      ),
    );
  }
}