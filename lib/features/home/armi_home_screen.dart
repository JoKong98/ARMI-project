import 'dart:async';

import 'package:flutter/material.dart';

import '../../theme/armi_colors.dart';
import 'models/armi_flow_screen.dart';
import 'models/assistant_ui_state.dart';
import 'models/quick_request.dart';
import 'widgets/armi_action_buttons.dart';
import 'widgets/armi_completed_check.dart';
import 'widgets/armi_confirm_card.dart';
import 'widgets/armi_hero_section.dart';
import 'widgets/armi_progress_stepper.dart';
import 'widgets/armi_quick_dock.dart';
import 'widgets/armi_screen_metrics.dart';
import 'widgets/armi_status_card.dart';
import 'widgets/armi_top_bar.dart';

/// ARMI 메인 컨테이너.
/// 모든 화면 상태를 [ArmiFlowScreen]으로 전환하며, 화면 전환은 AnimatedSwitcher로
/// 일관된 fade + slide-up 트랜지션을 사용한다.
///
/// Mock 흐름:
///   home → listening → confirming → progress(자동 단계 전환) → completed → home
///   listening 도중 취소 → home
///   directInput → progress (확인 후) → completed
///   요청 실패/잘못 들음 → retry → listening 또는 directInput
///   nurse call → emergency → 호출 취소로 home 복귀
class ArmiHomeScreen extends StatefulWidget {
  const ArmiHomeScreen({super.key});

  @override
  State<ArmiHomeScreen> createState() => _ArmiHomeScreenState();
}

class _ArmiHomeScreenState extends State<ArmiHomeScreen> {
  ArmiFlowScreen _screen = ArmiFlowScreen.home;
  QuickRequest? _request;
  int _progressStep = 0;
  Timer? _autoTimer;

  final TextEditingController _noteController = TextEditingController();

  static const _quickRequests = <QuickRequest>[
    QuickRequest.water,
    QuickRequest.phone,
    QuickRequest.tissue,
    QuickRequest.towel,
  ];

  @override
  void dispose() {
    _autoTimer?.cancel();
    _noteController.dispose();
    super.dispose();
  }

  // ── 상태 전환 ──────────────────────────────────────────────────────────────

  void _setScreen(ArmiFlowScreen next) {
    _autoTimer?.cancel();
    setState(() => _screen = next);
  }

  void _goHome() {
    _autoTimer?.cancel();
    setState(() {
      _screen = ArmiFlowScreen.home;
      _request = null;
      _progressStep = 0;
    });
  }

  void _openListening() {
    _setScreen(ArmiFlowScreen.listening);
    // Mock: 1.6s 후 인식 완료된 것처럼 confirming으로
    _autoTimer = Timer(const Duration(milliseconds: 1600), () {
      if (!mounted) return;
      _openConfirming(QuickRequest.water); // 데모용 기본값
    });
  }

  void _openConfirming(QuickRequest req) {
    _autoTimer?.cancel();
    setState(() {
      _request = req;
      _screen = ArmiFlowScreen.confirming;
    });
  }

  void _startProgress() {
    final req = _request ?? QuickRequest.water;
    _autoTimer?.cancel();
    setState(() {
      _request = req;
      _progressStep = 0;
      _screen = ArmiFlowScreen.progress;
    });
    _scheduleNextProgressStep(req);
  }

  void _scheduleNextProgressStep(QuickRequest req) {
    _autoTimer?.cancel();
    _autoTimer = Timer(const Duration(milliseconds: 1500), () {
      if (!mounted) return;
      final last = req.progressSteps.length - 1;
      if (_progressStep >= last) {
        _openCompleted();
      } else {
        setState(() => _progressStep++);
        _scheduleNextProgressStep(req);
      }
    });
  }

  void _openCompleted() {
    _autoTimer?.cancel();
    setState(() => _screen = ArmiFlowScreen.completed);
    // 자동 홈 복귀 (3.0s)
    _autoTimer = Timer(const Duration(milliseconds: 3000), () {
      if (!mounted) return;
      _goHome();
    });
  }

  void _openDirectInput() => _setScreen(ArmiFlowScreen.directInput);

  void _openRetry() => _setScreen(ArmiFlowScreen.retry);

  void _openEmergency() => _setScreen(ArmiFlowScreen.emergency);

  void _submitDirectInput() {
    final text = _noteController.text.trim();
    if (text.isEmpty) {
      _openRetry();
      return;
    }
    _openConfirming(QuickRequest.directInput);
  }

  // ── 빌드 ──────────────────────────────────────────────────────────────────

  QuickRequest get _activeRequest => _request ?? QuickRequest.water;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: ArmiColors.pageBackground,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final metrics = ArmiScreenMetrics.fromConstraints(constraints);

            return Padding(
              padding: EdgeInsets.all(metrics.outerPadding),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(metrics.panelRadius),
                child: Container(
                  decoration: const BoxDecoration(
                    color: ArmiColors.background,
                  ),
                  child: Padding(
                    padding: EdgeInsets.all(metrics.innerPadding),
                    child: Column(
                      children: [
                        ArmiTopBar(
                          metrics: metrics,
                          onNurseCallTap: _openEmergency,
                        ),
                        SizedBox(height: metrics.topGap),
                        Expanded(
                          child: AnimatedSwitcher(
                            duration: const Duration(milliseconds: 320),
                            switchInCurve: Curves.easeOutCubic,
                            switchOutCurve: Curves.easeInCubic,
                            transitionBuilder: (child, anim) => FadeTransition(
                              opacity: anim,
                              child: SlideTransition(
                                position: Tween<Offset>(
                                  begin: const Offset(0, 0.04),
                                  end: Offset.zero,
                                ).animate(anim),
                                child: child,
                              ),
                            ),
                            child: KeyedSubtree(
                              key: ValueKey(_screen),
                              child: _buildBody(metrics),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  Widget _buildBody(ArmiScreenMetrics m) {
    switch (_screen) {
      case ArmiFlowScreen.home:
        return _HomeBody(
          metrics: m,
          onListenTap: _openListening,
          onRequestTap: (req) => _openConfirming(req),
          onDirectInputTap: _openDirectInput,
        );
      case ArmiFlowScreen.listening:
        return _ListeningBody(
          metrics: m,
          onCancel: _goHome,
          onDirectInput: _openDirectInput,
        );
      case ArmiFlowScreen.confirming:
        return _ConfirmingBody(
          metrics: m,
          request: _activeRequest,
          onYes: _startProgress,
          onNo: _openRetry,
        );
      case ArmiFlowScreen.progress:
        return _ProgressBody(
          metrics: m,
          request: _activeRequest,
          step: _progressStep,
        );
      case ArmiFlowScreen.completed:
        return _CompletedBody(
          metrics: m,
          request: _activeRequest,
          onHome: _goHome,
        );
      case ArmiFlowScreen.directInput:
        return _DirectInputBody(
          metrics: m,
          controller: _noteController,
          onSubmit: _submitDirectInput,
          onHome: _goHome,
        );
      case ArmiFlowScreen.retry:
        return _RetryBody(
          metrics: m,
          onListen: _openListening,
          onDirectInput: _openDirectInput,
        );
      case ArmiFlowScreen.emergency:
        return _EmergencyBody(
          metrics: m,
          onCancel: _goHome,
        );
    }
  }
}

// ── 화면별 body ──────────────────────────────────────────────────────────────

class _HomeBody extends StatelessWidget {
  const _HomeBody({
    required this.metrics,
    required this.onListenTap,
    required this.onRequestTap,
    required this.onDirectInputTap,
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onListenTap;
  final ValueChanged<QuickRequest> onRequestTap;
  final VoidCallback onDirectInputTap;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.idle,
            headline: '무엇이\n필요하세요?',
            primaryAction: PrimaryActionButton(
              metrics: metrics,
              label: '말로 요청하기',
              icon: Icons.mic_none_rounded,
              onTap: onListenTap,
            ),
          ),
        ),
        SizedBox(height: metrics.bottomDockTopGap),
        ArmiQuickDock(
          metrics: metrics,
          requests: _ArmiHomeScreenState._quickRequests,
          onRequestTap: onRequestTap,
          onDirectInputTap: onDirectInputTap,
        ),
      ],
    );
  }
}

class _ListeningBody extends StatelessWidget {
  const _ListeningBody({
    required this.metrics,
    required this.onCancel,
    required this.onDirectInput,
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onCancel;
  final VoidCallback onDirectInput;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.listening,
            headline: '듣고 있어요',
            subtitle: '천천히 말씀해 주세요',
            helper: ArmiHelperChip(
              metrics: metrics,
              label: '예: 물 가져다줘',
              icon: Icons.chat_bubble_outline_rounded,
            ),
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ActionRow(
          metrics: metrics,
          primaryLabel: '취소',
          primaryIcon: Icons.mic_off_rounded,
          onPrimaryTap: onCancel,
          secondaryLabel: '직접 입력',
          secondaryIcon: Icons.keyboard_alt_outlined,
          onSecondaryTap: onDirectInput,
        ),
      ],
    );
  }
}

class _ConfirmingBody extends StatelessWidget {
  const _ConfirmingBody({
    required this.metrics,
    required this.request,
    required this.onYes,
    required this.onNo,
  });

  final ArmiScreenMetrics metrics;
  final QuickRequest request;
  final VoidCallback onYes;
  final VoidCallback onNo;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.thinking,
            headline: '이 요청이\n맞나요?',
            subtitle: '확인 후 바로 도와드릴게요',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiConfirmCard(
          metrics: metrics,
          requestLabel: request.confirmHeadline,
          onYes: onYes,
          onNo: onNo,
        ),
      ],
    );
  }
}

class _ProgressBody extends StatelessWidget {
  const _ProgressBody({
    required this.metrics,
    required this.request,
    required this.step,
  });

  final ArmiScreenMetrics metrics;
  final QuickRequest request;
  final int step;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.yes,
            headline: '조심히\n도와드리는 중이에요',
            subtitle: request.progressSubtitle,
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiProgressStepper(
          metrics: metrics,
          steps: request.progressSteps,
          currentStep: step,
        ),
      ],
    );
  }
}

class _CompletedBody extends StatelessWidget {
  const _CompletedBody({
    required this.metrics,
    required this.request,
    required this.onHome,
  });

  final ArmiScreenMetrics metrics;
  final QuickRequest request;
  final VoidCallback onHome;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.yes,
            headline: '완료했어요',
            subtitle: request.completedHeadline.replaceAll('\n', ' '),
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiCompletedCheck(
          metrics: metrics,
          message: '필요한 게 더 있으신가요?',
        ),
        SizedBox(height: metrics.sectionGap),
        SingleActionButton(
          metrics: metrics,
          label: '홈으로',
          tone: SingleActionTone.soft,
          onTap: onHome,
        ),
      ],
    );
  }
}

class _DirectInputBody extends StatelessWidget {
  const _DirectInputBody({
    required this.metrics,
    required this.controller,
    required this.onSubmit,
    required this.onHome,
  });

  final ArmiScreenMetrics metrics;
  final TextEditingController controller;
  final VoidCallback onSubmit;
  final VoidCallback onHome;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.thinking,
            headline: '직접 입력',
            subtitle: '원하시는 내용을 천천히 적어 주세요',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiInputCard(metrics: metrics, controller: controller),
        SizedBox(height: metrics.sectionGap),
        ActionRow(
          metrics: metrics,
          primaryLabel: '전달하기',
          primaryIcon: Icons.send_rounded,
          onPrimaryTap: onSubmit,
          secondaryLabel: '홈으로',
          secondaryIcon: Icons.home_outlined,
          onSecondaryTap: onHome,
        ),
      ],
    );
  }
}

class _RetryBody extends StatelessWidget {
  const _RetryBody({
    required this.metrics,
    required this.onListen,
    required this.onDirectInput,
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onListen;
  final VoidCallback onDirectInput;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.jump,
            headline: '다시 확인이\n필요해요',
            subtitle: '요청을 정확히 듣지 못했어요',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiPromptCard(
          metrics: metrics,
          label: '한 번만 다시 천천히 말씀해 주세요',
          icon: Icons.mic_none_rounded,
          tintColor: ArmiColors.warning,
          tintSoft: const Color(0xFFFFF4E0),
          backgroundColor: const Color(0xFFFFF8EE),
        ),
        SizedBox(height: metrics.sectionGap),
        ActionRow(
          metrics: metrics,
          primaryLabel: '다시 말하기',
          primaryIcon: Icons.mic_none_rounded,
          onPrimaryTap: onListen,
          secondaryLabel: '직접 입력',
          secondaryIcon: Icons.keyboard_alt_outlined,
          onSecondaryTap: onDirectInput,
        ),
      ],
    );
  }
}

class _EmergencyBody extends StatelessWidget {
  const _EmergencyBody({required this.metrics, required this.onCancel});

  final ArmiScreenMetrics metrics;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ArmiHeroSection(
            metrics: metrics,
            state: AssistantUiState.alert,
            headline: '간호사를\n호출하고 있어요',
            subtitle: '잠시만 기다려 주세요',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiPromptCard(
          metrics: metrics,
          label: '가장 가까운 병동으로 알림을 보냈어요',
          icon: Icons.notifications_active_rounded,
          tintColor: ArmiColors.nurseCall,
          tintSoft: const Color(0xFFFFEBEE),
          backgroundColor: ArmiColors.nurseCallSoft,
        ),
        SizedBox(height: metrics.sectionGap),
        SingleActionButton(
          metrics: metrics,
          label: '호출 취소',
          tone: SingleActionTone.soft,
          onTap: onCancel,
        ),
      ],
    );
  }
}
