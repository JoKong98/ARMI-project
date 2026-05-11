import 'dart:async';
import 'dart:math' show min;

import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import 'armi_speaker_enrollment_screen.dart';
import 'toss_page_route.dart';

class ArmiWelcomeScreen extends StatefulWidget {
  const ArmiWelcomeScreen({super.key});

  @override
  State<ArmiWelcomeScreen> createState() => _ArmiWelcomeScreenState();
}

class _ArmiWelcomeScreenState extends State<ArmiWelcomeScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;

  late final Animation<double> _robotFade;
  late final Animation<double> _robotScale;
  late final Animation<double> _line1Fade;
  late final Animation<Offset> _line1Slide;
  late final Animation<double> _line2Fade;
  late final Animation<Offset> _line2Slide;
  late final Animation<double> _line3Fade;
  late final Animation<Offset> _line3Slide;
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
    ).animate(
      CurvedAnimation(
        parent: _ctrl,
        curve: const Interval(0.74, 1.0, curve: Curves.easeOutCubic),
      ),
    );

    _ctrl.forward();
  }

  Animation<double> _fade(double s, double e) {
    return Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(
        parent: _ctrl,
        curve: Interval(s, e, curve: Curves.easeOut),
      ),
    );
  }

  Animation<Offset> _slide(double s, double e) {
    return Tween<Offset>(
      begin: const Offset(0, 0.28),
      end: Offset.zero,
    ).animate(
      CurvedAnimation(
        parent: _ctrl,
        curve: Interval(s, e, curve: Curves.easeOutCubic),
      ),
    );
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  void _onStart() {
    Navigator.of(context).push(
      TossPageRoute(page: const ArmiSpeakerEnrollmentScreen()),
    );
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

            // ── 테서렉트 크기: 기존 유지 ───────────────────────────────
            final avatarSize = min(w * 0.62, h * 0.88).clamp(220.0, 820.0);

            // ── 테서렉트 위치: 기존 유지 ───────────────────────────────
            final avatarCY = h * 0.41;

            // ── 텍스트 크기 확대 ─────────────────────────────────────
            final titleSize = min(h * 0.066, w * 0.045).clamp(34.0, 72.0);
            final subtitleSize = min(h * 0.046, w * 0.032).clamp(24.0, 48.0);
            final bodySize = min(h * 0.037, w * 0.026).clamp(19.0, 38.0);

            final btnH = (h * 0.082).clamp(52.0, 86.0);
            final hPad = w * 0.07;

            // 멘트 영역은 화면 중앙에서 조금 아래로 시작
            final textTop = h * 0.50;

            return Stack(
              clipBehavior: Clip.hardEdge,
              children: [
                // ── 0. 배경 이미지 ─────────────────────────────────────
                Positioned.fill(
                  child: Image.asset(
                    'assets/images/armi_onboarding_bg_blue.png',
                    fit: BoxFit.cover,
                    alignment: Alignment.center,
                  ),
                ),

                // ── 0-1. 텍스트 가독성용 화이트 오버레이 ───────────────
                Positioned.fill(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [
                          Colors.white.withValues(alpha: 0.08),
                          Colors.white.withValues(alpha: 0.00),
                          Colors.white.withValues(alpha: 0.24),
                        ],
                        stops: const [0.0, 0.48, 1.0],
                      ),
                    ),
                  ),
                ),

                // ── 1. 테서렉트 ───────────────────────────────────────
                Positioned(
                  left: (w - avatarSize) / 2,
                  top: avatarCY - avatarSize / 2,
                  width: avatarSize,
                  height: avatarSize,
                  child: FadeTransition(
                    opacity: _robotFade,
                    child: ScaleTransition(
                      scale: _robotScale,
                      child: const ArmiAvatarWebView(
                        initialState: ArmiAvatarState.idle,
                      ),
                    ),
                  ),
                ),

                // ── 2. 상단 바: ARMI 칩 + 시계 ─────────────────────────
                Positioned(
                  top: h * 0.028,
                  left: hPad,
                  right: hPad,
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      _ArmiChip(h: h),
                      _LiveClock(fontSize: h * 0.021),
                    ],
                  ),
                ),

                // ── 3. 멘트 영역: y축 중앙 부근부터 아래로 배치 ────────
                Positioned(
                  left: hPad,
                  right: hPad,
                  top: textTop,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      FadeTransition(
                        opacity: _line1Fade,
                        child: SlideTransition(
                          position: _line1Slide,
                          child: Text(
                            '안녕하세요! 👋',
                            style: TextStyle(
                              fontSize: titleSize,
                              fontWeight: FontWeight.w800,
                              color: ArmiColors.primaryDeep,
                              letterSpacing: -1.4,
                              height: 1.3,
                            ),
                          ),
                        ),
                      ),

                      SizedBox(height: h * 0.024),

                      FadeTransition(
                        opacity: _line2Fade,
                        child: SlideTransition(
                          position: _line2Slide,
                          child: Text(
                            '저는 ARMI 케어 로봇이에요',
                            style: TextStyle(
                              fontSize: subtitleSize,
                              fontWeight: FontWeight.w800,
                              color: ArmiColors.textPrimary,
                              letterSpacing: -0.7,
                              height: 1.28,
                            ),
                          ),
                        ),
                      ),

                      SizedBox(height: h * 0.03),

                      FadeTransition(
                        opacity: _line3Fade,
                        child: SlideTransition(
                          position: _line3Slide,
                          child: Text(
                            '목소리를 등록하고 바로 시작할게요',
                            style: TextStyle(
                              fontSize: bodySize,
                              fontWeight: FontWeight.w600,
                              color: ArmiColors.textSecondary,
                              letterSpacing: -0.2,
                              height: 1.42,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),

                // ── 4. 하단 버튼 영역: 버튼만 하단 고정 ────────────────
                Positioned(
                  left: 0,
                  right: 0,
                  bottom: 0,
                  child: Container(
                    padding: EdgeInsets.fromLTRB(
                      hPad,
                      h * 0.026,
                      hPad,
                      h * 0.022,
                    ),
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [
                          Colors.white.withValues(alpha: 0.00),
                          Colors.white.withValues(alpha: 0.58),
                          Colors.white.withValues(alpha: 0.94),
                        ],
                        stops: const [0.0, 0.34, 1.0],
                      ),
                    ),
                    child: FadeTransition(
                      opacity: _btnFade,
                      child: SlideTransition(
                        position: _btnSlide,
                        child: SizedBox(
                          width: double.infinity,
                          height: btnH,
                          child: ElevatedButton.icon(
                            onPressed: _onStart,
                            icon: Icon(
                              Icons.mic_rounded,
                              size: btnH * 0.46,
                            ),
                            label: Text(
                              '음성 등록 시작하기',
                              style: TextStyle(
                                fontSize: bodySize * 1.02,
                                fontWeight: FontWeight.w800,
                                letterSpacing: -0.5,
                              ),
                            ),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: ArmiColors.primary,
                              foregroundColor: Colors.white,
                              elevation: 0,
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(
                                  btnH / 2,
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

// ── ARMI 칩 ─────────────────────────────────────────────────────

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
        color: ArmiColors.primaryTint.withValues(alpha: 0.86),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: Colors.white.withValues(alpha: 0.72),
          width: 1,
        ),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.primary.withValues(alpha: 0.08),
            blurRadius: 18,
            offset: const Offset(0, 8),
          ),
        ],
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

// ── 실시간 시계 ─────────────────────────────────────────────────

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
        if (mounted) {
          setState(() => _now = DateTime.now());
        }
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
    final hh = _now.hour;
    final ampm = hh >= 12 ? '오후' : '오전';
    final h12 = hh > 12 ? hh - 12 : (hh == 0 ? 12 : hh);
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