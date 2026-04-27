import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../theme/armi_colors.dart';
import 'models/armi_flow_screen.dart';
import 'models/assistant_ui_state.dart';
import 'models/quick_request.dart';
import 'widgets/adaptive_ai_core.dart';
import 'widgets/quick_action_button.dart';

class ArmiHomeScreen extends StatefulWidget {
  const ArmiHomeScreen({super.key});

  @override
  State<ArmiHomeScreen> createState() => _ArmiHomeScreenState();
}

class _ArmiHomeScreenState extends State<ArmiHomeScreen> {
  ArmiFlowScreen _currentScreen = ArmiFlowScreen.home;
  QuickRequest? _selectedRequest;
  final TextEditingController _noteController = TextEditingController();

  @override
  void dispose() {
    _noteController.dispose();
    super.dispose();
  }

  void _goHome() {
    setState(() {
      _currentScreen = ArmiFlowScreen.home;
    });
  }

  void _openListening() {
    setState(() {
      _currentScreen = ArmiFlowScreen.listening;
    });
  }

  void _openProgress(QuickRequest request) {
    setState(() {
      _selectedRequest = request;
      _currentScreen = ArmiFlowScreen.progress;
    });
  }

  void _openDirectInput() {
    setState(() {
      _currentScreen = ArmiFlowScreen.directInput;
    });
  }

  void _openRetry() {
    setState(() {
      _currentScreen = ArmiFlowScreen.retry;
    });
  }

  void _openEmergency() {
    setState(() {
      _currentScreen = ArmiFlowScreen.emergency;
    });
  }

  void _submitDirectInput() {
    final text = _noteController.text.trim();
    if (text.isEmpty) {
      _openRetry();
      return;
    }

    _openProgress(QuickRequest.directInput);
  }

  QuickRequest get _activeRequest => _selectedRequest ?? QuickRequest.water;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: ArmiColors.pageBackground,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final metrics = _ScreenMetrics.fromConstraints(constraints);

            return Padding(
              padding: EdgeInsets.all(metrics.outerPadding),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(metrics.panelRadius),
                child: Container(
                  decoration: const BoxDecoration(
                    color: ArmiColors.background,
                  ),
                  child: Stack(
                    children: [
                      _BackgroundDecor(metrics: metrics),
                      Padding(
                        padding: EdgeInsets.fromLTRB(
                          metrics.innerPadding,
                          metrics.innerPadding,
                          metrics.innerPadding,
                          metrics.innerPadding,
                        ),
                        child: Column(
                          children: [
                            _TopBar(
                              metrics: metrics,
                              onNurseCallTap: _openEmergency,
                            ),
                            SizedBox(height: metrics.topGap),
                            Expanded(
                              child: AnimatedSwitcher(
                                duration: const Duration(milliseconds: 260),
                                switchInCurve: Curves.easeOutCubic,
                                switchOutCurve: Curves.easeInCubic,
                                child: KeyedSubtree(
                                  key: ValueKey(_currentScreen),
                                  child: _buildCurrentScreen(metrics),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  Widget _buildCurrentScreen(_ScreenMetrics metrics) {
    switch (_currentScreen) {
      case ArmiFlowScreen.home:
        return _buildHomeScreen(metrics);
      case ArmiFlowScreen.listening:
        return _buildListeningScreen(metrics);
      case ArmiFlowScreen.progress:
        return _buildProgressScreen(metrics, _activeRequest);
      case ArmiFlowScreen.directInput:
        return _buildDirectInputScreen(metrics);
      case ArmiFlowScreen.retry:
        return _buildRetryScreen(metrics);
      case ArmiFlowScreen.emergency:
        return _buildEmergencyScreen(metrics);
    }
  }

  Widget _buildHomeScreen(_ScreenMetrics metrics) {
    return Column(
      children: [
        Expanded(
          child: _HeroSection(
            metrics: metrics,
            state: AssistantUiState.idle,
            headline: '무엇을\n도와드릴까요?',
            subtitle: '말로 요청하거나 버튼을 눌러주세요',
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        SizedBox(
          height: metrics.requestCardHeight,
          child: Row(
            children: [
              for (final request in [
                QuickRequest.water,
                QuickRequest.phone,
                QuickRequest.tissue,
                QuickRequest.towel,
              ]) ...[
                Expanded(
                  child: QuickActionButton(
                    label: request.label,
                    icon: request.icon,
                    size: Size(metrics.requestCardWidth, metrics.requestCardHeight),
                    isSelected: _selectedRequest == request,
                    onTap: () => _openProgress(request),
                  ),
                ),
                if (request != QuickRequest.towel)
                  SizedBox(width: metrics.cardGap),
              ],
            ],
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        _ActionRow(
          metrics: metrics,
          primaryLabel: '말로 요청하기',
          primaryIcon: Icons.mic_none_rounded,
          onPrimaryTap: _openListening,
          secondaryLabel: '직접 입력',
          secondaryIcon: Icons.keyboard_alt_outlined,
          onSecondaryTap: _openDirectInput,
        ),
      ],
    );
  }

  Widget _buildListeningScreen(_ScreenMetrics metrics) {
    return Column(
      children: [
        Expanded(
          child: _HeroSection(
            metrics: metrics,
            state: AssistantUiState.listening,
            headline: '듣고 있어요',
            subtitle: '원하시는 내용을 말씀해 주세요',
            helper: _HelperChip(
              metrics: metrics,
              label: '예: 물 가져다줘',
              icon: Icons.chat_bubble_outline_rounded,
            ),
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        _ActionRow(
          metrics: metrics,
          primaryLabel: '취소',
          primaryIcon: Icons.mic_none_rounded,
          onPrimaryTap: _goHome,
          secondaryLabel: '직접 입력',
          secondaryIcon: Icons.keyboard_alt_outlined,
          onSecondaryTap: _openDirectInput,
        ),
      ],
    );
  }

  Widget _buildProgressScreen(_ScreenMetrics metrics, QuickRequest request) {
    return Column(
      children: [
        Expanded(
          child: _HeroSection(
            metrics: metrics,
            state: request == QuickRequest.directInput
                ? AssistantUiState.speaking
                : AssistantUiState.yes,
            headline: request.progressHeadline,
            subtitle: request.progressSubtitle,
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        _ProgressCard(
          metrics: metrics,
          request: request,
        ),
        SizedBox(height: metrics.sectionGap),
        _SingleActionButton(
          metrics: metrics,
          label: '확인',
          onTap: _goHome,
        ),
      ],
    );
  }

  Widget _buildDirectInputScreen(_ScreenMetrics metrics) {
    return Column(
      children: [
        Expanded(
          child: _HeroSection(
            metrics: metrics,
            state: AssistantUiState.thinking,
            headline: '직접 입력',
            subtitle: '원하시는 내용을 천천히 적어 주세요',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        _InputCard(
          metrics: metrics,
          controller: _noteController,
        ),
        SizedBox(height: metrics.sectionGap),
        _ActionRow(
          metrics: metrics,
          primaryLabel: '전달하기',
          primaryIcon: Icons.send_rounded,
          onPrimaryTap: _submitDirectInput,
          secondaryLabel: '홈으로',
          secondaryIcon: Icons.home_outlined,
          onSecondaryTap: _goHome,
        ),
      ],
    );
  }

  Widget _buildRetryScreen(_ScreenMetrics metrics) {
    return Column(
      children: [
        Expanded(
          child: _HeroSection(
            metrics: metrics,
            state: AssistantUiState.jump,
            headline: '다시\n말씀해 주세요',
            subtitle: '잘 듣지 못했어요',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        _PromptCard(
          metrics: metrics,
          label: '천천히 다시 말씀해 주세요',
          icon: Icons.mic_none_rounded,
        ),
        SizedBox(height: metrics.sectionGap),
        _ActionRow(
          metrics: metrics,
          primaryLabel: '다시 말하기',
          primaryIcon: Icons.mic_none_rounded,
          onPrimaryTap: _openListening,
          secondaryLabel: '직접 입력',
          secondaryIcon: Icons.keyboard_alt_outlined,
          onSecondaryTap: _openDirectInput,
        ),
      ],
    );
  }

  Widget _buildEmergencyScreen(_ScreenMetrics metrics) {
    return Column(
      children: [
        Expanded(
          child: _HeroSection(
            metrics: metrics,
            state: AssistantUiState.alert,
            headline: '간호사를\n호출하고 있어요',
            subtitle: '가장 가까운 병동으로 알림을 보내고 있어요',
            compactCharacter: true,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        _EmergencyCard(metrics: metrics),
        SizedBox(height: metrics.sectionGap),
        _SingleActionButton(
          metrics: metrics,
          label: '홈으로',
          onTap: _goHome,
        ),
      ],
    );
  }
}

class _TopBar extends StatelessWidget {
  const _TopBar({
    required this.metrics,
    required this.onNurseCallTap,
  });

  final _ScreenMetrics metrics;
  final VoidCallback onNurseCallTap;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Container(
          width: metrics.hospitalBadgeSize,
          height: metrics.hospitalBadgeSize,
          decoration: BoxDecoration(
            color: ArmiColors.primaryTint,
            borderRadius: BorderRadius.circular(metrics.hospitalBadgeSize * 0.28),
          ),
          child: Icon(
            Icons.add_rounded,
            color: ArmiColors.primary,
            size: metrics.hospitalBadgeSize * 0.52,
          ),
        ),
        SizedBox(width: metrics.smallGap),
        Text(
          '행복병원 | 501호',
          style: TextStyle(
            fontSize: metrics.topLabelSize,
            fontWeight: FontWeight.w700,
            color: ArmiColors.textPrimary,
            letterSpacing: -0.4,
          ),
        ),
        const Spacer(),
        _NurseCallButton(
          metrics: metrics,
          onTap: onNurseCallTap,
        ),
      ],
    );
  }
}

class _HeroSection extends StatelessWidget {
  const _HeroSection({
    required this.metrics,
    required this.state,
    required this.headline,
    required this.subtitle,
    this.helper,
    this.compactCharacter = false,
  });

  final _ScreenMetrics metrics;
  final AssistantUiState state;
  final String headline;
  final String subtitle;
  final Widget? helper;
  final bool compactCharacter;

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Expanded(
          flex: 42,
          child: Padding(
            padding: EdgeInsets.only(left: metrics.heroInset),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  headline,
                  style: TextStyle(
                    fontSize: metrics.heroTitleSize,
                    fontWeight: FontWeight.w800,
                    height: 1.04,
                    color: ArmiColors.primary,
                    letterSpacing: -1.8,
                  ),
                ),
                SizedBox(height: metrics.textGap),
                Text(
                  subtitle,
                  style: TextStyle(
                    fontSize: metrics.heroSubtitleSize,
                    fontWeight: FontWeight.w600,
                    color: ArmiColors.textPrimary,
                    letterSpacing: -0.4,
                  ),
                ),
                if (helper != null) ...[
                  SizedBox(height: metrics.helperGap),
                  helper!,
                ],
              ],
            ),
          ),
        ),
        Expanded(
          flex: 34,
          child: Center(
            child: SizedBox(
              width: compactCharacter
                  ? metrics.characterSize * 0.86
                  : metrics.characterSize,
              height: compactCharacter
                  ? metrics.characterSize * 0.86
                  : metrics.characterSize,
              child: AdaptiveAiCore(
                state: state,
                size: compactCharacter
                    ? metrics.characterSize * 0.86
                    : metrics.characterSize,
              ),
            ),
          ),
        ),
      ],
    );
  }
}

class _HelperChip extends StatelessWidget {
  const _HelperChip({
    required this.metrics,
    required this.label,
    required this.icon,
  });

  final _ScreenMetrics metrics;
  final String label;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: metrics.helperHorizontalPadding,
        vertical: metrics.helperVerticalPadding,
      ),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: ArmiColors.border),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.shadow.withAlphaValue(0.11),
            blurRadius: 20,
            offset: const Offset(0, 10),
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: metrics.helperIconCircle,
            height: metrics.helperIconCircle,
            decoration: const BoxDecoration(
              shape: BoxShape.circle,
              color: ArmiColors.iconCircle,
            ),
            child: Icon(
              icon,
              color: ArmiColors.primary,
              size: metrics.helperIconCircle * 0.52,
            ),
          ),
          SizedBox(width: metrics.smallGap),
          Text(
            label,
            style: TextStyle(
              fontSize: metrics.helperTextSize,
              fontWeight: FontWeight.w800,
              color: ArmiColors.primaryDeep,
              letterSpacing: -0.4,
            ),
          ),
        ],
      ),
    );
  }
}

class _ActionRow extends StatelessWidget {
  const _ActionRow({
    required this.metrics,
    required this.primaryLabel,
    required this.primaryIcon,
    required this.onPrimaryTap,
    required this.secondaryLabel,
    required this.secondaryIcon,
    required this.onSecondaryTap,
  });

  final _ScreenMetrics metrics;
  final String primaryLabel;
  final IconData primaryIcon;
  final VoidCallback onPrimaryTap;
  final String secondaryLabel;
  final IconData secondaryIcon;
  final VoidCallback onSecondaryTap;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          flex: 5,
          child: _PrimaryActionButton(
            metrics: metrics,
            label: primaryLabel,
            icon: primaryIcon,
            onTap: onPrimaryTap,
          ),
        ),
        SizedBox(width: metrics.cardGap),
        Expanded(
          flex: 3,
          child: _SecondaryActionButton(
            metrics: metrics,
            label: secondaryLabel,
            icon: secondaryIcon,
            onTap: onSecondaryTap,
          ),
        ),
      ],
    );
  }
}

class _PrimaryActionButton extends StatelessWidget {
  const _PrimaryActionButton({
    required this.metrics,
    required this.label,
    required this.icon,
    required this.onTap,
  });

  final _ScreenMetrics metrics;
  final String label;
  final IconData icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: metrics.actionHeight,
      child: ElevatedButton(
        onPressed: onTap,
        style: ElevatedButton.styleFrom(
          backgroundColor: ArmiColors.primary,
          foregroundColor: Colors.white,
          elevation: 0,
          padding: EdgeInsets.symmetric(horizontal: metrics.actionHorizontalPadding),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(metrics.actionHeight * 0.5),
          ),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              width: metrics.actionIconCircle,
              height: metrics.actionIconCircle,
              decoration: const BoxDecoration(
                color: Colors.white,
                shape: BoxShape.circle,
              ),
              child: Icon(
                icon,
                color: ArmiColors.primary,
                size: metrics.actionIconCircle * 0.52,
              ),
            ),
            SizedBox(width: metrics.smallGap),
            Flexible(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: metrics.actionTextSize,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.8,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SecondaryActionButton extends StatelessWidget {
  const _SecondaryActionButton({
    required this.metrics,
    required this.label,
    required this.icon,
    required this.onTap,
  });

  final _ScreenMetrics metrics;
  final String label;
  final IconData icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: metrics.actionHeight,
      child: OutlinedButton(
        onPressed: onTap,
        style: OutlinedButton.styleFrom(
          side: BorderSide(color: ArmiColors.primaryLight, width: 2),
          backgroundColor: Colors.white,
          foregroundColor: ArmiColors.primary,
          padding: EdgeInsets.symmetric(horizontal: metrics.actionHorizontalPadding),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(metrics.actionHeight * 0.5),
          ),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              icon,
              size: metrics.secondaryIconSize,
            ),
            SizedBox(width: metrics.smallGap),
            Flexible(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: metrics.actionTextSize * 0.92,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.7,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SingleActionButton extends StatelessWidget {
  const _SingleActionButton({
    required this.metrics,
    required this.label,
    required this.onTap,
  });

  final _ScreenMetrics metrics;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      height: metrics.singleActionHeight,
      child: OutlinedButton(
        onPressed: onTap,
        style: OutlinedButton.styleFrom(
          side: BorderSide(color: ArmiColors.primaryLight, width: 2),
          backgroundColor: Colors.white,
          foregroundColor: ArmiColors.primary,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(metrics.singleActionHeight * 0.5),
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: metrics.actionTextSize,
            fontWeight: FontWeight.w800,
          ),
        ),
      ),
    );
  }
}

class _ProgressCard extends StatelessWidget {
  const _ProgressCard({
    required this.metrics,
    required this.request,
  });

  final _ScreenMetrics metrics;
  final QuickRequest request;

  @override
  Widget build(BuildContext context) {
    final steps = request.progressSteps;

    return _SurfaceCard(
      metrics: metrics,
      child: Column(
        children: [
          Row(
            children: [
              Expanded(
                child: _ProgressNode(
                  metrics: metrics,
                  label: '1. ${steps[0]}',
                  state: _ProgressNodeState.done,
                ),
              ),
              _ProgressLine(metrics: metrics, active: true),
              Expanded(
                child: _ProgressNode(
                  metrics: metrics,
                  label: '2. ${steps[1]}',
                  state: _ProgressNodeState.active,
                ),
              ),
              _ProgressLine(metrics: metrics, active: false),
              Expanded(
                child: _ProgressNode(
                  metrics: metrics,
                  label: '3. ${steps[2]}',
                  state: _ProgressNodeState.pending,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _ProgressNode extends StatelessWidget {
  const _ProgressNode({
    required this.metrics,
    required this.label,
    required this.state,
  });

  final _ScreenMetrics metrics;
  final String label;
  final _ProgressNodeState state;

  @override
  Widget build(BuildContext context) {
    final isDone = state == _ProgressNodeState.done;
    final isActive = state == _ProgressNodeState.active;

    return Column(
      children: [
        Container(
          width: metrics.progressNodeSize,
          height: metrics.progressNodeSize,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: isDone ? ArmiColors.primary : Colors.white,
            border: Border.all(
              color: isActive || isDone ? ArmiColors.primary : ArmiColors.primaryLight,
              width: isActive ? 4 : 2.4,
            ),
          ),
          child: Center(
            child: isDone
                ? Icon(
                    Icons.check_rounded,
                    color: Colors.white,
                    size: metrics.progressNodeSize * 0.46,
                  )
                : Container(
                    width: metrics.progressNodeSize * (isActive ? 0.34 : 0.3),
                    height: metrics.progressNodeSize * (isActive ? 0.34 : 0.3),
                    decoration: BoxDecoration(
                      color: isActive
                          ? ArmiColors.primary
                          : ArmiColors.primaryLight.withAlphaValue(0.65),
                      shape: BoxShape.circle,
                    ),
                  ),
          ),
        ),
        SizedBox(height: metrics.smallGap),
        Text(
          label,
          textAlign: TextAlign.center,
          style: TextStyle(
            fontSize: metrics.progressLabelSize,
            fontWeight: FontWeight.w800,
            color: isActive ? ArmiColors.primary : ArmiColors.textPrimary,
            letterSpacing: -0.5,
          ),
        ),
      ],
    );
  }
}

class _ProgressLine extends StatelessWidget {
  const _ProgressLine({
    required this.metrics,
    required this.active,
  });

  final _ScreenMetrics metrics;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        height: active ? 4 : 2,
        margin: EdgeInsets.only(bottom: metrics.progressNodeSize * 0.58),
        color: active ? ArmiColors.primary : ArmiColors.primaryLight,
      ),
    );
  }
}

class _InputCard extends StatelessWidget {
  const _InputCard({
    required this.metrics,
    required this.controller,
  });

  final _ScreenMetrics metrics;
  final TextEditingController controller;

  @override
  Widget build(BuildContext context) {
    return _SurfaceCard(
      metrics: metrics,
      child: TextField(
        controller: controller,
        maxLines: 4,
        style: TextStyle(
          fontSize: metrics.inputTextSize,
          fontWeight: FontWeight.w600,
          color: ArmiColors.textPrimary,
          height: 1.4,
        ),
        decoration: InputDecoration(
          border: InputBorder.none,
          hintText: '예: 어제 수술한 부위가 조금 아파요',
          hintStyle: TextStyle(
            fontSize: metrics.inputTextSize,
            fontWeight: FontWeight.w500,
            color: ArmiColors.textMuted,
            height: 1.4,
          ),
        ),
      ),
    );
  }
}

class _PromptCard extends StatelessWidget {
  const _PromptCard({
    required this.metrics,
    required this.label,
    required this.icon,
  });

  final _ScreenMetrics metrics;
  final String label;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return _SurfaceCard(
      metrics: metrics,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Container(
            width: metrics.promptIconCircle,
            height: metrics.promptIconCircle,
            decoration: const BoxDecoration(
              color: ArmiColors.iconCircle,
              shape: BoxShape.circle,
            ),
            child: Icon(
              icon,
              color: ArmiColors.primary,
              size: metrics.promptIconCircle * 0.48,
            ),
          ),
          SizedBox(width: metrics.smallGap),
          Text(
            label,
            style: TextStyle(
              fontSize: metrics.promptTextSize,
              fontWeight: FontWeight.w700,
              color: ArmiColors.textPrimary,
              letterSpacing: -0.6,
            ),
          ),
        ],
      ),
    );
  }
}

class _EmergencyCard extends StatelessWidget {
  const _EmergencyCard({required this.metrics});

  final _ScreenMetrics metrics;

  @override
  Widget build(BuildContext context) {
    return _SurfaceCard(
      metrics: metrics,
      backgroundColor: const Color(0xFFFFFBF5),
      borderColor: const Color(0xFFFFE3AC),
      child: Row(
        children: [
          Container(
            width: metrics.promptIconCircle,
            height: metrics.promptIconCircle,
            decoration: const BoxDecoration(
              color: ArmiColors.nurseCallSoft,
              shape: BoxShape.circle,
            ),
            child: Icon(
              Icons.notifications_active_outlined,
              color: ArmiColors.nurseCall,
              size: metrics.promptIconCircle * 0.48,
            ),
          ),
          SizedBox(width: metrics.smallGap),
          Expanded(
            child: Text(
              '간호사 선생님께 호출을 보냈어요. 잠시만 기다려 주세요.',
              style: TextStyle(
                fontSize: metrics.promptTextSize * 0.94,
                fontWeight: FontWeight.w700,
                color: ArmiColors.textPrimary,
                height: 1.35,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _SurfaceCard extends StatelessWidget {
  const _SurfaceCard({
    required this.metrics,
    required this.child,
    this.backgroundColor = Colors.white,
    this.borderColor = ArmiColors.border,
  });

  final _ScreenMetrics metrics;
  final Widget child;
  final Color backgroundColor;
  final Color borderColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: EdgeInsets.symmetric(
        horizontal: metrics.surfacePaddingX,
        vertical: metrics.surfacePaddingY,
      ),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(metrics.surfaceRadius),
        border: Border.all(color: borderColor, width: 1.4),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.shadow.withAlphaValue(0.12),
            blurRadius: 28,
            offset: const Offset(0, 14),
          ),
        ],
      ),
      child: child,
    );
  }
}

class _NurseCallButton extends StatelessWidget {
  const _NurseCallButton({
    required this.metrics,
    required this.onTap,
  });

  final _ScreenMetrics metrics;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return OutlinedButton(
      onPressed: onTap,
      style: OutlinedButton.styleFrom(
        foregroundColor: ArmiColors.nurseCall,
        side: const BorderSide(color: Color(0xFFFFD98A), width: 1.8),
        backgroundColor: Colors.white,
        padding: EdgeInsets.symmetric(
          horizontal: metrics.nurseCallHorizontalPadding,
          vertical: metrics.nurseCallVerticalPadding,
        ),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(metrics.nurseCallHeight * 0.5),
        ),
      ),
      child: Row(
        children: [
          Icon(
            Icons.notifications_rounded,
            size: metrics.nurseCallIconSize,
          ),
          SizedBox(width: metrics.smallGap * 0.8),
          Text(
            '간호사 호출',
            style: TextStyle(
              fontSize: metrics.nurseCallTextSize,
              fontWeight: FontWeight.w800,
              letterSpacing: -0.5,
            ),
          ),
        ],
      ),
    );
  }
}

class _BackgroundDecor extends StatelessWidget {
  const _BackgroundDecor({required this.metrics});

  final _ScreenMetrics metrics;

  @override
  Widget build(BuildContext context) {
    return IgnorePointer(
      child: Stack(
        children: [
          Positioned(
            left: -metrics.decorBlobSize * 0.32,
            top: metrics.decorBlobSize * 0.08,
            child: Container(
              width: metrics.decorBlobSize,
              height: metrics.decorBlobSize * 1.18,
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  colors: [
                    ArmiColors.primaryTint.withAlphaValue(0.95),
                    ArmiColors.primaryTint.withAlphaValue(0.15),
                    Colors.transparent,
                  ],
                ),
              ),
            ),
          ),
          Positioned(
            right: -metrics.decorBlobSize * 0.16,
            bottom: -metrics.decorBlobSize * 0.34,
            child: Container(
              width: metrics.decorBlobSize * 1.3,
              height: metrics.decorBlobSize,
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  colors: [
                    ArmiColors.primaryTint.withAlphaValue(0.72),
                    Colors.transparent,
                  ],
                ),
              ),
            ),
          ),
          for (final item in [
            (0.43, 0.22, Icons.add_rounded, ArmiColors.primaryLight),
            (0.39, 0.63, Icons.add_rounded, const Color(0xFFFFD77A)),
            (0.78, 0.57, Icons.add_rounded, const Color(0xFFFFD77A)),
            (0.67, 0.52, Icons.circle_outlined, ArmiColors.primaryLight),
            (0.75, 0.74, Icons.circle_outlined, ArmiColors.primaryLight),
            (0.71, 0.23, Icons.circle_outlined, ArmiColors.primaryLight),
          ])
            Positioned(
              left: metrics.canvasWidth * item.$1,
              top: metrics.canvasHeight * item.$2,
              child: Icon(
                item.$3,
                color: item.$4.withAlphaValue(0.9),
                size: metrics.decorIconSize,
              ),
            ),
        ],
      ),
    );
  }
}

enum _ProgressNodeState { done, active, pending }

class _ScreenMetrics {
  const _ScreenMetrics({
    required this.canvasWidth,
    required this.canvasHeight,
    required this.outerPadding,
    required this.innerPadding,
    required this.panelRadius,
    required this.topGap,
    required this.sectionGap,
    required this.smallGap,
    required this.cardGap,
    required this.hospitalBadgeSize,
    required this.topLabelSize,
    required this.nurseCallHeight,
    required this.nurseCallIconSize,
    required this.nurseCallTextSize,
    required this.nurseCallHorizontalPadding,
    required this.nurseCallVerticalPadding,
    required this.heroInset,
    required this.heroTitleSize,
    required this.heroSubtitleSize,
    required this.textGap,
    required this.helperGap,
    required this.helperHorizontalPadding,
    required this.helperVerticalPadding,
    required this.helperIconCircle,
    required this.helperTextSize,
    required this.characterSize,
    required this.requestCardHeight,
    required this.requestCardWidth,
    required this.actionHeight,
    required this.singleActionHeight,
    required this.actionHorizontalPadding,
    required this.actionIconCircle,
    required this.secondaryIconSize,
    required this.actionTextSize,
    required this.surfacePaddingX,
    required this.surfacePaddingY,
    required this.surfaceRadius,
    required this.progressNodeSize,
    required this.progressLabelSize,
    required this.promptIconCircle,
    required this.promptTextSize,
    required this.inputTextSize,
    required this.decorBlobSize,
    required this.decorIconSize,
  });

  final double canvasWidth;
  final double canvasHeight;
  final double outerPadding;
  final double innerPadding;
  final double panelRadius;
  final double topGap;
  final double sectionGap;
  final double smallGap;
  final double cardGap;
  final double hospitalBadgeSize;
  final double topLabelSize;
  final double nurseCallHeight;
  final double nurseCallIconSize;
  final double nurseCallTextSize;
  final double nurseCallHorizontalPadding;
  final double nurseCallVerticalPadding;
  final double heroInset;
  final double heroTitleSize;
  final double heroSubtitleSize;
  final double textGap;
  final double helperGap;
  final double helperHorizontalPadding;
  final double helperVerticalPadding;
  final double helperIconCircle;
  final double helperTextSize;
  final double characterSize;
  final double requestCardHeight;
  final double requestCardWidth;
  final double actionHeight;
  final double singleActionHeight;
  final double actionHorizontalPadding;
  final double actionIconCircle;
  final double secondaryIconSize;
  final double actionTextSize;
  final double surfacePaddingX;
  final double surfacePaddingY;
  final double surfaceRadius;
  final double progressNodeSize;
  final double progressLabelSize;
  final double promptIconCircle;
  final double promptTextSize;
  final double inputTextSize;
  final double decorBlobSize;
  final double decorIconSize;

  factory _ScreenMetrics.fromConstraints(BoxConstraints constraints) {
    final width = constraints.maxWidth;
    final height = constraints.maxHeight;
    final scale = math.min(width / 1600, height / 1000).clamp(0.72, 1.0).toDouble();

    final outerPadding = (16 * scale).clamp(12, 22).toDouble();
    final innerPadding = (42 * scale).clamp(22, 50).toDouble();
    final cardGap = (18 * scale).clamp(12, 22).toDouble();
    final requestCardHeight = (252 * scale).clamp(170, 260).toDouble();
    final panelWidth = width - outerPadding * 2 - innerPadding * 2;

    return _ScreenMetrics(
      canvasWidth: width - outerPadding * 2,
      canvasHeight: height - outerPadding * 2,
      outerPadding: outerPadding,
      innerPadding: innerPadding,
      panelRadius: (34 * scale).clamp(24, 36).toDouble(),
      topGap: (18 * scale).clamp(14, 24).toDouble(),
      sectionGap: (26 * scale).clamp(18, 30).toDouble(),
      smallGap: (14 * scale).clamp(10, 16).toDouble(),
      cardGap: cardGap,
      hospitalBadgeSize: (60 * scale).clamp(44, 64).toDouble(),
      topLabelSize: (26 * scale).clamp(20, 28).toDouble(),
      nurseCallHeight: (78 * scale).clamp(60, 86).toDouble(),
      nurseCallIconSize: (28 * scale).clamp(22, 30).toDouble(),
      nurseCallTextSize: (24 * scale).clamp(20, 28).toDouble(),
      nurseCallHorizontalPadding: (28 * scale).clamp(18, 30).toDouble(),
      nurseCallVerticalPadding: (18 * scale).clamp(12, 18).toDouble(),
      heroInset: (10 * scale).clamp(0, 14).toDouble(),
      heroTitleSize: (84 * scale).clamp(50, 88).toDouble(),
      heroSubtitleSize: (26 * scale).clamp(20, 30).toDouble(),
      textGap: (16 * scale).clamp(12, 20).toDouble(),
      helperGap: (34 * scale).clamp(20, 34).toDouble(),
      helperHorizontalPadding: (24 * scale).clamp(18, 26).toDouble(),
      helperVerticalPadding: (16 * scale).clamp(12, 16).toDouble(),
      helperIconCircle: (48 * scale).clamp(40, 52).toDouble(),
      helperTextSize: (24 * scale).clamp(20, 26).toDouble(),
      characterSize: (430 * scale).clamp(280, 450).toDouble(),
      requestCardHeight: requestCardHeight,
      requestCardWidth: (panelWidth - cardGap * 3) / 4,
      actionHeight: (112 * scale).clamp(76, 116).toDouble(),
      singleActionHeight: (96 * scale).clamp(70, 100).toDouble(),
      actionHorizontalPadding: (28 * scale).clamp(18, 32).toDouble(),
      actionIconCircle: (68 * scale).clamp(48, 72).toDouble(),
      secondaryIconSize: (34 * scale).clamp(24, 36).toDouble(),
      actionTextSize: (30 * scale).clamp(22, 34).toDouble(),
      surfacePaddingX: (34 * scale).clamp(22, 38).toDouble(),
      surfacePaddingY: (30 * scale).clamp(20, 34).toDouble(),
      surfaceRadius: (28 * scale).clamp(22, 32).toDouble(),
      progressNodeSize: (78 * scale).clamp(56, 82).toDouble(),
      progressLabelSize: (24 * scale).clamp(18, 28).toDouble(),
      promptIconCircle: (72 * scale).clamp(54, 76).toDouble(),
      promptTextSize: (28 * scale).clamp(20, 32).toDouble(),
      inputTextSize: (28 * scale).clamp(20, 32).toDouble(),
      decorBlobSize: (460 * scale).clamp(300, 540).toDouble(),
      decorIconSize: (26 * scale).clamp(18, 28).toDouble(),
    );
  }
}
