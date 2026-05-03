import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:armi_tablet_ui/app/armi_app.dart';
import 'package:armi_tablet_ui/screens/patient_tesseract_home_screen.dart';

void main() {
  testWidgets('ARMI app opens tesseract home screen', (tester) async {
    tester.view.physicalSize = const Size(2560, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const ArmiApp());
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.byType(PatientTesseractHomeScreen), findsOneWidget);
    expect(find.text('ARMI'), findsOneWidget);
    expect(find.text('연결됨'), findsOneWidget);
    expect(find.text('긴급 호출'), findsOneWidget);
    expect(find.text('물'), findsOneWidget);
    expect(find.text('직접입력'), findsOneWidget);
  });
}
