import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import 'armi_voice_screen.dart';
import 'onboarding_reveal_line.dart';
import 'tesseract_onboarding_shell.dart';
import 'toss_page_route.dart';

class ArmiWelcomeScreen extends StatelessWidget {
  const ArmiWelcomeScreen({super.key});

  void _start(BuildContext context) {
    Navigator.of(context).push(
      TossPageRoute(page: const ArmiVoiceScreen()),
    );
  }

  @override
  Widget build(BuildContext context) {
    return TesseractOnboardingShell(
      avatarState: ArmiAvatarState.idle,
      title: '안녕하세요.\nARMI 음성 등록을 시작할게요.',
      subtitle: '성함을 한 번 말씀해 주시면 이후 요청을 더 빠르게 도와드릴 수 있어요.',
      content: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 120),
            child: const _InfoTile(
              icon: Icons.mic_none_rounded,
              title: '음성으로 등록',
              body: '버튼을 누르면 성함을 듣고 바로 등록을 진행합니다.',
            ),
          ),
          const SizedBox(height: 16),
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 220),
            child: const _InfoTile(
              icon: Icons.security_rounded,
              title: 'Flutter 내부 테스트 단계',
              body: '현재는 내부 STT/TTS로 먼저 검증하고 있으며, 이후 백엔드 API로 교체할 예정입니다.',
            ),
          ),
          const SizedBox(height: 20),
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 320),
            child: Text(
              '등록이 끝나면 바로 새 ARMI 메인 화면으로 이동합니다.',
              style: const TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.w600,
                color: ArmiColors.textMuted,
                height: 1.5,
              ),
            ),
          ),
        ],
      ),
      footer: SizedBox(
        width: double.infinity,
        child: OnboardingRevealLine(
          delay: const Duration(milliseconds: 420),
          beginOffset: const Offset(0, 0.18),
          child: FilledButton.icon(
            onPressed: () => _start(context),
            icon: const Icon(Icons.mic_rounded),
            label: const Text('음성 등록 시작'),
            style: FilledButton.styleFrom(
              backgroundColor: ArmiColors.primary,
              foregroundColor: Colors.white,
              minimumSize: const Size.fromHeight(66),
              textStyle: const TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.w800,
              ),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(999),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _InfoTile extends StatelessWidget {
  const _InfoTile({
    required this.icon,
    required this.title,
    required this.body,
  });

  final IconData icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.7),
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: ArmiColors.border.withValues(alpha: 0.8)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 56,
            height: 56,
            decoration: BoxDecoration(
              color: ArmiColors.primaryTint,
              borderRadius: BorderRadius.circular(18),
            ),
            child: Icon(icon, color: ArmiColors.primary, size: 30),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.w800,
                    color: ArmiColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  body,
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w600,
                    color: ArmiColors.textSecondary,
                    height: 1.55,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
