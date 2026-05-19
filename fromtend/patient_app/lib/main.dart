import 'package:flutter/material.dart';

import 'app/armi_app.dart';
import 'features/config/local_config.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await LocalConfig.load();
  runApp(const ArmiApp());
}
