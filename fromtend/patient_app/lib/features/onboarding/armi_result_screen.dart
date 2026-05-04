import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../screens/patient_tesseract_home_screen.dart';
import '../../theme/armi_colors.dart';
import 'armi_voice_screen.dart';
import 'onboarding_reveal_line.dart';
import 'tesseract_onboarding_shell.dart';
import 'toss_page_route.dart';

class ArmiResultScreen extends StatelessWidget {
  const ArmiResultScreen({
    super.key,
    required this.success,
    this.name = '',
  });

  final bool success;
  final String name;

  @override
  Widget build(BuildContext context) {
    final resolvedName = name.trim();
    final title = success
        ? '$resolvedName 님,\n등록이 완료되었어요.'
        : '이름을 다시 들려주세요.';
    final subtitle = success
        ? '이제 새 ARMI 메인 화면으로 이동할 수 있어요.'
        : '인식이 어려웠어요. 다시 한 번 또렷하게 말씀해 주세요.';

    return TesseractOnboardingShell(
      avatarState:
          success ? ArmiAvatarState.confirm : ArmiAvatarState.confused,
      title: title,
      subtitle: subtitle,
      content: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 120),
            child: Container(
              width: double.infinity,
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: success
                    ? ArmiColors.primaryTint.withValues(alpha: 0.72)
                    : const Color(0xFFFFF3EF),
                borderRadius: BorderRadius.circular(24),
                border: Border.all(
                  color: success
                      ? ArmiColors.border.withValues(alpha: 0.85)
                      : const Color(0xFFFFD6CC),
                ),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    success ? '등록 완료' : '등록 재시도',
                    style: TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.w800,
                      color: success
                          ? ArmiColors.primaryDeep
                          : ArmiColors.nurseCall,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    success
                        ? '음성 등록은 현재 Flutter 내부 STT/TTS 흐름으로 먼저 검증했습니다.'
                        : '마이크에 조금 더 가까이 대고 성함만 짧게 말씀해 주세요.',
                    style: const TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w600,
                      color: ArmiColors.textSecondary,
                      height: 1.6,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
      footer: Row(
        children: [
          if (!success) ...[
            Expanded(
              child: OutlinedButton(
                onPressed: () {
                  Navigator.of(context).pushReplacement(
                    TossPageRoute(page: const ArmiVoiceScreen()),
                  );
                },
                style: OutlinedButton.styleFrom(
                  foregroundColor: ArmiColors.textPrimary,
                  side: BorderSide(
                    color: ArmiColors.border.withValues(alpha: 0.9),
                  ),
                  minimumSize: const Size.fromHeight(66),
                  textStyle: const TextStyle(
                    fontSize: 21,
                    fontWeight: FontWeight.w800,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
                child: const Text('다시 등록'),
              ),
            ),
            const SizedBox(width: 12),
          ],
          Expanded(
            child: FilledButton(
              onPressed: () {
                Navigator.of(context).pushAndRemoveUntil(
                  TossPageRoute(page: const PatientTesseractHomeScreen()),
                  (_) => false,
                );
              },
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
              child: Text(success ? '메인 화면으로' : '건너뛰고 시작'),
            ),
          ),
        ],
      ),
    );
  }
}
