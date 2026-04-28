import 'dart:async';

import 'package:flutter/material.dart';

import '../../theme/armi_colors.dart';
import '../home/models/assistant_ui_state.dart';
import '../home/widgets/adaptive_ai_core.dart';
import 'armi_loading_screen.dart';
import 'onboarding_metrics.dart';
import 'armi_result_screen.dart';
import 'toss_page_route.dart';

enum _VoiceState { ready, listening, done }

class ArmiVoiceScreen extends StatefulWidget {
  const ArmiVoiceScreen({super.key});

  @override
  State<ArmiVoiceScreen> createState() => _ArmiVoiceScreenState();
}

class _ArmiVoiceScreenState extends State<ArmiVoiceScreen>
    with TickerProviderStateMixin {
  _VoiceState _voiceState = _VoiceState.ready;

  // 마이크 버튼 펄스
  late final AnimationController _pulseCtrl;
  late final Animation<double> _pulseAnim;

  // 음파 링 3개 (stagger)
  late final AnimationController _wave1;
  late final AnimationController _wave2;
  late final AnimationController _wave3;

  // 카운트다운
  int _countdown = 4;
  Timer? _countdownTimer;

  // 텍스트 입장 애니메이션
  late final AnimationController _textCtrl;
  late final Animation<double> _textFade;

  @override
  void initState() {
    super.initState();

    _pulseCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 800),
    )..repeat(reverse: true);
    _pulseAnim = Tween<double>(begin: 1.0, end: 1.10).animate(
      CurvedAnimation(parent: _pulseCtrl, curve: Curves.easeInOut),
    );

    _wave1 = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1300),
    );
    _wave2 = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1300),
    );
    _wave3 = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1300),
    );

    _textCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 500),
    );
    _textFade = CurvedAnimation(parent: _textCtrl, curve: Curves.easeOut);
    _textCtrl.forward();
  }

  @override
  void dispose() {
    _pulseCtrl.dispose();
    _wave1.dispose();
    _wave2.dispose();
    _wave3.dispose();
    _textCtrl.dispose();
    _countdownTimer?.cancel();
    super.dispose();
  }

  // ── 녹음 시작 ────────────────────────────────────────────────────────────
  void _startListening() {
    if (_voiceState != _VoiceState.ready) return;
    setState(() {
      _voiceState = _VoiceState.listening;
      _countdown = 4;
    });

    // 스태거 파형 애니메이션
    _wave1.repeat();
    Future.delayed(const Duration(milliseconds: 340), () {
      if (mounted) _wave2.repeat();
    });
    Future.delayed(const Duration(milliseconds: 680), () {
      if (mounted) _wave3.repeat();
    });

    // 카운트다운
    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted) {
        t.cancel();
        return;
      }
      setState(() => _countdown--);
      if (_countdown <= 0) {
        t.cancel();
        _finishListening();
      }
    });
  }

  // ── 녹음 완료 → 로딩 화면으로 ───────────────────────────────────────────
  void _finishListening() {
    if (!mounted) return;
    _wave1.stop();
    _wave2.stop();
    _wave3.stop();
    setState(() => _voiceState = _VoiceState.done);

    Navigator.of(context).push(
      TossPageRoute(
        page: ArmiLoadingScreen(
          message: '목소리를 분석하고 있어요',
          subMessage: '잠시만 기다려 주세요...',
          robotState: AssistantUiState.thinking,
          delay: const Duration(milliseconds: 1900),
          nextPageBuilder: (_) =>
              const ArmiResultScreen(success: true, name: '홍길동'),
        ),
      ),
    );
  }

  // ── 취소 / 다시 시도 ─────────────────────────────────────────────────────
  void _cancel() {
    _countdownTimer?.cancel();
    _wave1.stop();
    _wave2.stop();
    _wave3.stop();
    setState(() {
      _voiceState = _VoiceState.ready;
      _countdown = 4;
    });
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
            final isListening = _voiceState == _VoiceState.listening;

            return Column(
              children: [
                // ── 앱 바 ───────────────────────────────────────────────
                Padding(
                  padding: EdgeInsets.symmetric(
                    horizontal: w * 0.05,
                    vertical: h * 0.016,
                  ),
                  child: Row(
                    children: [
                      _CircleButton(
                        onTap: () => Navigator.of(context).pop(),
                        size: h * 0.062,
                        icon: Icons.arrow_back_ios_new_rounded,
                      ),
                      SizedBox(width: w * 0.03),
                      Text(
                        '음성 인식',
                        style: TextStyle(
                          fontSize: h * 0.034,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.textPrimary,
                        ),
                      ),
                    ],
                  ),
                ),

                // ── 로봇 (키워진 캐릭터) ──────────────────────────────────
                Transform.scale(
                  scale: metrics.characterScale,
                  child: SizedBox(
                    width: metrics.characterSize,
                    height: metrics.characterSize,
                    child: AdaptiveAiCore(
                      state: isListening
                          ? AssistantUiState.listening
                          : AssistantUiState.idle,
                      size: metrics.characterSize,
                    ),
                  ),
                ),

                SizedBox(height: h * 0.012),

                // ── 상태 텍스트 (소제목) ─────────────────────────────────
                FadeTransition(
                  opacity: _textFade,
                  child: AnimatedSwitcher(
                    duration: const Duration(milliseconds: 300),
                    child: Text(
                      isListening
                          ? '말씀해 주세요...'
                          : _voiceState == _VoiceState.done
                              ? '인식 완료!'
                              : '마이크 버튼을 눌러 시작하세요',
                      key: ValueKey(_voiceState),
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: metrics.titleSize,
                        fontWeight: FontWeight.w800,
                        color: isListening
                            ? ArmiColors.primaryDeep
                            : ArmiColors.textPrimary,
                      ),
                    ),
                  ),
                ),

                SizedBox(height: h * 0.008),

                // ── 서브 텍스트 (본문) ───────────────────────────────────
                AnimatedSwitcher(
                  duration: const Duration(milliseconds: 250),
                  child: Text(
                    isListening
                        ? '$_countdown초 후 자동으로 완료됩니다'
                        : _voiceState == _VoiceState.done
                            ? ''
                            : '이름을 크고 명확하게 말씀해 주세요',
                    key: ValueKey('sub${_voiceState}_$_countdown'),
                    style: TextStyle(
                      fontSize: metrics.bodySize,
                      fontWeight: FontWeight.w500,
                      color: isListening
                          ? ArmiColors.primary
                          : ArmiColors.textSecondary,
                    ),
                  ),
                ),

                const Spacer(),

                // ── 마이크 버튼 + 파형 ───────────────────────────────────
                SizedBox(
                  width: h * 0.19,
                  height: h * 0.19,
                  child: Stack(
                    alignment: Alignment.center,
                    clipBehavior: Clip.none,
                    children: [
                      // 파형 링
                      if (isListening) ...[
                        _WaveRing(
                          ctrl: _wave1,
                          maxSize: h * 0.17,
                          color: ArmiColors.primaryLight,
                        ),
                        _WaveRing(
                          ctrl: _wave2,
                          maxSize: h * 0.14,
                          color: ArmiColors.primaryLight,
                        ),
                        _WaveRing(
                          ctrl: _wave3,
                          maxSize: h * 0.11,
                          color: ArmiColors.primaryLight,
                        ),
                      ],
                      // 마이크 버튼
                      GestureDetector(
                        onTap: _voiceState == _VoiceState.ready
                            ? _startListening
                            : null,
                        child: AnimatedBuilder(
                          animation: _pulseAnim,
                          builder: (_, child) => Transform.scale(
                            scale: isListening ? _pulseAnim.value : 1.0,
                            child: child,
                          ),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 300),
                            curve: Curves.easeOutCubic,
                            width: h * 0.14,
                            height: h * 0.14,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: isListening
                                  ? ArmiColors.primary
                                  : ArmiColors.primaryTint,
                              boxShadow: [
                                BoxShadow(
                                  color: ArmiColors.primary.withValues(
                                    alpha: isListening ? 0.40 : 0.14,
                                  ),
                                  blurRadius: isListening ? 32 : 18,
                                  spreadRadius: isListening ? 8 : 3,
                                ),
                              ],
                            ),
                            child: Icon(
                              isListening
                                  ? Icons.graphic_eq_rounded
                                  : Icons.mic_rounded,
                              size: h * 0.065,
                              color: isListening
                                  ? Colors.white
                                  : ArmiColors.primary,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),

                SizedBox(height: h * 0.008),

                // ── 취소 버튼 ────────────────────────────────────────────
                AnimatedSwitcher(
                  duration: const Duration(milliseconds: 200),
                  child: isListening
                      ? TextButton.icon(
                          key: const ValueKey('cancel'),
                          onPressed: _cancel,
                          icon: Icon(
                            Icons.stop_circle_outlined,
                            size: h * 0.034,
                            color: ArmiColors.textMuted,
                          ),
                          label: Text(
                            '다시 시도',
                            style: TextStyle(
                              fontSize: h * 0.028,
                              color: ArmiColors.textMuted,
                            ),
                          ),
                        )
                      : SizedBox(
                          key: const ValueKey('empty'),
                          height: h * 0.030,
                        ),
                ),

                SizedBox(height: h * 0.006),

                // ── [테스트용] 다음 버튼 ─────────────────────────────────
                Padding(
                  padding: EdgeInsets.fromLTRB(
                      w * 0.08, 0, w * 0.08, h * 0.010),
                  child: SizedBox(
                    width: double.infinity,
                    height: h * 0.085,
                    child: OutlinedButton.icon(
                      onPressed: _finishListening,
                      icon: Icon(
                        Icons.skip_next_rounded,
                        size: h * 0.038,
                        color: ArmiColors.primaryDeep,
                      ),
                      label: Text(
                        '다음 (테스트)',
                        style: TextStyle(
                          fontSize: h * 0.030,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.primaryDeep,
                          letterSpacing: -0.3,
                        ),
                      ),
                      style: OutlinedButton.styleFrom(
                        side: BorderSide(
                          color: ArmiColors.primaryLight,
                          width: 2.0,
                        ),
                        backgroundColor: ArmiColors.primaryTint,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(h * 0.042),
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

// ── 파형 링 ─────────────────────────────────────────────────────────────────
class _WaveRing extends StatelessWidget {
  const _WaveRing({
    required this.ctrl,
    required this.maxSize,
    required this.color,
  });

  final AnimationController ctrl;
  final double maxSize;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: ctrl,
      builder: (_, __) {
        final t = ctrl.value;
        final scale = 0.75 + t * 0.50;
        final opacity = (1.0 - t).clamp(0.0, 1.0);
        return Transform.scale(
          scale: scale,
          child: Opacity(
            opacity: opacity,
            child: Container(
              width: maxSize,
              height: maxSize,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(color: color, width: 2.8),
              ),
            ),
          ),
        );
      },
    );
  }
}

// ── 원형 아이콘 버튼 ─────────────────────────────────────────────────────────
class _CircleButton extends StatelessWidget {
  const _CircleButton({
    required this.onTap,
    required this.size,
    required this.icon,
  });

  final VoidCallback onTap;
  final double size;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          color: ArmiColors.surfaceSoft,
          borderRadius: BorderRadius.circular(size * 0.35),
        ),
        child: Icon(
          icon,
          size: size * 0.46,
          color: ArmiColors.textSecondary,
        ),
      ),
    );
  }
}
