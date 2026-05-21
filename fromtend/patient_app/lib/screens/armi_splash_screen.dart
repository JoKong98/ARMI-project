import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../features/onboarding/tablet_setup_screen.dart';

class ArmiSplashScreen extends StatefulWidget {
  const ArmiSplashScreen({super.key});

  @override
  State<ArmiSplashScreen> createState() => _ArmiSplashScreenState();
}

class _ArmiSplashScreenState extends State<ArmiSplashScreen> {
  @override
  void initState() {
    super.initState();
    SystemChrome.setEnabledSystemUIMode(SystemUiMode.immersiveSticky);
    Future.delayed(const Duration(milliseconds: 2000), () {
      if (mounted) {
        Navigator.of(context).pushReplacement(
          MaterialPageRoute(builder: (_) => const TabletSetupScreen()),
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: SizedBox.expand(
        child: Image.asset(
          'assets/images/armi_splash.png',
          fit: BoxFit.cover,
        ),
      ),
    );
  }
}
