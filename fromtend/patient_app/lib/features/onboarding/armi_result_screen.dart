import 'package:flutter/material.dart';

import '../../screens/patient_tesseract_home_screen.dart';
import '../../theme/armi_colors.dart';
import '../home/models/assistant_ui_state.dart';
import '../home/widgets/adaptive_ai_core.dart';
import 'armi_loading_screen.dart';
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
    Navigator.of(context).push(
      TossPageRoute(
        page: ArmiLoadingScreen(
          message: '메인 화면을 준비하고 있어요',
          subMessage: '곧 시작합니다.',
          robotState: AssistantUiState.jump,
          delay: const Duration(milliseconds: 1600),
          clearStack: true,
          nextPageBuilder: (_) => const PatientTesseractHomeScreen(),
        ),
      ),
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
      backgroundColor:
          widget.success ? const Color(0xFFEBF7F1) : ArmiColors.nurseCallSoft,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (ctx, c) {
            final w = c.maxWidth;
            final h = c.maxHeight;
            final metrics = OnboardingMetrics.fromHeight(h);
            return FadeTransition(
              opacity: _fade,
              child: ScaleTransition(
                scale: _scale,
                child: widget.success
                    ? _SuccessBody(
                        w: w,
                        h: h,
                        metrics: metrics,
                        name: widget.name,
                        onProceed: _proceed,
                      )
                    : _FailureBody(
                        w: w,
                        h: h,
                        metrics: metrics,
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
    required this.name,
    required this.onProceed,
  });

  final double w;
  final double h;
  final OnboardingMetrics metrics;
  final String name;
  final VoidCallback onProceed;

  @override
  Widget build(BuildContext context) {
    final greeting = name.isEmpty ? '인식 성공!' : '$name 님\n반갑습니다.';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        const Spacer(flex: 2),
        Transform.scale(
          scale: metrics.characterScale,
          child: SizedBox(
            width: metrics.characterSize,
            height: metrics.characterSize,
            child: AdaptiveAiCore(
              state: AssistantUiState.yes,
              size: metrics.characterSize,
            ),
          ),
        ),
        SizedBox(height: h * 0.024),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 220),
          child: Container(
            padding: EdgeInsets.symmetric(
              horizontal: h * 0.022,
              vertical: h * 0.010,
            ),
            decoration: BoxDecoration(
              color: ArmiColors.primary,
              borderRadius: BorderRadius.circular(30),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  Icons.check_circle_rounded,
                  color: Colors.white,
                  size: h * 0.024,
                ),
                const SizedBox(width: 6),
                Text(
                  '음성 인식 완료',
                  style: TextStyle(
                    fontSize: h * 0.022,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                  ),
                ),
              ],
            ),
          ),
        ),
        SizedBox(height: h * 0.022),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 420),
          child: Padding(
            padding: EdgeInsets.symmetric(horizontal: w * 0.08),
            child: Text(
              greeting,
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: metrics.titleSize,
                fontWeight: FontWeight.w800,
                color: ArmiColors.primaryDeep,
                letterSpacing: -1.0,
                height: 1.15,
              ),
            ),
          ),
        ),
        SizedBox(height: h * 0.014),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 620),
          child: Text(
            'ARMI가 곧 메인 화면으로 안내해드릴게요',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: metrics.bodySize,
              fontWeight: FontWeight.w500,
              color: ArmiColors.textSecondary,
              height: 1.5,
            ),
          ),
        ),
        const Spacer(flex: 3),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 820),
          beginOffset: const Offset(0, 0.24),
          child: Padding(
            padding: EdgeInsets.fromLTRB(w * 0.08, 0, w * 0.08, h * 0.044),
            child: SizedBox(
              width: double.infinity,
              height: h * 0.098,
              child: ElevatedButton.icon(
                onPressed: onProceed,
                icon: Icon(Icons.arrow_forward_rounded, size: h * 0.040),
                label: Text(
                  '시작하기',
                  style: TextStyle(
                    fontSize: h * 0.034,
                    fontWeight: FontWeight.w800,
                    letterSpacing: -0.5,
                  ),
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: ArmiColors.primary,
                  foregroundColor: Colors.white,
                  elevation: 0,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(h * 0.049),
                  ),
                ),
              ),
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
    required this.onRetry,
    required this.onHome,
  });

  final double w;
  final double h;
  final OnboardingMetrics metrics;
  final VoidCallback onRetry;
  final VoidCallback onHome;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        const Spacer(flex: 2),
        Transform.scale(
          scale: metrics.characterScale,
          child: SizedBox(
            width: metrics.characterSize,
            height: metrics.characterSize,
            child: AdaptiveAiCore(
              state: AssistantUiState.no,
              size: metrics.characterSize,
            ),
          ),
        ),
        SizedBox(height: h * 0.024),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 220),
          child: Container(
            padding: EdgeInsets.symmetric(
              horizontal: h * 0.022,
              vertical: h * 0.010,
            ),
            decoration: BoxDecoration(
              color: ArmiColors.nurseCall,
              borderRadius: BorderRadius.circular(30),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  Icons.error_outline_rounded,
                  color: Colors.white,
                  size: h * 0.024,
                ),
                const SizedBox(width: 6),
                Text(
                  '인식 실패',
                  style: TextStyle(
                    fontSize: h * 0.022,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                  ),
                ),
              ],
            ),
          ),
        ),
        SizedBox(height: h * 0.022),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 420),
          child: Padding(
            padding: EdgeInsets.symmetric(horizontal: w * 0.08),
            child: Text(
              '인식하지 못했어요',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: metrics.titleSize,
                fontWeight: FontWeight.w800,
                color: ArmiColors.emergency,
                letterSpacing: -1.0,
              ),
            ),
          ),
        ),
        SizedBox(height: h * 0.014),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 620),
          child: Padding(
            padding: EdgeInsets.symmetric(horizontal: w * 0.10),
            child: Text(
              '다시 한 번 말씀해 주세요.\n이름을 크고 명확하게 말씀해 주시면 더 잘 들을 수 있어요.',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: metrics.bodySize,
                fontWeight: FontWeight.w500,
                color: ArmiColors.textSecondary,
                height: 1.55,
              ),
            ),
          ),
        ),
        const Spacer(flex: 3),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 820),
          beginOffset: const Offset(0, 0.24),
          child: Padding(
            padding: EdgeInsets.fromLTRB(w * 0.08, 0, w * 0.08, h * 0.018),
            child: SizedBox(
              width: double.infinity,
              height: h * 0.098,
              child: ElevatedButton.icon(
                onPressed: onRetry,
                icon: Icon(Icons.mic_rounded, size: h * 0.040),
                label: Text(
                  '다시 시도하기',
                  style: TextStyle(
                    fontSize: h * 0.034,
                    fontWeight: FontWeight.w800,
                    letterSpacing: -0.5,
                  ),
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: ArmiColors.nurseCall,
                  foregroundColor: Colors.white,
                  elevation: 0,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(h * 0.049),
                  ),
                ),
              ),
            ),
          ),
        ),
        OnboardingRevealLine(
          delay: const Duration(milliseconds: 980),
          beginOffset: const Offset(0, 0.24),
          child: Padding(
            padding: EdgeInsets.fromLTRB(w * 0.08, 0, w * 0.08, h * 0.044),
            child: SizedBox(
              width: double.infinity,
              height: h * 0.080,
              child: OutlinedButton.icon(
                onPressed: onHome,
                icon: Icon(Icons.home_rounded, size: h * 0.033),
                label: Text(
                  '처음으로',
                  style: TextStyle(
                    fontSize: h * 0.028,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                style: OutlinedButton.styleFrom(
                  side: const BorderSide(color: ArmiColors.border, width: 1.8),
                  foregroundColor: ArmiColors.textSecondary,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(h * 0.040),
                  ),
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }
}


