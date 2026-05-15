import 'dart:async';
import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../theme/armi_colors.dart';

class ArmiConversationMessage {
  const ArmiConversationMessage({
    required this.id,
    required this.text,
    required this.isUser,
    required this.createdAt,
  });

  final String id;
  final String text;
  final bool isUser;
  final DateTime createdAt;
}

class ArmiConversationSheet extends StatefulWidget {
  const ArmiConversationSheet({
    super.key,
    required this.controller,
    required this.messages,
    required this.messageCount,
    required this.canCancelMission,
    required this.isCancelingMission,
    required this.canEmergencyStopRobot,
    required this.isSendingEmergencyStop,
    required this.onClose,
    this.onCancelMission,
    this.onEmergencyStopRobot,
    required this.onExtentChanged,
    required this.showDirectInputComposer,
    required this.inputController,
    required this.inputFocusNode,
    required this.onSubmitDirectInput,
    required this.collapseRequestId,
    required this.expandRequestId,
    this.isNightMode = false,
  });

  /// 패널 외부에서 collapse를 요청하는 단조 증가 카운터.
  /// didUpdateWidget이 변화를 감지해 _collapseSheet()를 호출한다.
  final int collapseRequestId;

  /// 패널 외부에서 expand를 요청하는 단조 증가 카운터.
  /// AI 응답이 도착하면 증가시켜 시트를 자동으로 펼친다.
  final int expandRequestId;

  /// 메시지 목록의 논리적 변경 횟수. 동일한 List 객체를 재사용하므로
  /// length 비교 대신 이 값을 비교해 스크롤을 트리거한다.
  final int messageCount;

  // API 호환을 위해 유지하되 패널 높이 제어에는 사용하지 않는다.
  final DraggableScrollableController controller;

  final List<ArmiConversationMessage> messages;
  final bool canCancelMission;
  final bool isCancelingMission;
  final bool canEmergencyStopRobot;
  final bool isSendingEmergencyStop;
  final VoidCallback onClose;
  final VoidCallback? onCancelMission;
  final VoidCallback? onEmergencyStopRobot;
  final ValueChanged<double> onExtentChanged;
  final bool showDirectInputComposer;
  final TextEditingController inputController;
  final FocusNode inputFocusNode;
  final VoidCallback onSubmitDirectInput;
  final bool isNightMode;

  @override
  State<ArmiConversationSheet> createState() => _ArmiConversationSheetState();
}

class _ArmiConversationSheetState extends State<ArmiConversationSheet> {
  late final ScrollController _messageScrollController;
  bool _isExpanded = false;
  bool _isAnimatingSheet = false;
  bool _isClosePressed = false;

  static const double _collapsedHeightRatio = 0.16;
  static const double _expandedHeightRatio = 0.88;

  @override
  void initState() {
    super.initState();
    _messageScrollController = ScrollController();
    widget.onExtentChanged(_collapsedHeightRatio);
    if (widget.messages.isNotEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _scrollToLatest(force: true);
      });
    }
  }

  @override
  void didUpdateWidget(covariant ArmiConversationSheet oldWidget) {
    super.didUpdateWidget(oldWidget);

    if (widget.messageCount != oldWidget.messageCount) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _scrollToLatest(force: true);
      });
    }

    if (widget.expandRequestId != oldWidget.expandRequestId) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) unawaited(_expandSheet());
      });
    }

    if (widget.collapseRequestId != oldWidget.collapseRequestId) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) unawaited(_collapseSheet());
      });
    }
  }

  @override
  void dispose() {
    _messageScrollController.dispose();
    super.dispose();
  }

  // ── 스크롤 헬퍼 ─────────────────────────────────────────────────────────────

  bool _isNearBottom() {
    if (!_messageScrollController.hasClients) return true;
    final position = _messageScrollController.position;
    return position.maxScrollExtent - position.pixels < 120;
  }

  void _scrollToLatest({bool force = false}) {
    if (!_messageScrollController.hasClients) return;
    if (!force && !_isNearBottom()) return;
    _messageScrollController.animateTo(
      _messageScrollController.position.maxScrollExtent,
      duration: const Duration(milliseconds: 260),
      curve: Curves.easeOutCubic,
    );
  }

  // ── 패널 높이 제어 ──────────────────────────────────────────────────────────

  Future<void> _expandSheet() async {
    if (_isExpanded || _isAnimatingSheet) return;
    setState(() {
      _isAnimatingSheet = true;
      _isExpanded = true;
    });
    widget.onExtentChanged(_expandedHeightRatio);
    await Future<void>.delayed(const Duration(milliseconds: 270));
    if (!mounted) return;
    setState(() {
      _isAnimatingSheet = false;
    });
    _scrollToLatest(force: true);
  }

  Future<void> _collapseSheet() async {
    if (!_isExpanded || _isAnimatingSheet) return;
    setState(() {
      _isAnimatingSheet = true;
      _isExpanded = false;
    });
    widget.onExtentChanged(_collapsedHeightRatio);
    await Future<void>.delayed(const Duration(milliseconds: 250));
    if (!mounted) return;
    setState(() {
      _isAnimatingSheet = false;
    });
    _scrollToLatest(force: true);
  }

  void _toggleSheet() {
    if (_isExpanded) {
      unawaited(_collapseSheet());
    } else {
      unawaited(_expandSheet());
    }
  }

  void _handleWholeSheetVerticalDrag(DragUpdateDetails details) {
    final dy = details.primaryDelta ?? 0;
    if (!_isExpanded && dy < -3) unawaited(_expandSheet());
  }

  // ── Build ───────────────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    final screenHeight = MediaQuery.sizeOf(context).height;
    final bottomInset = MediaQuery.viewInsetsOf(context).bottom;
    final horizontalInset =
        (MediaQuery.sizeOf(context).width * 0.10).clamp(52.0, 120.0);
    final targetHeight =
        screenHeight * (_isExpanded ? _expandedHeightRatio : _collapsedHeightRatio);

    return Align(
      alignment: Alignment.bottomCenter,
      child: TweenAnimationBuilder<double>(
        tween: Tween(begin: 0, end: 1),
        duration: const Duration(milliseconds: 640),
        curve: Curves.easeOutCubic,
        builder: (context, progress, child) {
          return Opacity(
            opacity: progress,
            child: Transform.translate(
              offset: Offset(0, (1 - progress) * 72),
              child: child,
            ),
          );
        },
        child: Padding(
          padding: EdgeInsets.fromLTRB(
            horizontalInset,
            0,
            horizontalInset,
            bottomInset + 12,
          ),
          child: GestureDetector(
            behavior: HitTestBehavior.translucent,
            onVerticalDragUpdate: _handleWholeSheetVerticalDrag,
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 260),
              curve: Curves.easeOutCubic,
              height: targetHeight,
              child: ClipRRect(
                borderRadius:
                    const BorderRadius.vertical(top: Radius.circular(28)),
                child: BackdropFilter(
                  filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: widget.isNightMode
                          ? const Color(0xFF111827).withValues(alpha: 0.88)
                          : Colors.white.withValues(alpha: 0.05),
                      borderRadius: const BorderRadius.vertical(
                        top: Radius.circular(28),
                      ),
                      border: Border.all(
                        color: widget.isNightMode
                            ? const Color(0x334B5563)
                            : Colors.white.withValues(alpha: 0.84),
                      ),
                      boxShadow: const [
                        BoxShadow(
                          color: Color(0x10000000),
                          blurRadius: 18,
                          offset: Offset(0, -6),
                        ),
                      ],
                    ),
                    child: Column(
                      children: [
                        // ── 고정 헤더: 드래그 바 + 제목 + X ──────────────
                        GestureDetector(
                          behavior: HitTestBehavior.opaque,
                          onTap: _toggleSheet,
                          onVerticalDragUpdate: (details) {
                            final dy = details.primaryDelta ?? 0;
                            if (dy < -3) {
                              unawaited(_expandSheet());
                            } else if (dy > 3) {
                              unawaited(_collapseSheet());
                            }
                          },
                          onVerticalDragEnd: (details) {
                            final velocity = details.primaryVelocity ?? 0;
                            if (velocity < -100) {
                              unawaited(_expandSheet());
                            } else if (velocity > 100) {
                              unawaited(_collapseSheet());
                            }
                          },
                          child: Padding(
                            padding: const EdgeInsets.fromLTRB(18, 6, 14, 10),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Center(
                                  child: Container(
                                    width: 54,
                                    height: 5,
                                    decoration: BoxDecoration(
                                      color: widget.isNightMode
                                          ? const Color(0xFF475569)
                                          : ArmiColors.textMuted.withValues(
                                              alpha: 0.32,
                                            ),
                                      borderRadius: BorderRadius.circular(999),
                                    ),
                                  ),
                                ),
                                const SizedBox(height: 8),
                                Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            '대화 모드',
                                            style: TextStyle(
                                              fontSize: 33,
                                              fontWeight: FontWeight.w800,
                                              color: widget.isNightMode
                                                  ? const Color(0xFFF8FAFC)
                                                  : ArmiColors.textPrimary,
                                            ),
                                          ),
                                          const SizedBox(height: 4),
                                          Text(
                                            '필요할 때만 펼쳐서 대화를 확인하세요.',
                                            style: TextStyle(
                                              fontSize: 22,
                                              fontWeight: FontWeight.w600,
                                              color: widget.isNightMode
                                                  ? const Color(0xFFCBD5E1)
                                                  : ArmiColors.textSecondary,
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                    Transform.translate(
                                      offset: const Offset(0, -10),
                                      child: GestureDetector(
                                        onTap: () {
                                          HapticFeedback.lightImpact();
                                          widget.onClose();
                                        },
                                        onTapDown: (_) => setState(() => _isClosePressed = true),
                                        onTapUp: (_) => setState(() => _isClosePressed = false),
                                        onTapCancel: () => setState(() => _isClosePressed = false),
                                        child: AnimatedScale(
                                          scale: _isClosePressed ? 0.88 : 1.0,
                                          duration: const Duration(milliseconds: 80),
                                          curve: Curves.easeOutCubic,
                                          child: AnimatedContainer(
                                            duration: const Duration(milliseconds: 80),
                                            width: 56,
                                            height: 56,
                                            decoration: BoxDecoration(
                                              color: _isClosePressed
                                                  ? const Color(0x30607D8B)
                                                  : const Color(0x18607D8B),
                                              shape: BoxShape.circle,
                                              border: Border.all(
                                                color: const Color(0x40607D8B),
                                                width: 1.2,
                                              ),
                                            ),
                                            child: const Icon(
                                              Icons.close_rounded,
                                              size: 28,
                                              color: ArmiColors.textSecondary,
                                            ),
                                          ),
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ),
                        // ── 고정: 요청 취소 버튼 (있을 때만) ─────────────
                        if (widget.canEmergencyStopRobot ||
                            widget.canCancelMission)
                          Padding(
                            padding: const EdgeInsets.fromLTRB(18, 0, 18, 14),
                            child: Column(
                              children: [
                                if (widget.canEmergencyStopRobot)
                                  SizedBox(
                                    height: 48,
                                    width: double.infinity,
                                    child: FilledButton.icon(
                                      onPressed: widget.isSendingEmergencyStop
                                          ? null
                                          : widget.onEmergencyStopRobot,
                                      style: FilledButton.styleFrom(
                                        backgroundColor: const Color(0xFFD92D20),
                                        disabledBackgroundColor:
                                            const Color(0xFFF0A9A4),
                                        shape: RoundedRectangleBorder(
                                          borderRadius:
                                              BorderRadius.circular(18),
                                        ),
                                      ),
                                      icon: const Icon(
                                        Icons.stop_circle_outlined,
                                        size: 24,
                                        color: Colors.white,
                                      ),
                                      label: Text(
                                        widget.isSendingEmergencyStop
                                            ? '\uC815\uC9C0 \uC804\uC1A1 \uC911...'
                                            : '\uB85C\uBD07 \uAE34\uAE09\uC815\uC9C0',
                                        style: const TextStyle(
                                          fontSize: 24,
                                          fontWeight: FontWeight.w800,
                                          color: Colors.white,
                                        ),
                                      ),
                                    ),
                                  ),
                                if (widget.canEmergencyStopRobot &&
                                    widget.canCancelMission)
                                  const SizedBox(height: 10),
                                if (widget.canCancelMission)
                                  SizedBox(
                                    height: 48,
                                    width: double.infinity,
                                    child: OutlinedButton.icon(
                                      onPressed: widget.isCancelingMission
                                          ? null
                                          : widget.onCancelMission,
                                      style: OutlinedButton.styleFrom(
                                        side: BorderSide(
                                          color: const Color(0xFFD85C5C)
                                              .withValues(alpha: 0.28),
                                        ),
                                        backgroundColor: Colors.white.withValues(
                                          alpha: 0.18,
                                        ),
                                        shape: RoundedRectangleBorder(
                                          borderRadius:
                                              BorderRadius.circular(18),
                                        ),
                                      ),
                                      icon: const Icon(
                                        Icons.close_rounded,
                                        size: 24,
                                        color: Color(0xFFD85C5C),
                                      ),
                                      label: Text(
                                        widget.isCancelingMission
                                            ? '취소 중...'
                                            : '요청 취소',
                                        style: const TextStyle(
                                          fontSize: 24,
                                          fontWeight: FontWeight.w800,
                                          color: Color(0xFFD85C5C),
                                        ),
                                      ),
                                    ),
                                  ),
                              ],
                            ),
                          ),
                        // ── 스크롤 가능한 메시지 영역 ─────────────────────
                        Expanded(
                          child: CustomScrollView(
                            controller: _messageScrollController,
                            slivers: [
                              if (widget.messages.isEmpty)
                                const SliverToBoxAdapter(
                                  child: Padding(
                                    padding:
                                        EdgeInsets.fromLTRB(18, 12, 18, 18),
                                    child: Text(
                                      'ARMI와 나눈 대화가 여기에 표시돼요.',
                                      style: TextStyle(
                                        fontSize: 26,
                                        fontWeight: FontWeight.w600,
                                        color: ArmiColors.textSecondary,
                                      ),
                                    ),
                                  ),
                                )
                              else
                                SliverPadding(
                                  padding:
                                      const EdgeInsets.fromLTRB(18, 0, 18, 12),
                                  sliver: SliverList.builder(
                                    itemCount: widget.messages.length,
                                    itemBuilder: (context, index) {
                                      final message = widget.messages[index];
                                      return Padding(
                                        padding:
                                            const EdgeInsets.only(bottom: 10),
                                        child: _ConversationBubble(
                                          message: message,
                                        ),
                                      );
                                    },
                                  ),
                                ),
                              SliverToBoxAdapter(
                                child: AnimatedSwitcher(
                                  duration: const Duration(milliseconds: 220),
                                  child: widget.showDirectInputComposer
                                      ? Padding(
                                          padding: const EdgeInsets.fromLTRB(
                                            18,
                                            4,
                                            18,
                                            22,
                                          ),
                                          child: Row(
                                            children: [
                                              Expanded(
                                                child: DecoratedBox(
                                                  decoration: BoxDecoration(
                                                    color:
                                                        Colors.white.withValues(
                                                      alpha: 0.72,
                                                    ),
                                                    borderRadius:
                                                        BorderRadius.circular(
                                                            18),
                                                    border: Border.all(
                                                      color: ArmiColors.border
                                                          .withValues(
                                                              alpha: 0.8),
                                                    ),
                                                  ),
                                                  child: TextField(
                                                    controller:
                                                        widget.inputController,
                                                    focusNode:
                                                        widget.inputFocusNode,
                                                    minLines: 1,
                                                    maxLines: 3,
                                                    textInputAction:
                                                        TextInputAction.send,
                                                    onSubmitted: (_) => widget
                                                        .onSubmitDirectInput(),
                                                    decoration:
                                                        const InputDecoration(
                                                      hintText:
                                                          '필요한 내용을 직접 입력해 주세요.',
                                                      hintStyle: TextStyle(
                                                        fontSize: 22,
                                                        fontWeight:
                                                            FontWeight.w600,
                                                      ),
                                                      border: InputBorder.none,
                                                      contentPadding:
                                                          EdgeInsets.symmetric(
                                                        horizontal: 16,
                                                        vertical: 14,
                                                      ),
                                                    ),
                                                  ),
                                                ),
                                              ),
                                              const SizedBox(width: 10),
                                              FilledButton(
                                                onPressed:
                                                    widget.onSubmitDirectInput,
                                                style: FilledButton.styleFrom(
                                                  backgroundColor:
                                                      ArmiColors.primary,
                                                  minimumSize:
                                                      const Size(74, 52),
                                                  shape: RoundedRectangleBorder(
                                                    borderRadius:
                                                        BorderRadius.circular(
                                                            18),
                                                  ),
                                                ),
                                                child: const Text(
                                                  '전송',
                                                  style: TextStyle(
                                                    fontSize: 22,
                                                    fontWeight: FontWeight.w800,
                                                  ),
                                                ),
                                              ),
                                            ],
                                          ),
                                        )
                                      : const SizedBox(height: 16),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  static DateTime _toKst(DateTime time) =>
      time.toUtc().add(const Duration(hours: 9));

  static String _formatTime(DateTime time) {
    final kst = _toKst(time);
    final hour = kst.hour.toString().padLeft(2, '0');
    final minute = kst.minute.toString().padLeft(2, '0');
    return '$hour:$minute';
  }
}

class _ConversationBubble extends StatelessWidget {
  const _ConversationBubble({required this.message});

  final ArmiConversationMessage message;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment:
          message.isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: const BoxConstraints(maxWidth: 420),
        padding: const EdgeInsets.fromLTRB(14, 12, 14, 10),
        decoration: BoxDecoration(
          color: message.isUser
              ? ArmiColors.primary.withValues(alpha: 0.92)
              : Colors.white.withValues(alpha: 0.68),
          borderRadius: BorderRadius.circular(22),
          border: Border.all(
            color: message.isUser
                ? ArmiColors.primaryDeep.withValues(alpha: 0.18)
                : Colors.white.withValues(alpha: 0.46),
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              message.isUser ? '환자' : 'ARMI',
              style: TextStyle(
                fontSize: 19,
                fontWeight: FontWeight.w700,
                color: message.isUser ? Colors.white70 : ArmiColors.textMuted,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              message.text,
              style: TextStyle(
                fontSize: 27,
                fontWeight: FontWeight.w600,
                height: 1.42,
                color: message.isUser ? Colors.white : ArmiColors.textPrimary,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              _ArmiConversationSheetState._formatTime(message.createdAt),
              style: TextStyle(
                fontSize: 19,
                fontWeight: FontWeight.w600,
                color: message.isUser ? Colors.white70 : ArmiColors.textMuted,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
