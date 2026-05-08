import 'dart:async';
import 'dart:math' show min;

import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import 'onboarding_metrics.dart';
import 'onboarding_reveal_line.dart';
import 'toss_page_route.dart';

class ArmiLoadingScreen extends StatefulWidget {
  const ArmiLoadingScreen({
    super.key,
    required this.message,
    this.subMessage = '',
    required this.nextPageBuilder,
    this.delay = const Duration(milliseconds: 1800),
  });

  final String message;
  final String subMessage;
  final WidgetBuilder nextPageBuilder;
  final Duration delay;

  @override
  State<ArmiLoadingScreen> createState() => _ArmiLoadingScreenState();
}

class _ArmiLoadingScreenState extends State<ArmiLoadingScreen>
    with TickerProviderStateMixin {
  late final AnimationController _dotsCtrl;
  late final AnimationController _fadeCtrl;
  Timer? _timer;

  @override
  void initState() {
    super.initState();

    _dotsCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat();

    _fadeCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 500),
    )..forward();

    _timer = Timer(widget.delay, _proceed);
  }

  @override
  void dispose() {
    _dotsCtrl.dispose();
    _fadeCtrl.dispose();
    _timer?.cancel();
    super.dispose();
  }

  void _proceed() {
    if (!mounted) return;

    Navigator.of(context).pushReplacement(
      TossPageRoute(page: widget.nextPageBuilder(context)),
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

            final metrics = OnboardingMetrics.fromHeight(h);

            // 웰컴/음성/결과 화면과 동일한 기준:
            // 메인 페이지급 테서렉트 존재감을 유지한다.
            final avatarSize = min(w * 0.62, h * 0.88).clamp(220.0, 820.0);

            // 로딩 화면은 하단 텍스트가 비교적 짧으므로 중앙보다 살짝 위에 둔다.
            final avatarCY = h * 0.37;

            final hPad = w * 0.08;
            final titleSize = metrics.titleSize;
            final bodySize = metrics.bodySize;
            final dotSize = h * 0.018;

            return FadeTransition(
              opacity: CurvedAnimation(
                parent: _fadeCtrl,
                curve: Curves.easeOut,
              ),
              child: Stack(
                clipBehavior: Clip.hardEdge,
                children: [
                  // ── 0. 배경 이미지 ─────────────────────────────────
                  Positioned.fill(
                    child: Image.asset(
                      'assets/images/armi_onboarding_bg_blue.png',
                      fit: BoxFit.cover,
                      alignment: Alignment.center,
                    ),
                  ),

                  // ── 0-1. 가독성용 화이트 오버레이 ─────────────────
                  Positioned.fill(
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topCenter,
                          end: Alignment.bottomCenter,
                          colors: [
                            Colors.white.withValues(alpha: 0.08),
                            Colors.white.withValues(alpha: 0.00),
                            Colors.white.withValues(alpha: 0.34),
                          ],
                          stops: const [0.0, 0.48, 1.0],
                        ),
                      ),
                    ),
                  ),

                  // ── 1. 테서렉트 — 중앙 유지 + 메인 페이지급 크기 ─────
                  Positioned(
                    left: (w - avatarSize) / 2,
                    top: avatarCY - avatarSize / 2,
                    width: avatarSize,
                    height: avatarSize,
                    child: const ArmiAvatarWebView(
                      initialState: ArmiAvatarState.thinking,
                    ),
                  ),

                  // ── 2. 하단 메시지 영역 ───────────────────────────
                  Positioned(
                    left: 0,
                    right: 0,
                    bottom: 0,
                    child: Container(
                      padding: EdgeInsets.fromLTRB(
                        hPad,
                        h * 0.020,
                        hPad,
                        h * 0.026,
                      ),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topCenter,
                          end: Alignment.bottomCenter,
                          colors: [
                            Colors.white.withValues(alpha: 0.00),
                            Colors.white.withValues(alpha: 0.74),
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
                            child: Text(
                              widget.message,
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                fontSize: titleSize,
                                fontWeight: FontWeight.w800,
                                color: ArmiColors.textPrimary,
                                letterSpacing: -0.5,
                                height: 1.14,
                              ),
                            ),
                          ),

                          if (widget.subMessage.isNotEmpty) ...[
                            SizedBox(height: h * 0.010),
                            OnboardingRevealLine(
                              delay: const Duration(milliseconds: 420),
                              child: Text(
                                widget.subMessage,
                                textAlign: TextAlign.center,
                                style: TextStyle(
                                  fontSize: bodySize,
                                  fontWeight: FontWeight.w500,
                                  color: ArmiColors.textSecondary,
                                  height: 1.36,
                                ),
                              ),
                            ),
                          ],

                          SizedBox(height: h * 0.022),

                          OnboardingRevealLine(
                            delay: const Duration(milliseconds: 620),
                            child: _AnimatedDots(
                              ctrl: _dotsCtrl,
                              dotSize: dotSize,
                            ),
                          ),

                          SizedBox(height: h * 0.022),

                          Container(
                            padding: EdgeInsets.symmetric(
                              horizontal: h * 0.018,
                              vertical: h * 0.009,
                            ),
                            decoration: BoxDecoration(
                              color: Colors.white.withValues(alpha: 0.72),
                              borderRadius: BorderRadius.circular(999),
                              border: Border.all(
                                color: Colors.white.withValues(alpha: 0.9),
                              ),
                              boxShadow: [
                                BoxShadow(
                                  color: ArmiColors.primary.withValues(
                                    alpha: 0.08,
                                  ),
                                  blurRadius: 18,
                                  offset: const Offset(0, 8),
                                ),
                              ],
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                Container(
                                  width: h * 0.010,
                                  height: h * 0.010,
                                  decoration: const BoxDecoration(
                                    color: ArmiColors.primary,
                                    shape: BoxShape.circle,
                                  ),
                                ),
                                const SizedBox(width: 7),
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
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ),
    );
  }
}

class _AnimatedDots extends StatelessWidget {
  const _AnimatedDots({
    required this.ctrl,
    required this.dotSize,
  });

  final AnimationController ctrl;
  final double dotSize;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: ctrl,
      builder: (_, __) {
        return Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: List.generate(3, (i) {
            final delay = i / 3.0;
            final t = ((ctrl.value - delay + 1.0) % 1.0);
            final scale = 0.45 + 0.55 * (t < 0.5 ? 2 * t : 2 * (1 - t));

            return Padding(
              padding: const EdgeInsets.symmetric(horizontal: 6),
              child: Transform.scale(
                scale: scale,
                child: Container(
                  width: dotSize,
                  height: dotSize,
                  decoration: const BoxDecoration(
                    color: ArmiColors.primary,
                    shape: BoxShape.circle,
                  ),
                ),
              ),
            );
          }),
        );
      },
    );
  }
}