import 'dart:async';

import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import 'onboarding_reveal_line.dart';
import 'tesseract_onboarding_shell.dart';
import 'toss_page_route.dart';

class ArmiLoadingScreen extends StatefulWidget {
  const ArmiLoadingScreen({
    super.key,
    required this.message,
    required this.nextPageBuilder,
    this.subMessage = '',
    this.delay = const Duration(milliseconds: 1800),
  });

  final String message;
  final String subMessage;
  final WidgetBuilder nextPageBuilder;
  final Duration delay;

  @override
  State<ArmiLoadingScreen> createState() => _ArmiLoadingScreenState();
}

class _ArmiLoadingScreenState extends State<ArmiLoadingScreen> {
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer(widget.delay, _goNext);
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  void _goNext() {
    if (!mounted) return;
    Navigator.of(context).pushReplacement(
      TossPageRoute(page: widget.nextPageBuilder(context)),
    );
  }

  @override
  Widget build(BuildContext context) {
    return TesseractOnboardingShell(
      avatarState: ArmiAvatarState.thinking,
      title: widget.message,
      subtitle: widget.subMessage.isEmpty ? '잠시만 기다려 주세요.' : widget.subMessage,
      content: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 120),
            child: Text(
              'ARMI가 등록 정보를 확인하고 있어요.',
              style: const TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.w700,
                color: Color(0xFF41566E),
              ),
            ),
          ),
          const SizedBox(height: 24),
          const _LoadingBars(),
          const Spacer(),
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 260),
            child: Text(
              '현재는 Flutter 내부에서 STT/TTS와 등록 흐름을 먼저 검증하는 단계입니다.',
              style: const TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.w600,
                color: Color(0xFF6C8094),
                height: 1.6,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _LoadingBars extends StatefulWidget {
  const _LoadingBars();

  @override
  State<_LoadingBars> createState() => _LoadingBarsState();
}

class _LoadingBarsState extends State<_LoadingBars>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1100),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        return Row(
          children: List.generate(4, (index) {
            final t = (_controller.value + index * 0.18) % 1.0;
            final width = 42 + (1 - (t - 0.5).abs() * 2) * 48;
            return Expanded(
              child: Padding(
                padding: const EdgeInsets.only(right: 10),
                child: Align(
                  alignment: Alignment.centerLeft,
                  child: Container(
                    width: width,
                    height: 14,
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(999),
                      gradient: const LinearGradient(
                        colors: [
                          Color(0xFFB8D7FF),
                          Color(0xFF6AA9FF),
                        ],
                      ),
                    ),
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
