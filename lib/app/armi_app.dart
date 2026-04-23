import 'package:flutter/material.dart';

import '../features/home/armi_home_screen.dart';
import '../theme/armi_colors.dart';

class ArmiApp extends StatelessWidget {
  const ArmiApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'ARMI',
      theme: ThemeData(
        scaffoldBackgroundColor: ArmiColors.background,
        colorScheme: ColorScheme.fromSeed(
          seedColor: ArmiColors.primary,
          surface: Colors.white,
        ),
        textTheme: const TextTheme(
          displayMedium: TextStyle(
            fontSize: 72,
            fontWeight: FontWeight.w700,
            color: ArmiColors.textPrimary,
            letterSpacing: -1.2,
          ),
          headlineMedium: TextStyle(
            fontSize: 52,
            fontWeight: FontWeight.w700,
            color: ArmiColors.textPrimary,
            letterSpacing: -0.8,
          ),
          titleLarge: TextStyle(
            fontSize: 32,
            fontWeight: FontWeight.w700,
            color: ArmiColors.textPrimary,
          ),
          bodyLarge: TextStyle(
            fontSize: 26,
            fontWeight: FontWeight.w500,
            color: ArmiColors.textSecondary,
            height: 1.4,
          ),
        ),
        useMaterial3: true,
      ),
      home: const ArmiHomeScreen(),
    );
  }
}
