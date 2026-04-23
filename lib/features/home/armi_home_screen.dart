import 'dart:async';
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
  AssistantUiState _previewState = AssistantUiState.idle;
  late DateTime _now;
  Timer? _timer;

  static const _actions = QuickRequest.values;

  @override
  void initState() {
    super.initState();
    _now = DateTime.now();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) {
        return;
      }
      setState(() {
        _now = DateTime.now();
      });
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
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

  void _openMedicalNote({QuickRequest? request}) {
    setState(() {
      _selectedRequest = request ?? _selectedRequest ?? QuickRequest.directInput;
      _currentScreen = ArmiFlowScreen.medicalNote;
    });
  }

  void _openEmotionPreview() {
    setState(() {
      _currentScreen = ArmiFlowScreen.emotionPreview;
    });
  }

  void _openEmergency() {
    setState(() {
      _currentScreen = ArmiFlowScreen.emergency;
    });
  }

  void _handleQuickAction(QuickRequest request) {
    if (request == QuickRequest.directInput) {
      _openMedicalNote(request: request);
      return;
    }
    _openProgress(request);
  }

  void _handleFlowNavigation(ArmiFlowScreen screen) {
    switch (screen) {
      case ArmiFlowScreen.home:
        _goHome();
      case ArmiFlowScreen.listening:
        _openListening();
      case ArmiFlowScreen.progress:
        _openProgress(_selectedRequest ?? QuickRequest.phone);
      case ArmiFlowScreen.medicalNote:
        _openMedicalNote(
          request: _selectedRequest ?? QuickRequest.directInput,
        );
      case ArmiFlowScreen.emotionPreview:
        _openEmotionPreview();
      case ArmiFlowScreen.emergency:
        _openEmergency();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final metrics = _TabletMetrics.fromConstraints(constraints);

            return Container(
              decoration: const BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Color(0xFFFFFFFF),
                    Color(0xFFF9FCFF),
                  ],
                ),
              ),
              child: Padding(
                padding: EdgeInsets.fromLTRB(
                  metrics.horizontalPadding,
                  metrics.verticalPadding,
                  metrics.horizontalPadding,
                  metrics.verticalPadding,
                ),
                child: Column(
                  children: [
                    _TopBar(
                      metrics: metrics,
                      now: _now,
                      onEmergencyTap: _openEmergency,
                    ),
                    SizedBox(height: metrics.headerGap),
                    SizedBox(
                      height: metrics.flowNavHeight,
                      child: _FlowStageNav(
                        currentScreen: _currentScreen,
                        onSelect: _handleFlowNavigation,
                      ),
                    ),
                    SizedBox(height: metrics.flowNavGap),
                    Expanded(
                      child: AnimatedSwitcher(
                        duration: const Duration(milliseconds: 260),
                        switchInCurve: Curves.easeOutCubic,
                        switchOutCurve: Curves.easeInCubic,
                        child: KeyedSubtree(
                          key: ValueKey(_currentScreen),
                          child: _buildScreenContent(metrics),
                        ),
                      ),
                    ),
                    SizedBox(height: metrics.bottomGap),
                    SizedBox(
                      height: metrics.quickActionsHeight,
                      child: Row(
                        children: [
                          for (var i = 0; i < _actions.length; i++) ...[
                            Expanded(
                              child: QuickActionButton(
                                label: _actions[i].label,
                                icon: _actions[i].icon,
                                accentColor: _actions[i].accentColor,
                                backgroundColor: _actions[i].backgroundColor,
                                isSelected: _selectedRequest == _actions[i] &&
                                    (_currentScreen == ArmiFlowScreen.progress ||
                                        _currentScreen == ArmiFlowScreen.medicalNote),
                                size: Size(
                                  metrics.quickActionWidth,
                                  metrics.quickActionsHeight,
                                ),
                                onTap: () => _handleQuickAction(_actions[i]),
                              ),
                            ),
                            if (i != _actions.length - 1)
                              SizedBox(width: metrics.quickActionGap),
                          ],
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  Widget _buildScreenContent(_TabletMetrics metrics) {
    switch (_currentScreen) {
      case ArmiFlowScreen.home:
        return _buildHomeContent(metrics);
      case ArmiFlowScreen.listening:
        return _buildListeningContent(metrics);
      case ArmiFlowScreen.progress:
        return _buildProgressContent(metrics);
      case ArmiFlowScreen.medicalNote:
        return _buildMedicalNoteContent(metrics);
      case ArmiFlowScreen.emotionPreview:
        return _buildEmotionPreviewContent(metrics);
      case ArmiFlowScreen.emergency:
        return _buildEmergencyContent(metrics);
    }
  }

  Widget _buildHomeContent(_TabletMetrics metrics) {
    return _CenteredScrollable(
      maxWidth: metrics.centerMaxWidth,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: _openListening,
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            AdaptiveAiCore(
              state: AssistantUiState.idle,
              size: metrics.coreDiameter,
            ),
            SizedBox(height: metrics.subMessageGap),
            Text(
              '기본 대기 화면',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: metrics.subtitleSize,
                fontWeight: FontWeight.w700,
                color: ArmiColors.primary,
              ),
            ),
            SizedBox(height: metrics.messageGap),
            Text(
              '무엇을 도와드릴까요?',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: metrics.titleSize,
                height: 1.08,
                fontWeight: FontWeight.w800,
                letterSpacing: -1.1,
                color: ArmiColors.textPrimary,
              ),
            ),
            SizedBox(height: metrics.subMessageGap),
            Text(
              '화면을 눌러 말씀하시거나 아래 버튼으로 바로 요청할 수 있어요',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: metrics.subtitleSize,
                height: 1.3,
                fontWeight: FontWeight.w600,
                color: ArmiColors.textSecondary,
              ),
            ),
            SizedBox(height: metrics.contextButtonGap),
            Wrap(
              alignment: WrapAlignment.center,
              spacing: metrics.contextButtonGap,
              runSpacing: metrics.contextButtonGap,
              children: [
                _ContextActionButton(
                  label: '듣는 화면 보기',
                  icon: Icons.mic_none_rounded,
                  onTap: _openListening,
                ),
                _ContextActionButton(
                  label: '감정 프리뷰 보기',
                  icon: Icons.auto_awesome_rounded,
                  onTap: _openEmotionPreview,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildListeningContent(_TabletMetrics metrics) {
    return _CenteredScrollable(
      maxWidth: metrics.centerMaxWidth,
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          AdaptiveAiCore(
            state: AssistantUiState.listening,
            size: metrics.coreDiameter * 0.94,
          ),
          SizedBox(height: metrics.subMessageGap),
          Text(
            '음성 인식 상태',
            style: TextStyle(
              fontSize: metrics.subtitleSize,
              fontWeight: FontWeight.w700,
              color: ArmiColors.primary,
            ),
          ),
          SizedBox(height: metrics.messageGap),
          Text(
            '듣고 있어요',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: metrics.titleSize,
              fontWeight: FontWeight.w800,
              color: ArmiColors.textPrimary,
              letterSpacing: -1.0,
            ),
          ),
          SizedBox(height: metrics.subMessageGap),
          Text(
            '"아미야"라고 부르시면 요청을 듣고 다음 화면으로 넘길 수 있어요',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: metrics.subtitleSize,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
            ),
          ),
          SizedBox(height: metrics.contextButtonGap),
          Wrap(
            alignment: WrapAlignment.center,
            spacing: metrics.contextButtonGap,
            runSpacing: metrics.contextButtonGap,
            children: [
              _ContextActionButton(
                label: '진행 화면 보기',
                icon: Icons.local_shipping_outlined,
                onTap: () => _openProgress(_selectedRequest ?? QuickRequest.phone),
              ),
              _ContextActionButton(
                label: '의료 전달 보기',
                icon: Icons.assignment_turned_in_outlined,
                onTap: () => _openMedicalNote(
                  request: _selectedRequest ?? QuickRequest.directInput,
                ),
              ),
              _ContextActionButton(
                label: '홈으로',
                icon: Icons.home_outlined,
                onTap: _goHome,
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildProgressContent(_TabletMetrics metrics) {
    final request = _selectedRequest ?? QuickRequest.phone;

    return Center(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: metrics.contentMaxWidth),
        child: SingleChildScrollView(
          child: Column(
            children: [
              _SurfaceCard(
                padding: EdgeInsets.all(metrics.contentCardPadding),
                child: Row(
                  children: [
                    SizedBox(
                      width: metrics.progressCoreSize,
                      height: metrics.progressCoreSize,
                      child: AdaptiveAiCore(
                        state: AssistantUiState.speaking,
                        size: metrics.progressCoreSize,
                      ),
                    ),
                    SizedBox(width: metrics.sectionGap),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '작업 진행 화면',
                            style: TextStyle(
                              fontSize: metrics.cardEyebrowSize,
                              fontWeight: FontWeight.w700,
                              color: request.accentColor,
                            ),
                          ),
                          SizedBox(height: metrics.cardLabelGap),
                          Text(
                            request.progressTitle,
                            style: TextStyle(
                              fontSize: metrics.cardTitleSize,
                              fontWeight: FontWeight.w800,
                              height: 1.15,
                              color: ArmiColors.textPrimary,
                              letterSpacing: -0.8,
                            ),
                          ),
                          SizedBox(height: metrics.cardLabelGap),
                          Text(
                            request.progressSubtitle,
                            style: TextStyle(
                              fontSize: metrics.cardBodySize,
                              fontWeight: FontWeight.w600,
                              color: ArmiColors.textSecondary,
                            ),
                          ),
                          SizedBox(height: metrics.cardLabelGap * 1.3),
                          Container(
                            padding: EdgeInsets.symmetric(
                              horizontal: metrics.contentCardPadding * 0.8,
                              vertical: metrics.contentCardPadding * 0.45,
                            ),
                            decoration: BoxDecoration(
                              color: request.backgroundColor,
                              borderRadius: BorderRadius.circular(18),
                            ),
                            child: Text(
                              '예상 완료 시간 41초',
                              style: TextStyle(
                                fontSize: metrics.cardBodySize * 0.94,
                                fontWeight: FontWeight.w800,
                                color: request.accentColor,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    SizedBox(width: metrics.sectionGap),
                    _ProgressBadge(metrics: metrics, progress: 0.7),
                  ],
                ),
              ),
              SizedBox(height: metrics.sectionGap),
              _SurfaceCard(
                padding: EdgeInsets.all(metrics.contentCardPadding),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: _StepItem(
                            label: '요청 확인',
                            icon: Icons.check_rounded,
                            isDone: true,
                            isActive: false,
                            accentColor: request.accentColor,
                          ),
                        ),
                        _StepDivider(accentColor: request.accentColor),
                        Expanded(
                          child: _StepItem(
                            label: '물건 찾는 중',
                            icon: Icons.search_rounded,
                            isDone: true,
                            isActive: false,
                            accentColor: request.accentColor,
                          ),
                        ),
                        _StepDivider(accentColor: request.accentColor),
                        Expanded(
                          child: _StepItem(
                            label: '이동 중',
                            icon: Icons.local_shipping_outlined,
                            isDone: false,
                            isActive: true,
                            accentColor: request.accentColor,
                          ),
                        ),
                      ],
                    ),
                    SizedBox(height: metrics.cardLabelGap * 1.8),
                    Row(
                      children: [
                        Text(
                          '진행률',
                          style: TextStyle(
                            fontSize: metrics.cardBodySize * 0.9,
                            fontWeight: FontWeight.w700,
                            color: ArmiColors.textSecondary,
                          ),
                        ),
                        SizedBox(width: metrics.cardLabelGap),
                        Expanded(
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(999),
                            child: LinearProgressIndicator(
                              value: 0.7,
                              minHeight: metrics.progressBarHeight,
                              backgroundColor: request.backgroundColor,
                              valueColor:
                                  AlwaysStoppedAnimation(request.accentColor),
                            ),
                          ),
                        ),
                        SizedBox(width: metrics.cardLabelGap),
                        Text(
                          '70%',
                          style: TextStyle(
                            fontSize: metrics.cardBodySize,
                            fontWeight: FontWeight.w800,
                            color: request.accentColor,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              SizedBox(height: metrics.sectionGap),
              Wrap(
                alignment: WrapAlignment.center,
                spacing: metrics.contextButtonGap,
                runSpacing: metrics.contextButtonGap,
                children: [
                  _ContextActionButton(
                    label: '의료 전달 보기',
                    icon: Icons.assignment_turned_in_outlined,
                    onTap: () => _openMedicalNote(request: request),
                  ),
                  _ContextActionButton(
                    label: '듣는 화면',
                    icon: Icons.graphic_eq_rounded,
                    onTap: _openListening,
                  ),
                  _ContextActionButton(
                    label: '홈으로',
                    icon: Icons.home_outlined,
                    onTap: _goHome,
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMedicalNoteContent(_TabletMetrics metrics) {
    return Center(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: metrics.contentMaxWidth),
        child: SingleChildScrollView(
          child: Column(
            children: [
              Align(
                alignment: Alignment.centerRight,
                child: ConstrainedBox(
                  constraints:
                      BoxConstraints(maxWidth: metrics.chatBubbleMaxWidth),
                  child: const _SpeechBubbleCard(
                    title: '사용자',
                    message: '나 어제 수술했던 부위가 조금씩 통증이 있어',
                    footerType: _BubbleFooterType.waveform,
                    alignRight: true,
                  ),
                ),
              ),
              SizedBox(height: metrics.sectionGap),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SizedBox(
                    width: metrics.chatCoreSize,
                    height: metrics.chatCoreSize,
                    child: AdaptiveAiCore(
                      state: AssistantUiState.speaking,
                      size: metrics.chatCoreSize,
                    ),
                  ),
                  SizedBox(width: metrics.sectionGap),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        _AssistantReplyBubble(metrics: metrics),
                        SizedBox(height: metrics.sectionGap),
                        _MedicalSummaryCard(metrics: metrics),
                      ],
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildEmotionPreviewContent(_TabletMetrics metrics) {
    return Row(
      children: [
        // 왼쪽: 애니메이션
        SizedBox(
          width: metrics.coreDiameter * 0.8,
          child: Center(
            child: AdaptiveAiCore(
              state: _previewState,
              size: metrics.coreDiameter * 0.7,
            ),
          ),
        ),
        SizedBox(width: metrics.messageGap),
        // 오른쪽: 상태 정보 + 버튼
        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Text(
                  _previewState.debugLabel,
                  style: TextStyle(
                    fontSize: metrics.subtitleSize,
                    fontWeight: FontWeight.w700,
                    color: ArmiColors.primary,
                  ),
                ),
                SizedBox(height: metrics.subMessageGap),
                Text(
                  _previewState.title,
                  style: TextStyle(
                    fontSize: metrics.titleSize * 0.8,
                    fontWeight: FontWeight.w800,
                    color: ArmiColors.textPrimary,
                  ),
                ),
                SizedBox(height: metrics.subMessageGap),
                Text(
                  _previewState.subtitle,
                  style: TextStyle(
                    fontSize: metrics.subtitleSize,
                    fontWeight: FontWeight.w600,
                    color: ArmiColors.textSecondary,
                  ),
                ),
                SizedBox(height: metrics.contextButtonGap),
                Wrap(
                  spacing: metrics.contextButtonGap,
                  runSpacing: metrics.contextButtonGap,
                  children: [
                    _ContextActionButton(
                      label: '이전 상태',
                      icon: Icons.arrow_back_rounded,
                      onTap: () => setState(() => _previewState = _previewState.previous),
                    ),
                    _ContextActionButton(
                      label: '다음 상태',
                      icon: Icons.arrow_forward_rounded,
                      onTap: () => setState(() => _previewState = _previewState.next),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildEmergencyContent(_TabletMetrics metrics) {
    return _CenteredScrollable(
      maxWidth: metrics.centerMaxWidth,
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Container(
            width: metrics.emergencyVisualSize,
            height: metrics.emergencyVisualSize,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: ArmiColors.emergency.withAlphaValue(0.1),
              border: Border.all(
                color: ArmiColors.emergency.withAlphaValue(0.2),
                width: 2,
              ),
              boxShadow: [
                BoxShadow(
                  color: ArmiColors.emergency.withAlphaValue(0.16),
                  blurRadius: 28,
                  spreadRadius: 4,
                ),
              ],
            ),
            child: Icon(
              Icons.warning_amber_rounded,
              size: metrics.emergencyVisualSize * 0.45,
              color: ArmiColors.emergency,
            ),
          ),
          SizedBox(height: metrics.messageGap),
          Text(
            '긴급 호출이 준비되어 있어요',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: metrics.titleSize * 0.92,
              fontWeight: FontWeight.w800,
              color: ArmiColors.textPrimary,
            ),
          ),
          SizedBox(height: metrics.subMessageGap),
          Text(
            '도움이 필요하시면 우측 상단의 긴급 호출 버튼을 바로 눌러 주세요',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: metrics.subtitleSize,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
            ),
          ),
          SizedBox(height: metrics.contextButtonGap),
          _ContextActionButton(
            label: '홈으로 돌아가기',
            icon: Icons.home_outlined,
            onTap: _goHome,
          ),
        ],
      ),
    );
  }
}

class _TopBar extends StatelessWidget {
  const _TopBar({
    required this.metrics,
    required this.now,
    required this.onEmergencyTap,
  });

  final _TabletMetrics metrics;
  final DateTime now;
  final VoidCallback onEmergencyTap;

  String get _formattedTime {
    final hour = now.hour > 12 ? now.hour - 12 : (now.hour == 0 ? 12 : now.hour);
    final period = now.hour >= 12 ? 'PM' : 'AM';
    final minute = now.minute.toString().padLeft(2, '0');
    return '$hour:$minute $period';
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: metrics.topBarHeight,
      child: Row(
        children: [
          SizedBox(
            width: metrics.brandBlockWidth,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Text(
                  'ARMI',
                  style: TextStyle(
                    fontSize: metrics.brandSize,
                    fontWeight: FontWeight.w800,
                    color: ArmiColors.textPrimary,
                    letterSpacing: -1.1,
                  ),
                ),
                Text(
                  'SMART HOSPITAL ASSISTANT',
                  style: TextStyle(
                    fontSize: metrics.brandSubtitleSize,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 1.0,
                    color: ArmiColors.textSecondary,
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: Center(
              child: Text(
                _formattedTime,
                style: TextStyle(
                  fontSize: metrics.timeSize,
                  fontWeight: FontWeight.w800,
                  color: ArmiColors.textPrimary,
                  letterSpacing: -0.8,
                ),
              ),
            ),
          ),
          SizedBox(
            width: metrics.emergencyBlockWidth,
            child: Align(
              alignment: Alignment.centerRight,
              child: ElevatedButton.icon(
                onPressed: onEmergencyTap,
                icon: Icon(
                  Icons.warning_amber_rounded,
                  size: metrics.emergencyIconSize,
                ),
                label: Text(
                  '긴급 호출',
                  style: TextStyle(
                    fontSize: metrics.emergencyLabelSize,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                style: ElevatedButton.styleFrom(
                  minimumSize: Size(
                    metrics.emergencyBlockWidth * 0.82,
                    metrics.emergencyHeight,
                  ),
                  backgroundColor: ArmiColors.emergency,
                  foregroundColor: Colors.white,
                  elevation: 0,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _CenteredScrollable extends StatelessWidget {
  const _CenteredScrollable({
    required this.maxWidth,
    required this.child,
  });

  final double maxWidth;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: ConstrainedBox(
          constraints: BoxConstraints(maxWidth: maxWidth),
          child: child,
        ),
      ),
    );
  }
}

class _ContextActionButton extends StatelessWidget {
  const _ContextActionButton({
    required this.label,
    required this.icon,
    required this.onTap,
  });

  final String label;
  final IconData icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return OutlinedButton.icon(
      onPressed: onTap,
      icon: Icon(icon, size: 22),
      label: Text(
        label,
        style: const TextStyle(
          fontSize: 22,
          fontWeight: FontWeight.w800,
          letterSpacing: -0.3,
        ),
      ),
      style: OutlinedButton.styleFrom(
        foregroundColor: ArmiColors.primary,
        side: BorderSide(color: ArmiColors.primaryTint),
        backgroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 18),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(22),
        ),
      ),
    );
  }
}

class _FlowStageNav extends StatelessWidget {
  const _FlowStageNav({
    required this.currentScreen,
    required this.onSelect,
  });

  final ArmiFlowScreen currentScreen;
  final ValueChanged<ArmiFlowScreen> onSelect;

  @override
  Widget build(BuildContext context) {
    return ListView.separated(
      scrollDirection: Axis.horizontal,
      itemCount: ArmiFlowScreen.values.length,
      separatorBuilder: (_, __) => const SizedBox(width: 16),
      itemBuilder: (context, index) {
        final screen = ArmiFlowScreen.values[index];
        final isSelected = currentScreen == screen;

        return ChoiceChip(
          label: Text(screen.label),
          selected: isSelected,
          onSelected: (_) => onSelect(screen),
          showCheckmark: false,
          selectedColor: ArmiColors.primary,
          backgroundColor: Colors.white,
          side: BorderSide(
            color: isSelected ? ArmiColors.primary : ArmiColors.primaryTint,
            width: isSelected ? 2.4 : 1.4,
          ),
          labelStyle: TextStyle(
            fontSize: 24,
            fontWeight: FontWeight.w800,
            color: isSelected ? Colors.white : ArmiColors.primary,
            letterSpacing: -0.3,
          ),
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 18),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(22),
          ),
        );
      },
    );
  }
}

class _SurfaceCard extends StatelessWidget {
  const _SurfaceCard({
    required this.padding,
    required this.child,
  });

  final EdgeInsetsGeometry padding;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(32),
        border: Border.all(color: ArmiColors.surfaceBorder, width: 1.2),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.shadow.withAlphaValue(0.08),
            blurRadius: 24,
            offset: const Offset(0, 10),
          ),
        ],
      ),
      child: child,
    );
  }
}

class _ProgressBadge extends StatelessWidget {
  const _ProgressBadge({
    required this.metrics,
    required this.progress,
  });

  final _TabletMetrics metrics;
  final double progress;

  @override
  Widget build(BuildContext context) {
    final percent = (progress * 100).round();

    return SizedBox(
      width: metrics.progressBadgeSize,
      child: Column(
        children: [
          SizedBox(
            width: metrics.progressBadgeSize,
            height: metrics.progressBadgeSize,
            child: Stack(
              fit: StackFit.expand,
              children: [
                CircularProgressIndicator(
                  value: progress,
                  strokeWidth: metrics.progressRingWidth,
                  backgroundColor: ArmiColors.primaryTint,
                  valueColor: const AlwaysStoppedAnimation(ArmiColors.primary),
                ),
                Center(
                  child: Text(
                    '$percent%',
                    style: TextStyle(
                      fontSize: metrics.cardTitleSize * 0.72,
                      fontWeight: FontWeight.w800,
                      color: ArmiColors.primary,
                    ),
                  ),
                ),
              ],
            ),
          ),
          SizedBox(height: metrics.cardLabelGap),
          Text(
            '진행 중',
            style: TextStyle(
              fontSize: metrics.cardBodySize * 0.92,
              fontWeight: FontWeight.w700,
              color: ArmiColors.textSecondary,
            ),
          ),
        ],
      ),
    );
  }
}

class _StepItem extends StatelessWidget {
  const _StepItem({
    required this.label,
    required this.icon,
    required this.isDone,
    required this.isActive,
    required this.accentColor,
  });

  final String label;
  final IconData icon;
  final bool isDone;
  final bool isActive;
  final Color accentColor;

  @override
  Widget build(BuildContext context) {
    final fillColor = isActive
        ? accentColor
        : isDone
            ? accentColor.withAlphaValue(0.08)
            : Colors.white;
    final borderColor = accentColor;
    final iconColor = isActive ? Colors.white : accentColor;

    return Column(
      children: [
        Container(
          width: 78,
          height: 78,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: fillColor,
            border: Border.all(color: borderColor, width: 2.4),
          ),
          child: Icon(icon, color: iconColor, size: 34),
        ),
        const SizedBox(height: 14),
        Text(
          label,
          textAlign: TextAlign.center,
          style: const TextStyle(
            fontSize: 24,
            fontWeight: FontWeight.w700,
            color: ArmiColors.textPrimary,
          ),
        ),
      ],
    );
  }
}

class _StepDivider extends StatelessWidget {
  const _StepDivider({required this.accentColor});

  final Color accentColor;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        height: 3,
        margin: const EdgeInsets.only(bottom: 50),
        color: accentColor.withAlphaValue(0.45),
      ),
    );
  }
}

enum _BubbleFooterType {
  waveform,
}

class _SpeechBubbleCard extends StatelessWidget {
  const _SpeechBubbleCard({
    required this.title,
    required this.message,
    required this.footerType,
    this.alignRight = false,
  });

  final String title;
  final String message;
  final _BubbleFooterType footerType;
  final bool alignRight;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 24),
      decoration: BoxDecoration(
        color: alignRight ? const Color(0xFFF6FBFF) : Colors.white,
        borderRadius: BorderRadius.circular(28),
        border: Border.all(
          color: alignRight
              ? ArmiColors.primaryTint.withAlphaValue(0.95)
              : ArmiColors.surfaceBorder,
          width: 1.2,
        ),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.shadow.withAlphaValue(0.1),
            blurRadius: 22,
            offset: const Offset(0, 10),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment:
            alignRight ? CrossAxisAlignment.end : CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            title,
            textAlign: alignRight ? TextAlign.right : TextAlign.left,
            style: TextStyle(
              fontSize: 22,
              fontWeight: FontWeight.w700,
              color: alignRight ? ArmiColors.primary : ArmiColors.textSecondary,
            ),
          ),
          const SizedBox(height: 14),
          Text(
            message,
            textAlign: alignRight ? TextAlign.right : TextAlign.left,
            style: const TextStyle(
              fontSize: 38,
              height: 1.34,
              fontWeight: FontWeight.w800,
              color: ArmiColors.textPrimary,
              letterSpacing: -0.6,
            ),
          ),
          const SizedBox(height: 22),
          if (footerType == _BubbleFooterType.waveform)
            Align(
              alignment:
                  alignRight ? Alignment.centerRight : Alignment.centerLeft,
              child: const _WaveformRow(),
            ),
        ],
      ),
    );
  }
}

class _AssistantReplyBubble extends StatelessWidget {
  const _AssistantReplyBubble({
    required this.metrics,
  });

  final _TabletMetrics metrics;

  @override
  Widget build(BuildContext context) {
    return _SurfaceCard(
      padding: EdgeInsets.symmetric(
        horizontal: metrics.contentCardPadding * 1.0,
        vertical: metrics.contentCardPadding * 0.88,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'ARMI',
            style: TextStyle(
              fontSize: 22,
              fontWeight: FontWeight.w800,
              color: ArmiColors.primary,
              letterSpacing: -0.2,
            ),
          ),
          SizedBox(height: metrics.cardLabelGap * 1.1),
          Text(
            '알겠어요, 저장할게요',
            style: TextStyle(
              fontSize: metrics.cardTitleSize,
              fontWeight: FontWeight.w800,
              height: 1.18,
              color: ArmiColors.textPrimary,
              letterSpacing: -0.5,
            ),
          ),
          SizedBox(height: metrics.cardLabelGap),
          Text(
            '의료진에게 바로 전달됩니다',
            style: TextStyle(
              fontSize: metrics.cardBodySize,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
            ),
          ),
        ],
      ),
    );
  }
}

class _WaveformRow extends StatelessWidget {
  const _WaveformRow();

  @override
  Widget build(BuildContext context) {
    const heights = <double>[
      10, 16, 22, 30, 24, 34, 42, 30, 24, 18, 12, 10,
      14, 22, 16, 12, 10, 16, 24, 18, 12,
    ];

    return Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        for (final height in heights)
          Container(
            width: 5,
            height: height,
            margin: const EdgeInsets.only(right: 4),
            decoration: BoxDecoration(
              color: ArmiColors.primary.withAlphaValue(0.68),
              borderRadius: BorderRadius.circular(3),
            ),
          ),
      ],
    );
  }
}

class _MedicalSummaryCard extends StatelessWidget {
  const _MedicalSummaryCard({
    required this.metrics,
  });

  final _TabletMetrics metrics;

  @override
  Widget build(BuildContext context) {
    return _SurfaceCard(
      padding: EdgeInsets.all(metrics.contentCardPadding * 0.92),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'armi',
            style: TextStyle(
              fontSize: 22,
              fontWeight: FontWeight.w800,
              color: ArmiColors.primary,
            ),
          ),
          const SizedBox(height: 16),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: BoxDecoration(
              color: const Color(0xFFF0FAF5),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: const Color(0xFFC7EED6)),
            ),
            child: const Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(Icons.check_circle, size: 20, color: Color(0xFF27AE60)),
                SizedBox(width: 8),
                Text(
                  '의료진 전달 완료',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF1F9A56),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 22),
          const Text(
            '그럼 그거 관련해서 저장할게, 바로 의료진한테 전달될 거야!',
            style: TextStyle(
              fontSize: 28,
              height: 1.35,
              fontWeight: FontWeight.w800,
              color: ArmiColors.textPrimary,
              letterSpacing: -0.5,
            ),
          ),
          const SizedBox(height: 22),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 18),
            decoration: BoxDecoration(
              color: const Color(0xFFF7FAFE),
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: const Color(0xFFD9E5F2)),
            ),
            child: const Text(
              '수술 부위 통증 기록됨\n오전 10:30 · 의료진 확인 예정',
              style: TextStyle(
                fontSize: 21,
                height: 1.45,
                fontWeight: FontWeight.w700,
                color: Color(0xFF486389),
              ),
            ),
          ),
          const SizedBox(height: 18),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 18),
            decoration: BoxDecoration(
              color: const Color(0xFFFFF7F6),
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: const Color(0xFFFFD8D5)),
            ),
            child: const Text(
              '상태가 심해지면 긴급호출 버튼을 바로 눌러 주세요',
              style: TextStyle(
                fontSize: 21,
                height: 1.45,
                fontWeight: FontWeight.w800,
                color: Color(0xFFD35445),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _TabletMetrics {
  const _TabletMetrics({
    required this.horizontalPadding,
    required this.verticalPadding,
    required this.topBarHeight,
    required this.headerGap,
    required this.bottomGap,
    required this.quickActionsHeight,
    required this.quickActionWidth,
    required this.quickActionGap,
    required this.coreDiameter,
    required this.centerMaxWidth,
    required this.contentMaxWidth,
    required this.titleSize,
    required this.subtitleSize,
    required this.messageGap,
    required this.subMessageGap,
    required this.brandSize,
    required this.brandSubtitleSize,
    required this.timeSize,
    required this.brandBlockWidth,
    required this.emergencyBlockWidth,
    required this.emergencyHeight,
    required this.emergencyIconSize,
    required this.emergencyLabelSize,
    required this.contextButtonGap,
    required this.flowNavHeight,
    required this.flowNavGap,
    required this.chatBubbleMaxWidth,
    required this.chatCoreSize,
    required this.contentCardPadding,
    required this.sectionGap,
    required this.progressCoreSize,
    required this.progressBadgeSize,
    required this.progressRingWidth,
    required this.progressBarHeight,
    required this.cardEyebrowSize,
    required this.cardTitleSize,
    required this.cardBodySize,
    required this.cardLabelGap,
    required this.emergencyVisualSize,
  });

  final double horizontalPadding;
  final double verticalPadding;
  final double topBarHeight;
  final double headerGap;
  final double bottomGap;
  final double quickActionsHeight;
  final double quickActionWidth;
  final double quickActionGap;
  final double coreDiameter;
  final double centerMaxWidth;
  final double contentMaxWidth;
  final double titleSize;
  final double subtitleSize;
  final double messageGap;
  final double subMessageGap;
  final double brandSize;
  final double brandSubtitleSize;
  final double timeSize;
  final double brandBlockWidth;
  final double emergencyBlockWidth;
  final double emergencyHeight;
  final double emergencyIconSize;
  final double emergencyLabelSize;
  final double contextButtonGap;
  final double flowNavHeight;
  final double flowNavGap;
  final double chatBubbleMaxWidth;
  final double chatCoreSize;
  final double contentCardPadding;
  final double sectionGap;
  final double progressCoreSize;
  final double progressBadgeSize;
  final double progressRingWidth;
  final double progressBarHeight;
  final double cardEyebrowSize;
  final double cardTitleSize;
  final double cardBodySize;
  final double cardLabelGap;
  final double emergencyVisualSize;

  factory _TabletMetrics.fromConstraints(BoxConstraints constraints) {
    final width = constraints.maxWidth;
    final height = constraints.maxHeight;
    final widthScale = width / 2560;
    final heightScale = height / 1600;
    final scale = math.min(widthScale, heightScale).clamp(0.72, 1.0).toDouble();

    final horizontalPadding = (width * 0.024).clamp(28, 64).toDouble();
    final verticalPadding = (height * 0.018).clamp(18, 34).toDouble();
    final topBarHeight = (height * 0.095).clamp(124, 168).toDouble();
    final headerGap = (height * 0.014).clamp(12, 22).toDouble();
    final bottomGap = (height * 0.014).clamp(12, 22).toDouble();
    final quickActionsHeight = (height * 0.095).clamp(94, 124).toDouble();
    final quickActionGap = (width * 0.0085).clamp(12, 20).toDouble();
    final usableWidth = width - (horizontalPadding * 2) - (quickActionGap * 4);
    final quickActionWidth = usableWidth / 5;
    final titleSize = (height * 0.042).clamp(56, 78).toDouble();
    final subtitleSize = (height * 0.023).clamp(30, 42).toDouble();
    final messageGap = (height * 0.024).clamp(22, 40).toDouble();
    final subMessageGap = (height * 0.011).clamp(12, 20).toDouble();

    final reservedHeight = (verticalPadding * 2) +
        topBarHeight +
        headerGap +
        bottomGap +
        quickActionsHeight +
        messageGap +
        subMessageGap +
        (titleSize * 1.1) +
        (subtitleSize * 1.25);
    final availableCoreHeight = (height - reservedHeight).clamp(420, 920);
    final availableCoreWidth = (width * 0.42).clamp(620, 980);
    final coreDiameter = math.min(
      (availableCoreHeight * 0.92).toDouble(),
      availableCoreWidth.toDouble(),
    );

    return _TabletMetrics(
      horizontalPadding: horizontalPadding,
      verticalPadding: verticalPadding,
      topBarHeight: topBarHeight,
      headerGap: headerGap,
      bottomGap: bottomGap,
      quickActionsHeight: quickActionsHeight,
      quickActionWidth: quickActionWidth,
      quickActionGap: quickActionGap,
      coreDiameter: coreDiameter,
      centerMaxWidth: width * 0.78,
      contentMaxWidth: width * 0.92,
      titleSize: titleSize,
      subtitleSize: subtitleSize,
      messageGap: messageGap,
      subMessageGap: subMessageGap,
      brandSize: (62 * scale).clamp(54, 88).toDouble(),
      brandSubtitleSize: (14 * scale).clamp(12, 18).toDouble(),
      timeSize: (50 * scale).clamp(42, 68).toDouble(),
      brandBlockWidth: width * 0.32,
      emergencyBlockWidth: width * 0.28,
      emergencyHeight: (topBarHeight * 0.78).clamp(72, 98).toDouble(),
      emergencyIconSize: (topBarHeight * 0.26).clamp(22, 32).toDouble(),
      emergencyLabelSize: (topBarHeight * 0.22).clamp(22, 30).toDouble(),
      contextButtonGap: (height * 0.018).clamp(18, 28).toDouble(),
      flowNavHeight: (height * 0.062).clamp(72, 96).toDouble(),
      flowNavGap: (height * 0.014).clamp(14, 22).toDouble(),
      chatBubbleMaxWidth: width * 0.52,
      chatCoreSize: (width * 0.11).clamp(150, 220).toDouble(),
      contentCardPadding: (width * 0.018).clamp(30, 48).toDouble(),
      sectionGap: (width * 0.018).clamp(26, 42).toDouble(),
      progressCoreSize: (width * 0.14).clamp(200, 280).toDouble(),
      progressBadgeSize: (width * 0.1).clamp(150, 220).toDouble(),
      progressRingWidth: (width * 0.0054).clamp(12, 18).toDouble(),
      progressBarHeight: (height * 0.016).clamp(16, 24).toDouble(),
      cardEyebrowSize: (height * 0.02).clamp(24, 30).toDouble(),
      cardTitleSize: (height * 0.032).clamp(42, 54).toDouble(),
      cardBodySize: (height * 0.022).clamp(28, 36).toDouble(),
      cardLabelGap: (height * 0.011).clamp(12, 18).toDouble(),
      emergencyVisualSize: (width * 0.14).clamp(160, 220).toDouble(),
    );
  }
}
