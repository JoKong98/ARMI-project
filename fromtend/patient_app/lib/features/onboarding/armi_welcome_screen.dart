import 'dart:async';

import 'package:flutter/material.dart';

import '../../theme/armi_colors.dart';
import '../home/models/assistant_ui_state.dart';
import '../home/widgets/adaptive_ai_core.dart';
import 'onboarding_metrics.dart';
import 'armi_voice_screen.dart';
import 'toss_page_route.dart';

class ArmiWelcomeScreen extends StatefulWidget {
  const ArmiWelcomeScreen({super.key});

  @override
  State<ArmiWelcomeScreen> createState() => _ArmiWelcomeScreenState();
}

class _ArmiWelcomeScreenState extends State<ArmiWelcomeScreen>
    with SingleTickerProviderStateMixin {
  // 하나의 컨트롤러로 모든 요소를 Interval로 제어 — Toss 스타일
  late final AnimationController _ctrl;

  // 로봇: 0% ~ 28%
  late final Animation<double> _robotFade;
  late final Animation<double> _robotScale;

  // 줄 1 "안녕하세요! 👋": 22% ~ 42%
  late final Animation<double> _line1Fade;
  late final Animation<Offset> _line1Slide;

  // 줄 2 "저는 ARMI 케어 로봇이에요": 38% ~ 58%
  late final Animation<double> _line2Fade;
  late final Animation<Offset> _line2Slide;

  // 줄 3 "이름을 말씀해 주시면...": 54% ~ 74%
  late final Animation<double> _line3Fade;
  late final Animation<Offset> _line3Slide;

  // 버튼: 74% ~ 100%
  late final Animation<double> _btnFade;
  late final Animation<Offset> _btnSlide;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2600),
    );

    _robotFade = _fade(0.0, 0.28);
    _robotScale = Tween<double>(begin: 0.72, end: 1.0).animate(
      CurvedAnimation(
        parent: _ctrl,
        curve: const Interval(0.0, 0.30, curve: Curves.easeOutBack),
      ),
    );

    _line1Fade = _fade(0.22, 0.42);
    _line1Slide = _slide(0.22, 0.42);

    _line2Fade = _fade(0.38, 0.58);
    _line2Slide = _slide(0.38, 0.58);

    _line3Fade = _fade(0.54, 0.74);
    _line3Slide = _slide(0.54, 0.74);

    _btnFade = _fade(0.74, 0.97);
    _btnSlide = Tween<Offset>(
      begin: const Offset(0, 0.35),
      end: Offset.zero,
    ).animate(CurvedAnimation(
      parent: _ctrl,
      curve: const Interval(0.74, 1.0, curve: Curves.easeOutCubic),
    ));

    _ctrl.forward();
  }

  Animation<double> _fade(double s, double e) =>
      Tween<double>(begin: 0.0, end: 1.0).animate(
        CurvedAnimation(
            parent: _ctrl, curve: Interval(s, e, curve: Curves.easeOut)),
      );

  Animation<Offset> _slide(double s, double e) =>
      Tween<Offset>(begin: const Offset(0, 0.28), end: Offset.zero).animate(
        CurvedAnimation(
            parent: _ctrl, curve: Interval(s, e, curve: Curves.easeOutCubic)),
      );

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  void _onStart() {
    Navigator.of(context).push(TossPageRoute(page: const ArmiVoiceScreen()));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: LayoutBuilder(builder: (ctx, c) {
          final w = c.maxWidth;
          final h = c.maxHeight;
          final metrics = OnboardingMetrics.fromHeight(h);

          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // ── 상단 여백 + 시계 ────────────────────────────────────────
              Padding(
                padding: EdgeInsets.fromLTRB(w * 0.07, h * 0.022, w * 0.07, 0),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    _ArmiChip(h: h),
                    _LiveClock(fontSize: h * 0.021),
                  ],
                ),
              ),

              SizedBox(height: h * 0.010),

              // ── 로봇 캐릭터 (먼저 등장) ─────────────────────────────────
              Center(
                child: FadeTransition(
                  opacity: _robotFade,
                  child: ScaleTransition(
                    scale: _robotScale,
                    child: Transform.scale(
                      scale: metrics.characterScale,
                      child: SizedBox(
                        width: metrics.characterSize,
                        height: metrics.characterSize,
                        child: AdaptiveAiCore(
                          state: AssistantUiState.idle,
                          size: metrics.characterSize,
                        ),
                      ),
                    ),
                  ),
                ),
              ),

              SizedBox(height: h * 0.014),

              // ── 텍스트 시퀀스 (자막처럼 하나씩) ────────────────────────
              Padding(
                padding: EdgeInsets.symmetric(horizontal: w * 0.07),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // 줄 1
                    FadeTransition(
                      opacity: _line1Fade,
                      child: SlideTransition(
                        position: _line1Slide,
                        child: Text(
                          '안녕하세요! 👋',
                          style: TextStyle(
                            fontSize: metrics.titleSize,
                            fontWeight: FontWeight.w800,
                            color: ArmiColors.primaryDeep,
                            letterSpacing: -1.8,
                            height: 1.05,
                          ),
                        ),
                      ),
                    ),

                    SizedBox(height: h * 0.010),

                    // 줄 2
                    FadeTransition(
                      opacity: _line2Fade,
                      child: SlideTransition(
                        position: _line2Slide,
                        child: Text(
                          '저는 ARMI 케어 로봇이에요',
                          style: TextStyle(
                            fontSize: metrics.subtitleSize,
                            fontWeight: FontWeight.w700,
                            color: ArmiColors.textPrimary,
                            letterSpacing: -0.8,
                          ),
                        ),
                      ),
                    ),

                    SizedBox(height: h * 0.008),

                    // 줄 3
                    FadeTransition(
                      opacity: _line3Fade,
                      child: SlideTransition(
                        position: _line3Slide,
                        child: Text(
                          '이름을 말씀해 주시면\n바로 시작할게요',
                          style: TextStyle(
                            fontSize: metrics.bodySize,
                            fontWeight: FontWeight.w500,
                            color: ArmiColors.textSecondary,
                            height: 1.45,
                            letterSpacing: -0.3,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),

              const Spacer(),

              // ── CTA 버튼 (마지막에 등장) ────────────────────────────────
              FadeTransition(
                opacity: _btnFade,
                child: SlideTransition(
                  position: _btnSlide,
                  child: Padding(
                    padding: EdgeInsets.fromLTRB(
                      w * 0.07,
                      0,
                      w * 0.07,
                      h * 0.032,
                    ),
                    child: SizedBox(
                      width: double.infinity,
                      height: h * 0.096,
                      child: ElevatedButton.icon(
                        onPressed: _onStart,
                        icon: Icon(Icons.mic_rounded, size: h * 0.040),
                        label: Text(
                          '음성으로 시작하기',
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
                            borderRadius: BorderRadius.circular(h * 0.048),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          );
        }),
      ),
    );
  }
}

// ── ARMI 칩 ──────────────────────────────────────────────────────────────────
class _ArmiChip extends StatelessWidget {
  const _ArmiChip({required this.h});
  final double h;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: h * 0.018,
        vertical: h * 0.009,
      ),
      decoration: BoxDecoration(
        color: ArmiColors.primaryTint,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: h * 0.011,
            height: h * 0.011,
            decoration: const BoxDecoration(
              color: ArmiColors.primary,
              shape: BoxShape.circle,
            ),
          ),
          SizedBox(width: h * 0.007),
          Text(
            'ARMI Care',
            style: TextStyle(
              fontSize: h * 0.020,
              fontWeight: FontWeight.w700,
              color: ArmiColors.primaryDeep,
            ),
          ),
        ],
      ),
    );
  }
}

// ── 실시간 시계 ───────────────────────────────────────────────────────────────
class _LiveClock extends StatefulWidget {
  const _LiveClock({required this.fontSize});
  final double fontSize;

  @override
  State<_LiveClock> createState() => _LiveClockState();
}

class _LiveClockState extends State<_LiveClock> {
  late DateTime _now;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _now = DateTime.now();
    _timer = Timer.periodic(
      const Duration(seconds: 1),
      (_) {
        if (mounted) setState(() => _now = DateTime.now());
      },
    );
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final h = _now.hour;
    final ampm = h >= 12 ? '오후' : '오전';
    final h12 = h > 12 ? h - 12 : (h == 0 ? 12 : h);
    final mm = _now.minute.toString().padLeft(2, '0');
    return Text(
      '$ampm $h12:$mm',
      style: TextStyle(
        fontSize: widget.fontSize,
        fontWeight: FontWeight.w600,
        color: ArmiColors.textMuted,
      ),
    );
  }
}
