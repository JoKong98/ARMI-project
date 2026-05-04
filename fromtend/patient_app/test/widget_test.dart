import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:armi_tablet_ui/app/armi_app.dart';
import 'package:armi_tablet_ui/features/onboarding/armi_welcome_screen.dart';

void main() {
  testWidgets('ARMI app opens tesseract onboarding screen', (tester) async {
    tester.view.physicalSize = const Size(2560, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const ArmiApp());
    await tester.pump(const Duration(milliseconds: 300));

    expect(find.byType(ArmiWelcomeScreen), findsOneWidget);
    expect(find.text('ARMI'), findsOneWidget);
    expect(find.text('연결됨'), findsOneWidget);
    expect(find.text('음성 등록 시작'), findsOneWidget);
  });
}
