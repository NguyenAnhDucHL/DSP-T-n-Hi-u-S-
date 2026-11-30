import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/app.dart';
import 'package:aec_mobile_app/app/bootstrap.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final dependencies = await AppBootstrap.initialize();
  runApp(AecMobileApp(dependencies: dependencies));
}
