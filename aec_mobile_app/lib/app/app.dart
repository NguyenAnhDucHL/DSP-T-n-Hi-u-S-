import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/app_shell.dart';
import 'package:aec_mobile_app/app/bootstrap.dart';
import 'package:aec_mobile_app/app/theme/app_theme.dart';

/// Root Widget khởi tạo ứng dụng (`lib/app/app.dart`).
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
