import 'dart:async';

import 'package:flutter/material.dart';

import '../constants/armi_avatar_state.dart';
import '../theme/armi_colors.dart';
import '../widgets/armi_avatar_webview.dart';
import '../widgets/armi_emergency_button.dart';
import '../widgets/armi_hud_background.dart';
import '../widgets/voice_wave_bar.dart';

enum _PanelMode { actions, voice, quickConfirm, directInput, emergency }

class _QuickAction {
  const _QuickAction(this.label, this.icon);

  final String label;
  final IconData icon;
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

  final List<_QuickAction> _quickActions = const [
    _QuickAction('물', Icons.water_drop_rounded),
    _QuickAction('휴대폰', Icons.smartphone_rounded),
    _QuickAction('티슈', Icons.inventory_2_rounded),
    _QuickAction('수건', Icons.layers_rounded),
    _QuickAction('직접입력', Icons.edit_outlined),
  ];

  _PanelMode _panelMode = _PanelMode.actions;
  _QuickAction? _selectedAction;
  String _avatarState = ArmiAvatarState.idle;
  String _panelTitle = '무엇을 도와드릴까요?';
  String _panelSubtitle = '필요한 항목을 선택하거나 말씀해 주세요.';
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
        return const Color(0xFFC59A69);
      case ArmiAvatarState.thinking:
        return const Color(0xFF786BD6);
      case ArmiAvatarState.speaking:
        return const Color(0xFF4180FF);
      case ArmiAvatarState.searching:
        return const Color(0xFF2B68EA);
      case ArmiAvatarState.moving:
        return const Color(0xFFD08C4E);
      case ArmiAvatarState.grabbing:
        return const Color(0xFF3DAE91);
      case ArmiAvatarState.alert:
        return const Color(0xFFD95B5B);
      case ArmiAvatarState.confirm:
        return const Color(0xFF4EB699);
      case ArmiAvatarState.confused:
        return const Color(0xFFB88954);
      case ArmiAvatarState.idle:
      default:
        return const Color(0xFF7CB4F4);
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
      _panelTitle = title;
      _panelSubtitle = subtitle;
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
    await Future.delayed(const Duration(milliseconds: 1200));
    if (!mounted || _panelMode != _PanelMode.voice) return;
    await _switchState(
      avatarState: ArmiAvatarState.thinking,
      title: '요청을 분석하고 있어요',
      subtitle: '필요한 동작을 준비하고 있어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1200));
    if (!mounted || _panelMode != _PanelMode.voice) return;
    await _switchState(
      avatarState: ArmiAvatarState.speaking,
      title: '답변드릴게요',
      subtitle: '요청 내용을 확인했어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1200));
    if (!mounted || _panelMode != _PanelMode.voice) return;
    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '요청이 완료되었어요',
      subtitle: '다시 기본 화면으로 돌아갈게요.',
    );
    _flowTimer = Timer(const Duration(milliseconds: 1200), _resetHome);
  }

  Future<void> _openQuickAction(_QuickAction action) async {
    _flowTimer?.cancel();
    if (action.label == '직접입력') {
      await _openDirectInput();
      return;
    }
    _selectedAction = action;
    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '${action.label} 요청',
      subtitle: '${action.label}을 준비할까요?',
      panelMode: _PanelMode.quickConfirm,
    );
  }

  Future<void> _runQuickActionFlow() async {
    final action = _selectedAction;
    if (action == null) return;
    await _switchState(
      avatarState: ArmiAvatarState.thinking,
      title: '${action.label} 요청을 준비하고 있어요',
      subtitle: '작업 순서를 확인하고 있어요.',
    );
    await Future.delayed(const Duration(milliseconds: 900));
    if (!mounted || _panelMode != _PanelMode.quickConfirm) return;
    await _switchState(
      avatarState: ArmiAvatarState.moving,
      title: '로봇팔이 이동하고 있어요',
      subtitle: '${action.label} 위치로 이동 중이에요.',
    );
    await Future.delayed(const Duration(milliseconds: 1400));
    if (!mounted || _panelMode != _PanelMode.quickConfirm) return;
    await _switchState(
      avatarState: ArmiAvatarState.grabbing,
      title: '물건을 집고 있어요',
      subtitle: '${action.label}을 안전하게 준비하고 있어요.',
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
        title: '다시 입력해 주세요',
        subtitle: '입력된 요청을 확인하지 못했어요.',
      );
      return;
    }
    final isSearch = text.contains('날씨') || text.contains('뉴스') || text.contains('정보');
    await _switchState(
      avatarState:
          isSearch ? ArmiAvatarState.searching : ArmiAvatarState.thinking,
      title: isSearch ? '정보를 조회하고 있어요' : '요청을 분석하고 있어요',
      subtitle: isSearch ? '필요한 내용을 찾는 중이에요.' : '입력된 요청을 정리하고 있어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1300));
    if (!mounted || _panelMode != _PanelMode.directInput) return;
    await _switchState(
      avatarState: ArmiAvatarState.speaking,
      title: '답변드릴게요',
      subtitle: '입력하신 내용을 확인했어요.',
    );
    await Future.delayed(const Duration(milliseconds: 1200));
    if (!mounted || _panelMode != _PanelMode.directInput) return;
    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '요청이 완료되었어요',
      subtitle: '곧 처리 결과를 전달할게요.',
    );
    _flowTimer = Timer(const Duration(milliseconds: 1200), _resetHome);
  }

  Future<void> _triggerEmergency() async {
    _flowTimer?.cancel();
    await _switchState(
      avatarState: ArmiAvatarState.alert,
      title: '긴급 호출 중이에요',
      subtitle: '간호사에게 바로 연결하고 있어요.',
      panelMode: _PanelMode.emergency,
    );
  }

  Widget _buildQuickActionButton(_QuickAction action) {
    return InkWell(
      borderRadius: BorderRadius.circular(30),
      onTap: () => _openQuickAction(action),
      child: Container(
        height: 104,
        padding: const EdgeInsets.symmetric(horizontal: 22),
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.86),
          borderRadius: BorderRadius.circular(30),
          border: Border.all(color: ArmiColors.clinicalBlueSoft, width: 1.1),
          boxShadow: [
            BoxShadow(
              color: _accentForState(_avatarState).withValues(alpha: 0.08),
              blurRadius: 20,
              offset: const Offset(0, 12),
            ),
          ],
        ),
        child: Row(
          children: [
            Container(
              width: 62,
              height: 62,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: ArmiColors.clinicalBlueSoft.withValues(alpha: 0.75),
              ),
              child: Icon(action.icon, size: 30, color: ArmiColors.clinicalBlue),
            ),
            const SizedBox(width: 18),
            Expanded(
              child: Text(
                action.label,
                style: const TextStyle(
                  fontSize: 26,
                  fontWeight: FontWeight.w900,
                  color: ArmiColors.textPrimary,
                ),
              ),
            ),
            Icon(
              Icons.chevron_right_rounded,
              size: 34,
              color: ArmiColors.clinicalBlue.withValues(alpha: 0.70),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildActionsPanel() {
    return Column(
      children: _quickActions
          .map(
            (action) => Padding(
              padding: const EdgeInsets.only(bottom: 16),
              child: _buildQuickActionButton(action),
            ),
          )
          .toList(),
    );
  }

  Widget _buildPanelShell({
    required String title,
    required IconData icon,
    required Widget body,
  }) {
    return Container(
      padding: const EdgeInsets.fromLTRB(24, 24, 24, 24),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.84),
        borderRadius: BorderRadius.circular(34),
        border: Border.all(color: ArmiColors.clinicalBlueSoft, width: 1.2),
        boxShadow: [
          BoxShadow(
            color: _accentForState(_avatarState).withValues(alpha: 0.07),
            blurRadius: 26,
            offset: const Offset(0, 14),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 58,
                height: 58,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: ArmiColors.clinicalBlueSoft.withValues(alpha: 0.75),
                ),
                child: Icon(icon, size: 30, color: ArmiColors.clinicalBlue),
              ),
              const SizedBox(width: 16),
              Text(
                title,
                style: const TextStyle(
                  fontSize: 30,
                  fontWeight: FontWeight.w900,
                  color: ArmiColors.textPrimary,
                ),
              ),
            ],
          ),
          const SizedBox(height: 22),
          Expanded(child: body),
        ],
      ),
    );
  }

  Widget _buildPanelButtons({
    required String leftLabel,
    required VoidCallback onLeft,
    required String rightLabel,
    required VoidCallback onRight,
  }) {
    return Row(
      children: [
        Expanded(
          child: SizedBox(
            height: 88,
            child: OutlinedButton.icon(
              onPressed: onLeft,
              icon: const Icon(Icons.close_rounded, size: 26),
              label: Text(
                leftLabel,
                style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w900),
              ),
              style: OutlinedButton.styleFrom(
                foregroundColor: ArmiColors.textSecondary,
                side: BorderSide(
                  color: _accentForState(_avatarState).withValues(alpha: 0.22),
                  width: 1.4,
                ),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(26),
                ),
                backgroundColor: Colors.white.withValues(alpha: 0.88),
              ),
            ),
          ),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: SizedBox(
            height: 88,
            child: FilledButton.icon(
              onPressed: onRight,
              icon: const Icon(Icons.arrow_forward_rounded, size: 26),
              label: Text(
                rightLabel,
                style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w900),
              ),
              style: FilledButton.styleFrom(
                backgroundColor: _accentForState(_avatarState),
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(26),
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildVoicePanel() {
    return _buildPanelShell(
      title: '음성 요청',
      icon: Icons.graphic_eq_rounded,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            _panelTitle,
            style: const TextStyle(
              fontSize: 34,
              fontWeight: FontWeight.w900,
              color: ArmiColors.textPrimary,
            ),
          ),
          const SizedBox(height: 14),
          Text(
            _panelSubtitle,
            style: const TextStyle(
              fontSize: 23,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
              height: 1.45,
            ),
          ),
          const Spacer(),
          _buildPanelButtons(
            leftLabel: '홈',
            onLeft: _resetHome,
            rightLabel: '중지',
            onRight: _resetHome,
          ),
        ],
      ),
    );
  }

  Widget _buildQuickConfirmPanel() {
    final action = _selectedAction!;
    return _buildPanelShell(
      title: '빠른 요청',
      icon: action.icon,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            _panelTitle,
            style: const TextStyle(
              fontSize: 34,
              fontWeight: FontWeight.w900,
              color: ArmiColors.textPrimary,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            _panelSubtitle,
            style: const TextStyle(
              fontSize: 23,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
              height: 1.45,
            ),
          ),
          const Spacer(),
          _buildPanelButtons(
            leftLabel: '아니요',
            onLeft: _resetHome,
            rightLabel: '전달하기',
            onRight: _runQuickActionFlow,
          ),
        ],
      ),
    );
  }

  Widget _buildDirectInputPanel() {
    return _buildPanelShell(
      title: '직접 입력',
      icon: Icons.edit_outlined,
      body: Column(
        children: [
          Expanded(
            child: TextField(
              controller: _textController,
              focusNode: _textFocusNode,
              minLines: null,
              maxLines: null,
              expands: true,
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
                fillColor: ArmiColors.backgroundSoft,
                contentPadding: const EdgeInsets.all(22),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(26),
                  borderSide: BorderSide(
                    color: _accentForState(_avatarState).withValues(alpha: 0.18),
                  ),
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(26),
                  borderSide: BorderSide(
                    color: _accentForState(_avatarState).withValues(alpha: 0.18),
                  ),
                ),
                focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(26),
                  borderSide: BorderSide(
                    color: _accentForState(_avatarState),
                    width: 1.4,
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 22),
          _buildPanelButtons(
            leftLabel: '홈',
            onLeft: _resetHome,
            rightLabel: '전달하기',
            onRight: _submitDirectInput,
          ),
        ],
      ),
    );
  }

  Widget _buildEmergencyPanel() {
    return _buildPanelShell(
      title: '긴급 호출',
      icon: Icons.notifications_active_rounded,
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            _panelTitle,
            style: const TextStyle(
              fontSize: 34,
              fontWeight: FontWeight.w900,
              color: ArmiColors.textPrimary,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            _panelSubtitle,
            style: const TextStyle(
              fontSize: 23,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textSecondary,
              height: 1.45,
            ),
          ),
          const Spacer(),
          _buildPanelButtons(
            leftLabel: '홈',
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
        return _buildActionsPanel();
      case _PanelMode.voice:
        return _buildVoicePanel();
      case _PanelMode.quickConfirm:
        return _buildQuickConfirmPanel();
      case _PanelMode.directInput:
        return _buildDirectInputPanel();
      case _PanelMode.emergency:
        return _buildEmergencyPanel();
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
            final contentWidth = width - outerPadding * 2;
            final contentHeight = height - 32;
            final avatarSize = width >= 1280 ? 520.0 : 420.0;
            final avatarCenterX =
                _panelMode == _PanelMode.actions ? contentWidth * 0.38 : contentWidth * 0.22;
            final avatarCenterY = contentHeight * 0.50;
            final avatarLeft = avatarCenterX - avatarSize / 2;
            final avatarTop = avatarCenterY - avatarSize / 2;
            final panelLeft =
                _panelMode == _PanelMode.actions ? contentWidth * 0.69 : avatarLeft + avatarSize + 42;

            return Padding(
              padding: EdgeInsets.fromLTRB(
                outerPadding,
                16,
                outerPadding,
                16,
              ),
              child: Container(
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(36),
                  boxShadow: [
                    BoxShadow(
                      color: accent.withValues(alpha: 0.07),
                      blurRadius: 26,
                      offset: const Offset(0, 14),
                    ),
                  ],
                ),
                child: Stack(
                  children: [
                    Positioned.fill(
                      child: ArmiHudBackground(
                        accent: accent,
                        animationValue: _hudController.value,
                      ),
                    ),
                    const Positioned(left: 36, top: 34, child: _HeaderLeft()),
                    Positioned(
                      top: 26,
                      right: 30,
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
                      right: 30,
                      top: 110,
                      bottom: 146,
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
                    Positioned(
                      left: 34,
                      right: 34,
                      bottom: 28,
                      height: 112,
                      child: GestureDetector(
                        onTap: _startVoiceFlow,
                        child: VoiceWaveBar(
                          accent: accent,
                          animationValue: _hudController.value,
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
            color: Colors.white.withValues(alpha: 0.78),
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: ArmiColors.border),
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
