import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:armi_tablet_ui/app/armi_app.dart';
import 'package:armi_tablet_ui/features/onboarding/armi_voice_screen.dart';
import 'package:armi_tablet_ui/features/onboarding/armi_welcome_screen.dart';

void main() {
  testWidgets('ARMI app opens onboarding and moves to voice screen',
      (tester) async {
    tester.view.physicalSize = const Size(2560, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const ArmiApp());
    await tester.pump(const Duration(milliseconds: 2800));

    expect(find.byType(ArmiWelcomeScreen), findsOneWidget);
    expect(find.byType(ElevatedButton), findsWidgets);

    await tester.tap(find.byType(ElevatedButton).first);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 450));

    expect(find.byType(ArmiVoiceScreen), findsOneWidget);
    expect(find.byIcon(Icons.mic_rounded), findsWidgets);
  });
}
