import 'dart:math' as math;

import 'package:flutter/widgets.dart';

/// Galaxy Tab S11 가로형 기준의 반응형 메트릭.
/// 1600x1000 기준 scale 산출 후 0.72~1.0 사이 클램프.
class ArmiScreenMetrics {
  const ArmiScreenMetrics({
    required this.outerPadding,
    required this.innerPadding,
    required this.panelRadius,
    required this.topGap,
    required this.sectionGap,
    required this.smallGap,
    required this.cardGap,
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
    required this.bottomDockTopGap,
    required this.bottomDockHeight,
    required this.dockGap,
    required this.dockIconCircle,
    required this.dockIconSize,
    required this.dockLabelGap,
    required this.dockTextSize,
  });

  final double outerPadding;
  final double innerPadding;
  final double panelRadius;
  final double topGap;
  final double sectionGap;
  final double smallGap;
  final double cardGap;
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
  final double bottomDockTopGap;
  final double bottomDockHeight;
  final double dockGap;
  final double dockIconCircle;
  final double dockIconSize;
  final double dockLabelGap;
  final double dockTextSize;

  factory ArmiScreenMetrics.zero() => const ArmiScreenMetrics(
        outerPadding: 0,
        innerPadding: 0,
        panelRadius: 0,
        topGap: 0,
        sectionGap: 0,
        smallGap: 0,
        cardGap: 0,
        topLabelSize: 12,
        nurseCallHeight: 0,
        nurseCallIconSize: 0,
        nurseCallTextSize: 12,
        nurseCallHorizontalPadding: 0,
        nurseCallVerticalPadding: 0,
        heroInset: 0,
        heroTitleSize: 12,
        heroSubtitleSize: 12,
        textGap: 0,
        helperGap: 0,
        helperHorizontalPadding: 0,
        helperVerticalPadding: 0,
        helperIconCircle: 0,
        helperTextSize: 12,
        characterSize: 0,
        actionHeight: 0,
        singleActionHeight: 0,
        actionHorizontalPadding: 0,
        actionIconCircle: 0,
        secondaryIconSize: 0,
        actionTextSize: 12,
        surfacePaddingX: 0,
        surfacePaddingY: 0,
        surfaceRadius: 0,
        progressNodeSize: 0,
        progressLabelSize: 12,
        promptIconCircle: 0,
        promptTextSize: 12,
        inputTextSize: 12,
        bottomDockTopGap: 0,
        bottomDockHeight: 0,
        dockGap: 0,
        dockIconCircle: 0,
        dockIconSize: 0,
        dockLabelGap: 0,
        dockTextSize: 12,
      );

  factory ArmiScreenMetrics.fromConstraints(BoxConstraints constraints) {
    final width = constraints.maxWidth;
    final height = constraints.maxHeight;
    if (width < 1 || height < 1) {
      return ArmiScreenMetrics.zero();
    }
    final scale = math.min(width / 1600, height / 1000).clamp(0.72, 1.0);

    final outerPadding = (16 * scale).clamp(12, 22).toDouble();
    final innerPadding = (42 * scale).clamp(22, 50).toDouble();
    final cardGap = (18 * scale).clamp(12, 22).toDouble();

    return ArmiScreenMetrics(
      outerPadding: outerPadding,
      innerPadding: innerPadding,
      panelRadius: (34 * scale).clamp(24.0, 38.0),
      topGap: (16 * scale).clamp(12.0, 22.0),
      sectionGap: (22 * scale).clamp(16.0, 28.0),
      smallGap: (14 * scale).clamp(10.0, 16.0),
      cardGap: cardGap,
      topLabelSize: (25 * scale).clamp(19.0, 27.0),
      nurseCallHeight: (72 * scale).clamp(56.0, 78.0),
      nurseCallIconSize: (26 * scale).clamp(20.0, 28.0),
      nurseCallTextSize: (22 * scale).clamp(18.0, 24.0),
      nurseCallHorizontalPadding: (26 * scale).clamp(18.0, 28.0),
      nurseCallVerticalPadding: (14 * scale).clamp(10.0, 16.0),
      heroInset: (8 * scale).clamp(0.0, 12.0),
      heroTitleSize: (80 * scale).clamp(48.0, 84.0),
      heroSubtitleSize: (22 * scale).clamp(18.0, 26.0),
      textGap: (14 * scale).clamp(10.0, 18.0),
      helperGap: (30 * scale).clamp(18.0, 32.0),
      helperHorizontalPadding: (22 * scale).clamp(16.0, 24.0),
      helperVerticalPadding: (14 * scale).clamp(10.0, 14.0),
      helperIconCircle: (44 * scale).clamp(36.0, 48.0),
      helperTextSize: (22 * scale).clamp(18.0, 24.0),
      characterSize: (400 * scale).clamp(260.0, 420.0),
      actionHeight: (116 * scale).clamp(86.0, 124.0),
      singleActionHeight: (86 * scale).clamp(64.0, 92.0),
      actionHorizontalPadding: (44 * scale).clamp(30.0, 52.0),
      actionIconCircle: (76 * scale).clamp(58.0, 82.0),
      secondaryIconSize: (30 * scale).clamp(22.0, 32.0),
      actionTextSize: (36 * scale).clamp(28.0, 40.0),
      surfacePaddingX: (32 * scale).clamp(20.0, 36.0),
      surfacePaddingY: (26 * scale).clamp(18.0, 30.0),
      surfaceRadius: (26 * scale).clamp(20.0, 30.0),
      progressNodeSize: (74 * scale).clamp(54.0, 78.0),
      progressLabelSize: (20 * scale).clamp(16.0, 24.0),
      promptIconCircle: (68 * scale).clamp(52.0, 72.0),
      promptTextSize: (24 * scale).clamp(18.0, 28.0),
      inputTextSize: (26 * scale).clamp(20.0, 30.0),
      bottomDockTopGap: (18 * scale).clamp(10.0, 22.0),
      bottomDockHeight: (220 * scale).clamp(170.0, 238.0),
      dockGap: (4 * scale).clamp(2.0, 6.0),
      dockIconCircle: (148 * scale).clamp(112.0, 156.0),
      dockIconSize: (80 * scale).clamp(60.0, 88.0),
      dockLabelGap: (12 * scale).clamp(8.0, 14.0),
      dockTextSize: (34 * scale).clamp(26.0, 38.0),
    );
  }
}
