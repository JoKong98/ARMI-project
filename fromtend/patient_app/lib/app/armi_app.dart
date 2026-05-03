import 'package:flutter/material.dart';

import '../screens/patient_tesseract_home_screen.dart';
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
        colorScheme: const ColorScheme.light(
          primary: ArmiColors.primary,
          secondary: ArmiColors.nurseCall,
          surface: ArmiColors.surface,
          outline: ArmiColors.border,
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
      home: const PatientTesseractHomeScreen(),
    );
  }
}
