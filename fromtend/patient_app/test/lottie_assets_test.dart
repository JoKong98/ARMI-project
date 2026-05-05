import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lottie/lottie.dart';

void main() {
  const animationAssets = <String, String>{
    'idle': 'assets/animations/idle.json',
    'yes': 'assets/animations/yes.json',
    'no': 'assets/animations/no.json',
    'alert': 'assets/animations/alert.json',
    'thinking': 'assets/animations/thinking.json',
    'jump': 'assets/animations/jump.json',
    'listen': 'assets/animations/listen.json',
    'speaking': 'assets/animations/speaking.json',
  };

  for (final entry in animationAssets.entries) {
    testWidgets('${entry.key} parses as a Lottie composition', (tester) async {
      final composition = await AssetLottie(entry.value).load();
      expect(
        composition,
        isNotNull,
        reason: '${entry.value} should be readable by the Lottie parser.',
      );
    });

    testWidgets('${entry.key} renders without runtime exceptions', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Center(
              child: SizedBox(
                width: 320,
                height: 320,
                child: Lottie.asset(
                  entry.value,
                  repeat: false,
                  fit: BoxFit.contain,
                ),
              ),
            ),
          ),
        ),
      );

      await tester.pump();
      expect(
        tester.takeException(),
        isNull,
        reason: '${entry.value} threw during initial paint.',
      );

      await tester.pump(const Duration(milliseconds: 500));
      expect(
        tester.takeException(),
        isNull,
        reason: '${entry.value} threw while advancing frames.',
      );
    });
  }
}
