import 'dart:async';
import 'dart:ui';

import 'package:flutter/material.dart';

import '../constants/armi_avatar_state.dart';
import '../theme/armi_colors.dart';
import '../widgets/armi_avatar_webview.dart';
import '../widgets/armi_emergency_button.dart';
import '../widgets/armi_hud_background.dart';

enum _PanelMode { actions, voice, quickConfirm, directInput, emergency }

class _QuickAction {
  const _QuickAction({
    required this.label,
    required this.icon,
    required this.confirmText,
    required this.hintText,
  });

  final String label;
  final IconData icon;
  final String confirmText;
  final String hintText;
}

class PatientTesseractHomeScreen extends StatefulWidget {
  const PatientTesseractHomeScreen({super.key});

  @override
  State<PatientTesseractHomeScreen> createState() =>
      _PatientTesseractHomeScreenState();
}

class _PatientTesseractHomeScreenState extends State<PatientTesseractHomeScreen>
    with SingleTickerProviderStateMixin {
  final GlobalKey<ArmiAvatarWebViewState> _avatarKey =
      GlobalKey<ArmiAvatarWebViewState>();
  final TextEditingController _textController = TextEditingController();
  final FocusNode _textFocusNode = FocusNode();

  late final AnimationController _hudController;

  final List<_QuickAction> _actions = const [
    _QuickAction(
      label: '물',
      icon: Icons.water_drop_rounded,
      confirmText: '물을 가져다드릴까요?',
      hintText: '물을 준비하고 전달해드릴게요.',
    ),
    _QuickAction(
      label: '휴대폰',
      icon: Icons.smartphone_rounded,
      confirmText: '휴대폰을 가져다드릴까요?',
      hintText: '휴대폰 위치를 확인하고 있어요.',
    ),
    _QuickAction(
      label: '티슈',
      icon: Icons.inventory_2_rounded,
      confirmText: '티슈를 가져다드릴까요?',
      hintText: '티슈를 준비하고 있어요.',
    ),
    _QuickAction(
      label: '수건',
      icon: Icons.layers_rounded,
      confirmText: '수건을 준비해드릴까요?',
      hintText: '수건을 전달할 준비를 하고 있어요.',
    ),
    _QuickAction(
      label: '직접입력',
      icon: Icons.edit_outlined,
      confirmText: '필요한 내용을 입력해 주세요.',
      hintText: '상세한 요청을 직접 입력할 수 있어요.',
    ),
  ];

  _PanelMode _panelMode = _PanelMode.actions;
  _QuickAction? _selectedAction;
  String _avatarState = ArmiAvatarState.idle;
  String _statusTitle = '무엇을 도와드릴까요?';
  String _statusSubtitle = '필요한 항목을 선택하거나 말씀해 주세요.';
  Timer? _flowTimer;

  @override
  void initState() {
    super.initState();
    _hudController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 18),
    )..repeat();
  }

  @override
  void dispose() {
    _flowTimer?.cancel();
    _hudController.dispose();
    _textController.dispose();
    _textFocusNode.dispose();
    super.dispose();
  }

  Color _accentForState(String state) {
    switch (state) {
      case ArmiAvatarState.listening:
        return const Color(0xFFC09166);
      case ArmiAvatarState.thinking:
        return const Color(0xFF7B71E8);
      case ArmiAvatarState.speaking:
        return const Color(0xFF3F82FF);
      case ArmiAvatarState.searching:
        return const Color(0xFF215FE0);
      case ArmiAvatarState.moving:
        return const Color(0xFFD38E51);
      case ArmiAvatarState.grabbing:
        return const Color(0xFF37AE89);
      case ArmiAvatarState.alert:
        return const Color(0xFFD65C5C);
      case ArmiAvatarState.confirm:
        return const Color(0xFF44B08F);
      case ArmiAvatarState.confused:
        return const Color(0xFFB68D57);
      case ArmiAvatarState.idle:
      default:
        return const Color(0xFF78B6FF);
    }
  }

  Future<void> _setAvatarState(String state) async {
    _avatarState = state;
    await _avatarKey.currentState?.setAvatarState(state);
    if (mounted) {
      setState(() {});
    }
  }

  Future<void> _switchState({
    required String avatarState,
    required String title,
    required String subtitle,
    _PanelMode? panelMode,
  }) async {
    if (!mounted) {
      return;
    }
    setState(() {
      _statusTitle = title;
      _statusSubtitle = subtitle;
      if (panelMode != null) {
        _panelMode = panelMode;
      }
    });
    await _setAvatarState(avatarState);
  }

  Future<void> _resetHome() async {
    _flowTimer?.cancel();
    _selectedAction = null;
    _textController.clear();
    _textFocusNode.unfocus();
    await _switchState(
      avatarState: ArmiAvatarState.idle,
      title: '무엇을 도와드릴까요?',
      subtitle: '필요한 항목을 선택하거나 말씀해 주세요.',
      panelMode: _PanelMode.actions,
    );
  }

  Future<void> _startVoiceFlow() async {
    _flowTimer?.cancel();
    await _switchState(
      avatarState: ArmiAvatarState.listening,
      title: '듣고 있어요',
      subtitle: '천천히 말씀해 주세요.',
      panelMode: _PanelMode.voice,
    );
    await Future.delayed(const Duration(milliseconds: 1100));
    if (!mounted || _panelMode != _PanelMode.voice) return;

    await _switchState(
      avatarState: ArmiAvatarState.thinking,
      title: '요청을 분석하고 있어요',
      subtitle: '필요한 동작을 준비하고 있어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1100));
    if (!mounted || _panelMode != _PanelMode.voice) return;

    await _switchState(
      avatarState: ArmiAvatarState.speaking,
      title: '답변드릴게요',
      subtitle: '요청 내용을 확인했어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1100));
    if (!mounted || _panelMode != _PanelMode.voice) return;

    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '요청이 완료되었어요',
      subtitle: '기본 화면으로 돌아갈게요.',
    );
    _flowTimer = Timer(const Duration(milliseconds: 1200), _resetHome);
  }

  Future<void> _openAction(_QuickAction action) async {
    _flowTimer?.cancel();
    if (action.label == '직접입력') {
      await _openDirectInput();
      return;
    }
    _selectedAction = action;
    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '${action.label} 요청',
      subtitle: action.confirmText,
      panelMode: _PanelMode.quickConfirm,
    );
  }

  Future<void> _runQuickActionFlow() async {
    final action = _selectedAction;
    if (action == null) return;

    await _switchState(
      avatarState: ArmiAvatarState.thinking,
      title: '${action.label} 요청을 확인하고 있어요',
      subtitle: '작업 순서를 정리하고 있어요.',
    );
    await Future.delayed(const Duration(milliseconds: 900));
    if (!mounted || _panelMode != _PanelMode.quickConfirm) return;

    await _switchState(
      avatarState: ArmiAvatarState.moving,
      title: '로봇팔이 이동하고 있어요',
      subtitle: action.hintText,
    );
    await Future.delayed(const Duration(milliseconds: 1400));
    if (!mounted || _panelMode != _PanelMode.quickConfirm) return;

    await _switchState(
      avatarState: ArmiAvatarState.grabbing,
      title: '물건을 집고 있어요',
      subtitle: '안전하게 준비하고 있어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1400));
    if (!mounted || _panelMode != _PanelMode.quickConfirm) return;

    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '요청이 완료되었어요',
      subtitle: '${action.label}을 곧 전달해드릴게요.',
    );
    _flowTimer = Timer(const Duration(milliseconds: 1200), _resetHome);
  }

  Future<void> _openDirectInput() async {
    _flowTimer?.cancel();
    _textController.clear();
    await _switchState(
      avatarState: ArmiAvatarState.idle,
      title: '직접 입력',
      subtitle: '필요한 내용을 입력해 주세요.',
      panelMode: _PanelMode.directInput,
    );
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        _textFocusNode.requestFocus();
      }
    });
  }

  Future<void> _submitDirectInput() async {
    final text = _textController.text.trim();
    if (text.isEmpty) {
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '입력이 필요해요',
        subtitle: '요청 내용을 다시 입력해 주세요.',
      );
      return;
    }

    final isSearch = text.contains('날씨') || text.contains('뉴스') || text.contains('정보');
    await _switchState(
      avatarState: isSearch ? ArmiAvatarState.searching : ArmiAvatarState.thinking,
      title: isSearch ? '정보를 조회하고 있어요' : '요청을 분석하고 있어요',
      subtitle: isSearch ? '필요한 정보를 찾는 중이에요.' : '입력한 요청을 정리하고 있어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1200));
    if (!mounted || _panelMode != _PanelMode.directInput) return;

    await _switchState(
      avatarState: ArmiAvatarState.speaking,
      title: '답변드릴게요',
      subtitle: '입력하신 내용을 확인했어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1100));
    if (!mounted || _panelMode != _PanelMode.directInput) return;

    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '요청이 완료되었어요',
      subtitle: '처리 결과를 전달해드릴게요.',
    );
    _flowTimer = Timer(const Duration(milliseconds: 1200), _resetHome);
  }

  Future<void> _triggerEmergency() async {
    _flowTimer?.cancel();
    await _switchState(
      avatarState: ArmiAvatarState.alert,
      title: '간호사를 호출하고 있어요',
      subtitle: '잠시만 기다려 주세요.',
      panelMode: _PanelMode.emergency,
    );
  }

  Widget _glassSurface({
    required Widget child,
    double radius = 34,
    EdgeInsets padding = const EdgeInsets.all(24),
  }) {
    final accent = _accentForState(_avatarState);
    final borderRadius = BorderRadius.circular(radius);

    return Container(
      decoration: BoxDecoration(
        borderRadius: borderRadius,
        boxShadow: [
          // Thin glass panels need light around them, not a heavy solid fill.
          BoxShadow(
            color: Colors.white.withValues(alpha: 0.72),
            blurRadius: 18,
            spreadRadius: -8,
            offset: const Offset(-2, -2),
          ),
          BoxShadow(
            color: const Color(0xFFBFDFFF).withValues(alpha: 0.18),
            blurRadius: 28,
            spreadRadius: -10,
            offset: const Offset(0, 14),
          ),
          BoxShadow(
            color: accent.withValues(alpha: 0.055),
            blurRadius: 34,
            spreadRadius: -14,
            offset: const Offset(0, 18),
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: borderRadius,
        child: BackdropFilter(
          filter: ImageFilter.blur(
            sigmaX: 34,
            sigmaY: 34,
          ),
          child: Container(
            padding: padding,
            decoration: BoxDecoration(
              borderRadius: borderRadius,

              // Keep the actual fill almost transparent.
              // The glass effect comes from border + highlight + glow, not from a white card fill.
              color: Colors.white.withValues(alpha: 0.025),

              border: Border.all(
                color: Colors.white.withValues(alpha: 0.86),
                width: 1.2,
              ),

              // Very weak blue glass tint so the button is visible even over white.
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  Colors.white.withValues(alpha: 0.18),
                  const Color(0xFFBFDFFF).withValues(alpha: 0.105),
                  accent.withValues(alpha: 0.035),
                  Colors.white.withValues(alpha: 0.018),
                ],
                stops: const [0.0, 0.38, 0.72, 1.0],
              ),
            ),
            foregroundDecoration: BoxDecoration(
              borderRadius: borderRadius,
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  Colors.white.withValues(alpha: 0.34),
                  Colors.white.withValues(alpha: 0.08),
                  Colors.white.withValues(alpha: 0.00),
                ],
                stops: const [0.0, 0.20, 0.62],
              ),
            ),
            child: child,
          ),
        ),
      ),
    );
  }

  Widget _panelHeader({
    required IconData icon,
    required String title,
  }) {
    return Row(
      children: [
        Container(
          width: 60,
          height: 60,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [
                Colors.white.withValues(alpha: 0.94),
                ArmiColors.clinicalBlueSoft.withValues(alpha: 0.92),
              ],
            ),
            border: Border.all(
              color: Colors.white.withValues(alpha: 0.9),
            ),
          ),
          child: Icon(icon, size: 28, color: ArmiColors.clinicalBlue),
        ),
        const SizedBox(width: 18),
        Text(
          title,
          style: const TextStyle(
            fontSize: 30,
            fontWeight: FontWeight.w800,
            color: ArmiColors.textPrimary,
          ),
        ),
      ],
    );
  }

  Widget _actionTile(_QuickAction action) {
    return InkWell(
      borderRadius: BorderRadius.circular(30),
      onTap: () => _openAction(action),
      child: _glassSurface(
        radius: 30,
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        child: SizedBox(
          height: 76,
          child: Row(
            children: [
              Container(
                width: 50,
                height: 50,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: Colors.white.withValues(alpha: 0.035),
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      Colors.white.withValues(alpha: 0.20),
                      const Color(0xFFBFDFFF).withValues(alpha: 0.12),
                      _accentForState(_avatarState).withValues(alpha: 0.045),
                    ],
                    stops: const [0.0, 0.52, 1.0],
                  ),
                  border: Border.all(
                    color: Colors.white.withValues(alpha: 0.82),
                    width: 0.8,
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.white.withValues(alpha: 0.62),
                      blurRadius: 10,
                      spreadRadius: -6,
                      offset: const Offset(-2, -2),
                    ),
                    BoxShadow(
                      color: const Color(0xFFBFDFFF).withValues(alpha: 0.12),
                      blurRadius: 16,
                      spreadRadius: -8,
                      offset: const Offset(0, 8),
                    ),
                  ],
                ),
                child: Icon(
                  action.icon,
                  size: 25,
                  color: ArmiColors.clinicalBlue,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  action.label,
                  style: const TextStyle(
                    fontSize: 23,
                    fontWeight: FontWeight.w800,
                    color: ArmiColors.textPrimary,
                    letterSpacing: -0.4,
                  ),
                ),
              ),
              Icon(
                Icons.chevron_right_rounded,
                size: 28,
                color: ArmiColors.clinicalBlue.withValues(alpha: 0.44),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _decisionButtons({
    required String leftLabel,
    required VoidCallback onLeft,
    required String rightLabel,
    required VoidCallback onRight,
  }) {
    return Row(
      children: [
        Expanded(
          child: SizedBox(
            height: 82,
            child: _glassSurface(
              radius: 28,
              padding: EdgeInsets.zero,
              child: Material(
                color: Colors.transparent,
                child: InkWell(
                  borderRadius: BorderRadius.circular(28),
                  onTap: onLeft,
                  child: Center(
                    child: Text(
                      leftLabel,
                      style: const TextStyle(
                        fontSize: 25,
                        fontWeight: FontWeight.w800,
                        color: ArmiColors.textSecondary,
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
        const SizedBox(width: 18),
        Expanded(
          child: SizedBox(
            height: 82,
            child: FilledButton(
              onPressed: onRight,
              style: FilledButton.styleFrom(
                backgroundColor: _accentForState(_avatarState),
                foregroundColor: Colors.white,
                elevation: 0,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(28),
                ),
              ),
              child: Text(
                rightLabel,
                style: const TextStyle(
                  fontSize: 25,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _actionsPanel() {
    return ListView.separated(
      padding: EdgeInsets.zero,
      physics: const BouncingScrollPhysics(),
      itemCount: _actions.length,
      separatorBuilder: (_, __) => const SizedBox(height: 9),
      itemBuilder: (context, index) => _actionTile(_actions[index]),
    );
  }

  Widget _voicePanel() {
    return _glassSurface(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelHeader(icon: Icons.graphic_eq_rounded, title: '음성 요청'),
          const SizedBox(height: 26),
          Text(
            _statusTitle,
            style: const TextStyle(
              fontSize: 38,
              fontWeight: FontWeight.w900,
              color: ArmiColors.textPrimary,
            ),
          ),
          const SizedBox(height: 14),
          Text(
            _statusSubtitle,
            style: const TextStyle(
              fontSize: 24,
              height: 1.45,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
            ),
          ),
          const Spacer(),
          _decisionButtons(
            leftLabel: '닫기',
            onLeft: _resetHome,
            rightLabel: '중지',
            onRight: _resetHome,
          ),
        ],
      ),
    );
  }

  Widget _quickConfirmPanel() {
    final action = _selectedAction!;
    return _glassSurface(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelHeader(icon: action.icon, title: '빠른 요청'),
          const SizedBox(height: 26),
          Text(
            _statusTitle,
            style: const TextStyle(
              fontSize: 38,
              fontWeight: FontWeight.w900,
              color: ArmiColors.textPrimary,
            ),
          ),
          const SizedBox(height: 14),
          Text(
            _statusSubtitle,
            style: const TextStyle(
              fontSize: 24,
              height: 1.45,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
            ),
          ),
          const Spacer(),
          _decisionButtons(
            leftLabel: '아니요',
            onLeft: _resetHome,
            rightLabel: '전달하기',
            onRight: _runQuickActionFlow,
          ),
        ],
      ),
    );
  }

  Widget _directInputPanel() {
    return _glassSurface(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelHeader(icon: Icons.edit_outlined, title: '직접 입력'),
          const SizedBox(height: 24),
          Expanded(
            child: TextField(
              controller: _textController,
              focusNode: _textFocusNode,
              expands: true,
              minLines: null,
              maxLines: null,
              style: const TextStyle(
                fontSize: 24,
                fontWeight: FontWeight.w600,
                color: ArmiColors.textPrimary,
              ),
              decoration: InputDecoration(
                hintText: '필요한 내용을 입력해 주세요.',
                hintStyle: const TextStyle(
                  fontSize: 22,
                  color: ArmiColors.textMuted,
                ),
                filled: true,
                fillColor: Colors.white.withValues(alpha: 0.62),
                contentPadding: const EdgeInsets.all(22),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(26),
                  borderSide: BorderSide(
                    color: ArmiColors.clinicalBlueSoft.withValues(alpha: 0.85),
                  ),
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(26),
                  borderSide: BorderSide(
                    color: ArmiColors.clinicalBlueSoft.withValues(alpha: 0.85),
                  ),
                ),
                focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(26),
                  borderSide: BorderSide(
                    color: _accentForState(_avatarState),
                    width: 1.3,
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 22),
          _decisionButtons(
            leftLabel: '홈',
            onLeft: _resetHome,
            rightLabel: '전달하기',
            onRight: _submitDirectInput,
          ),
        ],
      ),
    );
  }

  Widget _emergencyPanel() {
    return _glassSurface(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelHeader(
            icon: Icons.notifications_active_rounded,
            title: '긴급 호출',
          ),
          const SizedBox(height: 26),
          Text(
            _statusTitle,
            style: const TextStyle(
              fontSize: 38,
              fontWeight: FontWeight.w900,
              color: ArmiColors.textPrimary,
            ),
          ),
          const SizedBox(height: 14),
          Text(
            _statusSubtitle,
            style: const TextStyle(
              fontSize: 24,
              height: 1.45,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
            ),
          ),
          const Spacer(),
          _decisionButtons(
            leftLabel: '닫기',
            onLeft: _resetHome,
            rightLabel: '확인',
            onRight: _resetHome,
          ),
        ],
      ),
    );
  }

  Widget _buildRightPanel() {
    switch (_panelMode) {
      case _PanelMode.actions:
        return _actionsPanel();
      case _PanelMode.voice:
        return _voicePanel();
      case _PanelMode.quickConfirm:
        return _quickConfirmPanel();
      case _PanelMode.directInput:
        return _directInputPanel();
      case _PanelMode.emergency:
        return _emergencyPanel();
    }
  }

  @override
  Widget build(BuildContext context) {
    final accent = _accentForState(_avatarState);

    return Scaffold(
      backgroundColor: const Color(0xFFF4F8FC),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            final height = constraints.maxHeight;
            final outerPadding = width * 0.018;
            final contentWidth = width - outerPadding;
            final contentHeight = height - 32;
            final baseAvatarSize = width >= 1280 ? 920.0 : 810.0;
            final avatarSize = _avatarState == ArmiAvatarState.alert
                ? baseAvatarSize * 0.82
                : baseAvatarSize;
            final avatarCenterY = contentHeight * 0.50;
            final avatarCenter = Offset(contentWidth * 0.5, avatarCenterY);
            final avatarLeft = avatarCenter.dx - avatarSize / 2;
            final avatarTop = avatarCenter.dy - avatarSize / 2;
            final panelWidth = contentWidth * 0.17;
            final panelLeft = contentWidth - panelWidth - 34;

            return Padding(
              padding: EdgeInsets.fromLTRB(outerPadding, 16, outerPadding, 16),
              child: Container(
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(36),
                  boxShadow: [
                    BoxShadow(
                      color: accent.withValues(alpha: 0.05),
                      blurRadius: 32,
                      offset: const Offset(0, 16),
                    ),
                  ],
                ),
                child: Stack(
                  children: [
                    Positioned.fill(
                      child: Transform.translate(
                        offset: Offset.zero,
                        child: ArmiHudBackground(
                          accent: accent,
                          animationValue: _hudController.value,
                        ),
                      ),
                    ),
                    const Positioned(left: 34, top: 30, child: _HeaderLeft()),
                    Positioned(
                      top: 28,
                      right: 34,
                      child: ArmiEmergencyButton(onTap: _triggerEmergency),
                    ),
                    Positioned(
                      left: avatarLeft,
                      top: avatarTop,
                      width: avatarSize,
                      height: avatarSize,
                      child: ArmiAvatarWebView(
                        key: _avatarKey,
                        initialState: _avatarState,
                      ),
                    ),
                    Positioned(
                      left: panelLeft,
                      top: 140,
                      width: panelWidth,
                      height: contentHeight - 148,
                      child: AnimatedSwitcher(
                        duration: const Duration(milliseconds: 320),
                        switchInCurve: Curves.easeOutCubic,
                        switchOutCurve: Curves.easeInCubic,
                        child: KeyedSubtree(
                          key: ValueKey(_panelMode),
                          child: _buildRightPanel(),
                        ),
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
}

class _HeaderLeft extends StatelessWidget {
  const _HeaderLeft();

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'ARMI',
          style: TextStyle(
            fontSize: 34,
            fontWeight: FontWeight.w900,
            color: ArmiColors.clinicalBlue,
            letterSpacing: -0.8,
          ),
        ),
        const SizedBox(height: 12),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(999),
            border: Border.all(
              color: Colors.white.withValues(alpha: 0.78),
              width: 0.9,
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.white.withValues(alpha: 0.52),
                blurRadius: 12,
                spreadRadius: -7,
                offset: const Offset(-2, -2),
              ),
              BoxShadow(
                color: ArmiColors.clinicalBlue.withValues(alpha: 0.07),
                blurRadius: 16,
                spreadRadius: -8,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: const Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.circle, size: 12, color: Color(0xFF18AE66)),
              SizedBox(width: 10),
              Text(
                '연결됨',
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: ArmiColors.textPrimary,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
