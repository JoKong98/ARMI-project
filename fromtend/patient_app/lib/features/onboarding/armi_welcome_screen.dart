import 'dart:async';
import 'dart:math';

import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import 'armi_voice_screen.dart';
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
      // 배경색은 gradient edge와 맞춤 (SafeArea 바깥 영역용)
      backgroundColor: const Color(0xFFC8E4FF),
      body: SafeArea(
        child: LayoutBuilder(builder: (ctx, c) {
          final w = c.maxWidth;
          final h = c.maxHeight;

          // ── 테서렉트 크기: 메인 페이지 수준으로 ─────────────────────────
          // 메인 페이지: avatarSize ≈ mainAreaWidth * 1.09, clamp(676, 1118)
          // 웰컴 화면: 가로/세로 중 작은 값의 88% → 태블릿 landscape에서 ~680px
          final avatarSize =
              min(w * 0.62, h * 0.88).clamp(220.0, 820.0);

          // 테서렉트 중심 Y: 화면 중앙보다 약간 위 (하단 텍스트/버튼 영역 확보)
          final avatarCY = h * 0.41;

          // ── 하단 컨텐츠 폰트/버튼 크기 ──────────────────────────────────
          final titleSize =
              min(h * 0.054, w * 0.037).clamp(26.0, 58.0);
          final subtitleSize =
              min(h * 0.038, w * 0.026).clamp(18.0, 42.0);
          final bodySize =
              min(h * 0.033, w * 0.023).clamp(16.0, 36.0);
          final btnH = (h * 0.082).clamp(52.0, 86.0);
          final hPad = w * 0.07;

          return Stack(
            clipBehavior: Clip.hardEdge,
            children: [
              // ── 1. HUD 배경 ─────────────────────────────────────────────
              Positioned.fill(
                child: CustomPaint(
                  painter: _WelcomeBgPainter(
                    avatarCYFraction: avatarCY / h,
                    avatarSizeFraction: avatarSize / min(w, h),
                  ),
                ),
              ),

              // ── 2. 테서렉트 — 중앙 배치, 메인 페이지 수준 크기 ─────────
              Positioned(
                left: (w - avatarSize) / 2,
                top: avatarCY - avatarSize / 2,
                width: avatarSize,
                height: avatarSize,
                child: FadeTransition(
                  opacity: _robotFade,
                  child: ScaleTransition(
                    scale: _robotScale,
                    child: ArmiAvatarWebView(
                      initialState: ArmiAvatarState.idle,
                    ),
                  ),
                ),
              ),

              // ── 3. 상단 그라디언트 페이드 (배경 블렌딩) ─────────────────
              Positioned(
                top: 0,
                left: 0,
                right: 0,
                height: h * 0.13,
                child: IgnorePointer(
                  child: DecoratedBox(
                    decoration: const BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [
                          Color(0xE0EEF6FF),
                          Colors.transparent,
                        ],
                      ),
                    ),
                  ),
                ),
              ),

              // ── 4. 상단 바 (ARMI 칩 + 시계) ─────────────────────────────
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

              // ── 5. 하단: 그라디언트 페이드 + 텍스트 + 버튼 ──────────────
              // Stack의 후순위 → 테서렉트 위에 렌더링되므로 overflow 없음
              Positioned(
                left: 0,
                right: 0,
                bottom: 0,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // transparent → white 그라디언트 (테서렉트와 자연스럽게 연결)
                    IgnorePointer(
                      child: Container(
                        height: h * 0.11,
                        decoration: const BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [
                              Colors.transparent,
                              Color(0xF2FFFFFF),
                            ],
                          ),
                        ),
                      ),
                    ),

                    // 텍스트 + 버튼 영역 (흰색 고정 배경)
                    Container(
                      color: const Color(0xF8FFFFFF),
                      padding: EdgeInsets.fromLTRB(hPad, 0, hPad, 0),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          // 줄 1: 인사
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
                                  letterSpacing: -1.2,
                                  height: 1.05,
                                ),
                              ),
                            ),
                          ),
                          SizedBox(height: h * 0.008),

                          // 줄 2: 소개
                          FadeTransition(
                            opacity: _line2Fade,
                            child: SlideTransition(
                              position: _line2Slide,
                              child: Text(
                                '저는 ARMI 케어 로봇이에요',
                                style: TextStyle(
                                  fontSize: subtitleSize,
                                  fontWeight: FontWeight.w700,
                                  color: ArmiColors.textPrimary,
                                  letterSpacing: -0.5,
                                ),
                              ),
                            ),
                          ),
                          SizedBox(height: h * 0.006),

                          // 줄 3: 안내
                          FadeTransition(
                            opacity: _line3Fade,
                            child: SlideTransition(
                              position: _line3Slide,
                              child: Text(
                                '이름을 말씀해 주시면 바로 시작할게요',
                                style: TextStyle(
                                  fontSize: bodySize,
                                  fontWeight: FontWeight.w500,
                                  color: ArmiColors.textSecondary,
                                  letterSpacing: -0.2,
                                ),
                              ),
                            ),
                          ),
                          SizedBox(height: h * 0.018),

                          // CTA 버튼
                          FadeTransition(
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
                                    '음성으로 시작하기',
                                    style: TextStyle(
                                      fontSize: bodySize * 1.06,
                                      fontWeight: FontWeight.w800,
                                      letterSpacing: -0.5,
                                    ),
                                  ),
                                  style: ElevatedButton.styleFrom(
                                    backgroundColor: ArmiColors.primary,
                                    foregroundColor: Colors.white,
                                    elevation: 0,
                                    shape: RoundedRectangleBorder(
                                      borderRadius:
                                          BorderRadius.circular(btnH / 2),
                                    ),
                                  ),
                                ),
                              ),
                            ),
                          ),
                          SizedBox(height: h * 0.030),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ],
          );
        }),
      ),
    );
  }
}

// ── 배경 (HUD 링 + 방사형 그라디언트 + 블롭 + 웨이브) ─────────────────────────

class _WelcomeBgPainter extends CustomPainter {
  const _WelcomeBgPainter({
    required this.avatarCYFraction,
    required this.avatarSizeFraction,
  });

  final double avatarCYFraction;
  final double avatarSizeFraction;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final cx = w / 2;
    final cy = h * avatarCYFraction;

    // ── 1. 방사형 기본 배경 ─────────────────────────────────────────────
    final bgPaint = Paint()
      ..shader = RadialGradient(
        center: Alignment(0, (avatarCYFraction - 0.5) * 2),
        radius: 0.95,
        colors: const [
          Colors.white,
          Color(0xFFDCEEFF),
          Color(0xFFC2DCFF),
        ],
        stops: const [0.0, 0.65, 1.0],
      ).createShader(Rect.fromLTWH(0, 0, w, h));
    canvas.drawRect(Rect.fromLTWH(0, 0, w, h), bgPaint);

    // ── 2. HUD 동심원 링 ────────────────────────────────────────────────
    final ringPaint = Paint()
      ..style = PaintingStyle.stroke;

    // 테서렉트 크기 기반으로 링 반경 결정
    final baseR = min(w, h) * avatarSizeFraction * 0.50;
    const ringCount = 5;
    for (var i = 1; i <= ringCount; i++) {
      final r = baseR * (0.28 + i * 0.18);
      final alpha = (0.18 - i * 0.028).clamp(0.0, 0.18);
      ringPaint
        ..color = Color.fromRGBO(70, 140, 240, alpha)
        ..strokeWidth = i == 2 ? 1.2 : 0.75;
      canvas.drawCircle(Offset(cx, cy), r, ringPaint);
    }

    // ── 3. 미세 HUD 점선 아크 (12시 방향 약 60° 섹터) ──────────────────
    final dashPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 0.6
      ..color = const Color(0x1A5090E0);

    final dashR = baseR * 1.28;
    const dashStep = 0.08; // radians per dash segment
    for (var angle = -pi / 3; angle < pi / 3; angle += dashStep * 2) {
      canvas.drawArc(
        Rect.fromCircle(center: Offset(cx, cy), radius: dashR),
        angle,
        dashStep,
        false,
        dashPaint,
      );
    }

    // ── 4. 소프트 앰비언트 블롭 ─────────────────────────────────────────
    void blob(double bx, double by, double r, Color c) {
      final paint = Paint()
        ..shader = RadialGradient(
          colors: [c, Colors.transparent],
        ).createShader(Rect.fromCircle(center: Offset(bx, by), radius: r));
      canvas.drawCircle(Offset(bx, by), r, paint);
    }

    blob(w * 0.92, h * 0.05, w * 0.11, const Color(0x5098CCFF));
    blob(w * 0.04, h * 0.10, w * 0.08, const Color(0x48A8D8FF));
    blob(w * 0.07, h * 0.90, w * 0.10, const Color(0x3898BEFF));
    blob(w * 0.88, h * 0.88, w * 0.08, const Color(0x3090BCFF));

    // ── 5. 하단 웨이브 라인 ─────────────────────────────────────────────
    void wave(double yFrac, double ampFrac, double alpha) {
      final wavePaint = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 0.9
        ..color = Color.fromRGBO(100, 160, 230, alpha);
      final path = Path()
        ..moveTo(0, h * yFrac)
        ..quadraticBezierTo(
          w * 0.28, h * (yFrac - ampFrac),
          w * 0.52, h * yFrac,
        )
        ..quadraticBezierTo(
          w * 0.76, h * (yFrac + ampFrac),
          w, h * yFrac,
        );
      canvas.drawPath(path, wavePaint);
    }

    wave(0.80, 0.030, 0.14);
    wave(0.85, 0.025, 0.10);
    wave(0.90, 0.020, 0.07);
  }

  @override
  bool shouldRepaint(_WelcomeBgPainter old) =>
      old.avatarCYFraction != avatarCYFraction ||
      old.avatarSizeFraction != avatarSizeFraction;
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
