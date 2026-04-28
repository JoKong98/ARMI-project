import 'dart:async';

import 'package:flutter/material.dart';

import '../voice/armi_voice_page.dart';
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
    _autoTimer?.cancel();
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => const ArmiVoicePage(),
      ),
    );
  }

  void _openConfirming(QuickRequest req) {
    _autoTimer?.cancel();
    setState(() {
      _request = req;
      _screen = ArmiFlowScreen.confirming;
    });
  }

  void _handleConfirmNo() {
    if (_request != QuickRequest.directInput) {
      _goHome();
      return;
    }
    _openRetry();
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
    _request = QuickRequest.directInput;
    _startProgress();
  }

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
          onNo: _handleConfirmNo,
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
            headline: '무엇을\n도와드릴까요?',
            subtitle: '말로 요청하거나 버튼을 눌러주세요',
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
            subtitle: '천천히 말씀해 주세요.',
            helper: ArmiHelperChip(
              metrics: metrics,
              label: '예: 물 좀 가져다줘',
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
            subtitle: '확인 후 바로 전달할게요.',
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
            headline: request.progressHeadline,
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
          message: '요청한 내용을 처리했어요.',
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
    final previewText = controller.text.trim();

    return Column(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                '직접 입력 대화',
                style: TextStyle(
                  fontSize: metrics.heroTitleSize * 0.64,
                  fontWeight: FontWeight.w800,
                  color: ArmiColors.primaryDeep,
                  letterSpacing: -1.0,
                ),
              ),
              SizedBox(height: metrics.smallGap),
              Text(
                '입력한 내용을 위에서 아래로 확인한 뒤 전달할 수 있어요.',
                style: TextStyle(
                  fontSize: metrics.heroSubtitleSize * 1.08,
                  fontWeight: FontWeight.w500,
                  color: ArmiColors.textSecondary,
                  height: 1.4,
                ),
              ),
              SizedBox(height: metrics.sectionGap),
              Expanded(
                child: ArmiSurfaceCard(
                  metrics: metrics,
                  backgroundColor: ArmiColors.surfaceSoft,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        '대화 미리보기',
                        style: TextStyle(
                          fontSize: metrics.promptTextSize * 0.9,
                          fontWeight: FontWeight.w800,
                          color: ArmiColors.primaryDeep,
                        ),
                      ),
                      SizedBox(height: metrics.cardGap),
                      Expanded(
                        child: SingleChildScrollView(
                          physics: const BouncingScrollPhysics(),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              _ChatMetaText(
                                text: '오전 10:30 · 사용자 요청',
                                alignRight: true,
                                fontSize: metrics.progressLabelSize * 0.95,
                              ),
                              SizedBox(height: metrics.smallGap * 0.6),
                              _ChatBubble(
                                text: previewText.isEmpty
                                    ? '예: 어제 수술한 부위가 조금씩 아파요.'
                                    : previewText,
                                alignRight: true,
                                isPrimary: true,
                                fontSize: metrics.inputTextSize * 1.18,
                              ),
                              SizedBox(height: metrics.cardGap * 1.2),
                              _ChatMetaText(
                                text: '오전 10:31 · ARMI 응답',
                                alignRight: false,
                                fontSize: metrics.progressLabelSize * 0.95,
                              ),
                              SizedBox(height: metrics.smallGap * 0.6),
                              _ChatBubble(
                                text: previewText.isEmpty
                                    ? '입력하신 요청을 확인하면 이 자리에서 응답을 보여드릴게요.'
                                    : '입력하신 내용을 확인했어요.\n이 상태로 의료진에게 전달할 준비가 되었어요.',
                                alignRight: false,
                                isPrimary: false,
                                fontSize: metrics.inputTextSize * 1.08,
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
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

class _ChatMetaText extends StatelessWidget {
  const _ChatMetaText({
    required this.text,
    required this.alignRight,
    required this.fontSize,
  });

  final String text;
  final bool alignRight;
  final double fontSize;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: alignRight ? Alignment.centerRight : Alignment.centerLeft,
      child: Text(
        text,
        style: TextStyle(
          fontSize: fontSize,
          fontWeight: FontWeight.w600,
          color: ArmiColors.textMuted,
        ),
      ),
    );
  }
}

class _ChatBubble extends StatelessWidget {
  const _ChatBubble({
    required this.text,
    required this.alignRight,
    required this.isPrimary,
    required this.fontSize,
  });

  final String text;
  final bool alignRight;
  final bool isPrimary;
  final double fontSize;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: alignRight ? Alignment.centerRight : Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 760),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 26, vertical: 22),
          decoration: BoxDecoration(
            color: isPrimary ? ArmiColors.primary : Colors.white,
            borderRadius: BorderRadius.circular(28),
            boxShadow: [
              BoxShadow(
                color: ArmiColors.shadow.withValues(alpha: 0.08),
                blurRadius: 18,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: Text(
            text,
            style: TextStyle(
              fontSize: fontSize,
              fontWeight: FontWeight.w700,
              color: isPrimary ? Colors.white : ArmiColors.textPrimary,
              height: 1.45,
              letterSpacing: -0.4,
            ),
          ),
        ),
      ),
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
            subtitle: '요청을 정확하게 듣지 못했어요.',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiPromptCard(
          metrics: metrics,
          label: '한 번만 더 천천히 말씀해 주세요.',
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
            subtitle: '잠시만 기다려 주세요.',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        ArmiPromptCard(
          metrics: metrics,
          label: '가장 가까운 병동으로 알림을 보내고 있어요.',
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
