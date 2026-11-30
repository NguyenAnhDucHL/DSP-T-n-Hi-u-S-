import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/app_shell.dart';
import 'package:aec_mobile_app/app/bootstrap.dart';
import 'package:aec_mobile_app/app/theme/app_theme.dart';

/// Root Widget (theo chuẩn `lib/app/app.dart` của SourceCodeLeos).
class AecMobileApp extends StatelessWidget {
  const AecMobileApp({super.key, required this.dependencies});

  final AppDependencies dependencies;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: '${dependencies.config.appName} · ${dependencies.config.courseCode}',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light,
      home: AppShell(dependencies: dependencies),
    );
  }
}
