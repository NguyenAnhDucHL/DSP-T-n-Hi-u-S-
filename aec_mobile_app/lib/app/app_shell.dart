import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/bootstrap.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/aec_studio_screen.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/lan_call_screen.dart';
import 'package:aec_mobile_app/features/live_hardware/presentation/live_hardware_screen.dart';

/// Khung điều hướng chính (theo chuẩn `lib/app/app_shell.dart` của SourceCodeLeos).
class AppShell extends StatefulWidget {
  const AppShell({super.key, required this.dependencies});

  final AppDependencies dependencies;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _selectedIndex = 0;

  String get _subtitle {
    switch (_selectedIndex) {
      case 0:
        return 'DSP Studio (PBFDAF / NLMS + DTD + Wiener)';
      case 1:
        return 'Hardware AEC (Android / iOS Native)';
      default:
        return 'Gọi Video & Thoại LAN 2 chiều (Desktop ↔ Mobile)';
    }
  }

  @override
  Widget build(BuildContext context) {
    final config = widget.dependencies.config;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${config.appName} · ${config.courseCode}',
              style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
            ),
            Text(
              _subtitle,
              style: const TextStyle(fontSize: 11, color: Color(0xFFE2E8F0)),
            ),
          ],
        ),
      ),
      body: IndexedStack(
        index: _selectedIndex,
        children: [
          AecStudioScreen(controller: widget.dependencies.studioController),
          LiveHardwareScreen(controller: widget.dependencies.liveController),
          LanCallScreen(controller: widget.dependencies.lanCallController),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex,
        onDestinationSelected: (idx) => setState(() => _selectedIndex = idx),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.graphic_eq_outlined),
            selectedIcon: Icon(Icons.graphic_eq),
            label: 'DSP Studio',
          ),
          NavigationDestination(
            icon: Icon(Icons.mic_none),
            selectedIcon: Icon(Icons.mic),
            label: 'Live Hardware',
          ),
          NavigationDestination(
            icon: Icon(Icons.video_call_outlined),
            selectedIcon: Icon(Icons.video_call),
            label: 'Gọi LAN',
          ),
        ],
      ),
    );
  }
}
