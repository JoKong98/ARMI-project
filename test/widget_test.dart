import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:armi_tablet_ui/app/armi_app.dart';

void main() {
  testWidgets('ARMI reference flow navigates by visible actions', (tester) async {
    tester.view.physicalSize = const Size(2560, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const ArmiApp());
    await tester.pump(const Duration(milliseconds: 800));

    expect(find.text('행복병원 | 501호'), findsOneWidget);
    expect(find.text('무엇을\n도와드릴까요?'), findsOneWidget);
    expect(find.text('말로 요청하기'), findsOneWidget);
    expect(find.text('직접 입력'), findsOneWidget);

    await tester.tap(find.text('물'));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('물을\n준비하고 있어요'), findsOneWidget);
    expect(find.text('1. 요청 확인'), findsOneWidget);
    expect(find.text('확인'), findsOneWidget);

    await tester.tap(find.text('확인'));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('무엇을\n도와드릴까요?'), findsOneWidget);

    await tester.tap(find.text('말로 요청하기'));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('듣고 있어요'), findsOneWidget);
    expect(find.text('예: 물 가져다줘'), findsOneWidget);

    await tester.tap(find.text('직접 입력').last);
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('직접 입력'), findsWidgets);
    expect(find.text('전달하기'), findsOneWidget);

    await tester.tap(find.text('전달하기'));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('다시\n말씀해 주세요'), findsOneWidget);

    await tester.tap(find.text('다시 말하기'));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('듣고 있어요'), findsOneWidget);

    await tester.tap(find.text('간호사 호출'));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('간호사를\n호출하고 있어요'), findsOneWidget);
  });
}
