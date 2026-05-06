import 'dart:async';
import 'dart:ui';

import 'package:flutter/material.dart';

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
    required this.canCancelMission,
    required this.isCancelingMission,
    required this.onClose,
    this.onCancelMission,
    required this.onExtentChanged,
    required this.showDirectInputComposer,
    required this.inputController,
    required this.inputFocusNode,
    required this.onSubmitDirectInput,
  });

  final DraggableScrollableController controller;
  final List<ArmiConversationMessage> messages;
  final bool canCancelMission;
  final bool isCancelingMission;
  final VoidCallback onClose;
  final VoidCallback? onCancelMission;
  final ValueChanged<double> onExtentChanged;
  final bool showDirectInputComposer;
  final TextEditingController inputController;
  final FocusNode inputFocusNode;
  final VoidCallback onSubmitDirectInput;

  @override
  State<ArmiConversationSheet> createState() => _ArmiConversationSheetState();
}

class _ArmiConversationSheetState extends State<ArmiConversationSheet> {
  ScrollController? _messageScrollController;
  bool _shouldScrollToLatest = false;
  bool _forceScrollToLatest = false;
  bool _isAnimatingSheet = false;

  @override
  void initState() {
    super.initState();
    _shouldScrollToLatest = widget.messages.isNotEmpty;
    _forceScrollToLatest = true;
  }

  @override
  void didUpdateWidget(covariant ArmiConversationSheet oldWidget) {
    super.didUpdateWidget(oldWidget);

    if (widget.messages.length != oldWidget.messages.length) {
      _shouldScrollToLatest = true;
      _forceScrollToLatest = true;
    }
  }

  bool _isNearBottom() {
    final controller = _messageScrollController;
    if (controller == null || !controller.hasClients) {
      return true;
    }

    final position = controller.position;
    return position.maxScrollExtent - position.pixels < 120;
  }

  void _scrollToLatest({bool force = false}) {
    final controller = _messageScrollController;
    if (controller == null || !controller.hasClients) {
      return;
    }

    if (!force && !_isNearBottom()) {
      return;
    }

    controller.animateTo(
      controller.position.maxScrollExtent,
      duration: const Duration(milliseconds: 260),
      curve: Curves.easeOutCubic,
    );
  }

  void _scheduleScrollIfNeeded(ScrollController scrollController) {
    _messageScrollController = scrollController;

    if (!_shouldScrollToLatest) {
      return;
    }

    final force = _forceScrollToLatest;
    _shouldScrollToLatest = false;
    _forceScrollToLatest = false;

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) {
        return;
      }
      _scrollToLatest(force: force);
    });
  }

  Future<void> _expandSheet() async {
    if (_isAnimatingSheet || !widget.controller.isAttached) return;
    _isAnimatingSheet = true;
    try {
      await widget.controller.animateTo(
        0.96,
        duration: const Duration(milliseconds: 260),
        curve: Curves.easeOutCubic,
      );
      _scrollToLatest(force: true);
    } finally {
      _isAnimatingSheet = false;
    }
  }

  Future<void> _collapseSheet() async {
    if (_isAnimatingSheet || !widget.controller.isAttached) return;
    _isAnimatingSheet = true;
    try {
      await widget.controller.animateTo(
        0.20,
        duration: const Duration(milliseconds: 240),
        curve: Curves.easeOutCubic,
      );
      _scrollToLatest(force: true);
    } finally {
      _isAnimatingSheet = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    return TweenAnimationBuilder<double>(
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
      child: NotificationListener<DraggableScrollableNotification>(
        onNotification: (notification) {
          widget.onExtentChanged(notification.extent);
          return false;
        },
        child: DraggableScrollableSheet(
          controller: widget.controller,
          initialChildSize: 0.20,
          minChildSize: 0.18,
          maxChildSize: 0.96,
          snap: true,
          snapSizes: const [0.20, 0.96],
          builder: (context, scrollController) {
            _scheduleScrollIfNeeded(scrollController);

            final bottomInset = MediaQuery.viewInsetsOf(context).bottom;
            final horizontalInset =
                (MediaQuery.sizeOf(context).width * 0.10).clamp(52.0, 120.0);

            return Padding(
              padding: EdgeInsets.fromLTRB(
                horizontalInset,
                0,
                horizontalInset,
                bottomInset + 12,
              ),
              child: ClipRRect(
                borderRadius:
                    const BorderRadius.vertical(top: Radius.circular(28)),
                child: BackdropFilter(
                  filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: Colors.white.withValues(alpha: 0.05),
                      borderRadius: const BorderRadius.vertical(
                        top: Radius.circular(28),
                      ),
                      border: Border.all(
                        color: Colors.white.withValues(alpha: 0.84),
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
                          onVerticalDragEnd: (details) {
                            final velocity = details.primaryVelocity ?? 0;
                            if (velocity > 120) {
                              unawaited(_collapseSheet());
                            } else if (velocity < -120) {
                              unawaited(_expandSheet());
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
                                      color: ArmiColors.textMuted.withValues(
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
                                    const Expanded(
                                      child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            '대화 모드',
                                            style: TextStyle(
                                              fontSize: 33,
                                              fontWeight: FontWeight.w800,
                                              color: ArmiColors.textPrimary,
                                            ),
                                          ),
                                          SizedBox(height: 4),
                                          Text(
                                            'ARMI와 나눈 대화를 텍스트로 확인할 수 있어요.',
                                            style: TextStyle(
                                              fontSize: 22,
                                              fontWeight: FontWeight.w600,
                                              color: ArmiColors.textSecondary,
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                    Transform.translate(
                                      offset: const Offset(0, -10),
                                      child: IconButton(
                                        padding: EdgeInsets.zero,
                                        constraints: const BoxConstraints(
                                          minWidth: 44,
                                          minHeight: 44,
                                        ),
                                        iconSize: 48,
                                        splashRadius: 30,
                                        onPressed: widget.onClose,
                                        icon: const Icon(Icons.close_rounded),
                                        color: ArmiColors.textSecondary,
                                        tooltip: '대화 모드 닫기',
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ),
                        // ── 고정: 요청 취소 버튼 (있을 때만) ─────────────
                        if (widget.canCancelMission)
                          Padding(
                            padding: const EdgeInsets.fromLTRB(18, 0, 18, 14),
                            child: SizedBox(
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
                                    borderRadius: BorderRadius.circular(18),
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
                          ),
                        // ── 스크롤 가능한 메시지 영역 ─────────────────────
                        Expanded(
                          child: CustomScrollView(
                            controller: scrollController,
                            slivers: [
                              if (widget.messages.isEmpty)
                                const SliverToBoxAdapter(
                                  child: Padding(
                                    padding:
                                        EdgeInsets.fromLTRB(18, 12, 18, 18),
                                    child: Text(
                                      '대화를 시작하면 여기에서 텍스트로 확인할 수 있어요.',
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
            );
          },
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
      alignment: message.isUser
          ? Alignment.centerRight
          : Alignment.centerLeft,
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
                color: message.isUser
                    ? Colors.white70
                    : ArmiColors.textMuted,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              message.text,
              style: TextStyle(
                fontSize: 27,
                fontWeight: FontWeight.w600,
                height: 1.42,
                color: message.isUser
                    ? Colors.white
                    : ArmiColors.textPrimary,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              _ArmiConversationSheetState._formatTime(message.createdAt),
              style: TextStyle(
                fontSize: 19,
                fontWeight: FontWeight.w600,
                color: message.isUser
                    ? Colors.white70
                    : ArmiColors.textMuted,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
