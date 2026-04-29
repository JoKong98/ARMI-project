import 'dart:math' as math;

import 'package:flutter/widgets.dart';

class ArmiScreenMetrics {
  const ArmiScreenMetrics({
    required this.isCompact,
    required this.isPhone,
    required this.quickDockColumns,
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

  final bool isCompact;
  final bool isPhone;
  final int quickDockColumns;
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
        isCompact: false,
        isPhone: false,
        quickDockColumns: 5,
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

    final shortest = math.min(width, height);
    final isPhone = shortest < 700;
    final isCompact = width < 980;

    final baseWidth = isPhone ? 430.0 : 1600.0;
    final baseHeight = isPhone ? 932.0 : 1000.0;
    final minScale = isPhone ? 0.88 : 0.72;
    final maxScale = isPhone ? 1.08 : 1.0;
    final scale =
        math.min(width / baseWidth, height / baseHeight).clamp(minScale, maxScale);

    final outerPadding =
        (isPhone ? 10 * scale : 16 * scale).clamp(8, 22).toDouble();
    final innerPadding =
        (isPhone ? 18 * scale : 42 * scale).clamp(14, 50).toDouble();
    final cardGap =
        (isPhone ? 12 * scale : 18 * scale).clamp(10, 22).toDouble();

    return ArmiScreenMetrics(
      isCompact: isCompact,
      isPhone: isPhone,
      quickDockColumns: isPhone ? 3 : 5,
      outerPadding: outerPadding,
      innerPadding: innerPadding,
      panelRadius: (isPhone ? 24 * scale : 34 * scale).clamp(18.0, 38.0),
      topGap: (isPhone ? 12 * scale : 16 * scale).clamp(8.0, 22.0),
      sectionGap: (isPhone ? 16 * scale : 22 * scale).clamp(12.0, 28.0),
      smallGap: (isPhone ? 10 * scale : 14 * scale).clamp(8.0, 16.0),
      cardGap: cardGap,
      topLabelSize: (isPhone ? 17 * scale : 25 * scale).clamp(15.0, 27.0),
      nurseCallHeight: (isPhone ? 54 * scale : 72 * scale).clamp(48.0, 78.0),
      nurseCallIconSize:
          (isPhone ? 18 * scale : 26 * scale).clamp(16.0, 28.0),
      nurseCallTextSize:
          (isPhone ? 16 * scale : 22 * scale).clamp(14.0, 24.0),
      nurseCallHorizontalPadding:
          (isPhone ? 16 * scale : 26 * scale).clamp(14.0, 28.0),
      nurseCallVerticalPadding:
          (isPhone ? 10 * scale : 14 * scale).clamp(8.0, 16.0),
      heroInset: (8 * scale).clamp(0.0, 12.0),
      heroTitleSize: (isPhone ? 42 * scale : 80 * scale).clamp(30.0, 84.0),
      heroSubtitleSize:
          (isPhone ? 18 * scale : 22 * scale).clamp(15.0, 26.0),
      textGap: (isPhone ? 10 * scale : 14 * scale).clamp(8.0, 18.0),
      helperGap: (isPhone ? 16 * scale : 30 * scale).clamp(12.0, 32.0),
      helperHorizontalPadding:
          (isPhone ? 16 * scale : 22 * scale).clamp(12.0, 24.0),
      helperVerticalPadding:
          (isPhone ? 10 * scale : 14 * scale).clamp(8.0, 14.0),
      helperIconCircle: (isPhone ? 34 * scale : 44 * scale).clamp(28.0, 48.0),
      helperTextSize: (isPhone ? 15 * scale : 22 * scale).clamp(13.0, 24.0),
      characterSize: (isPhone ? 240 * scale : 400 * scale).clamp(180.0, 420.0),
      actionHeight: (isPhone ? 72 * scale : 116 * scale).clamp(64.0, 124.0),
      singleActionHeight:
          (isPhone ? 64 * scale : 86 * scale).clamp(56.0, 92.0),
      actionHorizontalPadding:
          (isPhone ? 22 * scale : 44 * scale).clamp(18.0, 52.0),
      actionIconCircle:
          (isPhone ? 46 * scale : 76 * scale).clamp(38.0, 82.0),
      secondaryIconSize:
          (isPhone ? 22 * scale : 30 * scale).clamp(18.0, 32.0),
      actionTextSize: (isPhone ? 22 * scale : 36 * scale).clamp(18.0, 40.0),
      surfacePaddingX:
          (isPhone ? 18 * scale : 32 * scale).clamp(14.0, 36.0),
      surfacePaddingY:
          (isPhone ? 16 * scale : 26 * scale).clamp(12.0, 30.0),
      surfaceRadius: (isPhone ? 20 * scale : 26 * scale).clamp(16.0, 30.0),
      progressNodeSize:
          (isPhone ? 54 * scale : 74 * scale).clamp(44.0, 78.0),
      progressLabelSize:
          (isPhone ? 16 * scale : 20 * scale).clamp(13.0, 24.0),
      promptIconCircle:
          (isPhone ? 52 * scale : 68 * scale).clamp(42.0, 72.0),
      promptTextSize: (isPhone ? 18 * scale : 24 * scale).clamp(14.0, 28.0),
      inputTextSize: (isPhone ? 18 * scale : 26 * scale).clamp(16.0, 30.0),
      bottomDockTopGap:
          (isPhone ? 14 * scale : 18 * scale).clamp(8.0, 22.0),
      bottomDockHeight:
          (isPhone ? 280 * scale : 220 * scale).clamp(220.0, 320.0),
      dockGap: (isPhone ? 10 * scale : 4 * scale).clamp(4.0, 12.0),
      dockIconCircle:
          (isPhone ? 82 * scale : 148 * scale).clamp(68.0, 156.0),
      dockIconSize: (isPhone ? 34 * scale : 80 * scale).clamp(28.0, 88.0),
      dockLabelGap: (isPhone ? 8 * scale : 12 * scale).clamp(6.0, 14.0),
      dockTextSize: (isPhone ? 18 * scale : 34 * scale).clamp(15.0, 38.0),
    );
  }
}
