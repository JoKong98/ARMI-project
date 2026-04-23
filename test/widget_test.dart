import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:armi_tablet_ui/app/armi_app.dart';

void main() {
  testWidgets('ARMI flow navigates by buttons', (tester) async {
    tester.view.physicalSize = const Size(2560, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const ArmiApp());

    expect(find.text('ARMI'), findsOneWidget);
    expect(find.text('무엇을 도와드릴까요?'), findsOneWidget);
    expect(find.text('핸드폰'), findsOneWidget);
    expect(find.text('직접입력'), findsOneWidget);

    await tester.tap(find.text('핸드폰'));
    await tester.pump(const Duration(milliseconds: 350));

    expect(find.text('핸드폰을 가져오고 있어요'), findsOneWidget);
    expect(find.text('70%'), findsWidgets);

    await tester.tap(find.text('의료 전달').first);
    await tester.pump(const Duration(milliseconds: 350));

    expect(find.text('알겠어요, 저장할게요'), findsOneWidget);
    expect(find.text('의료진 전달 완료'), findsOneWidget);

    await tester.tap(find.text('홈').first);
    await tester.pump(const Duration(milliseconds: 350));

    expect(find.text('무엇을 도와드릴까요?'), findsOneWidget);
  });
}
