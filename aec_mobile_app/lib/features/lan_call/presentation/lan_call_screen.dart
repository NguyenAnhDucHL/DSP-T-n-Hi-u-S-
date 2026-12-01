import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/lan_controls_and_telemetry_cards.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/lan_video_stage.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';

/// Màn hình Feature 3: Gọi Video & Thoại song công qua mạng LAN (Desktop <-> Mobile).
class LanCallScreen extends StatefulWidget {
  const LanCallScreen({super.key, required this.controller});

  final LanCallController controller;

  @override
  State<LanCallScreen> createState() => _LanCallScreenState();
}

class _LanCallScreenState extends State<LanCallScreen> {
  late final TextEditingController _hostController;
  late final TextEditingController _portController;

  @override
  void initState() {
    super.initState();
    _hostController = TextEditingController(text: widget.controller.state.host);
    _portController = TextEditingController(
      text: '${widget.controller.state.port}',
    );
  }

  @override
  void dispose() {
    _hostController.dispose();
    _portController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.controller,
      builder: (context, _) {
        final s = widget.controller.state;
        if (_hostController.text != s.host && s.host.isNotEmpty) {
          _hostController.text = s.host;
        }

        return ListView(
          padding: const EdgeInsets.all(AppSpacing.md),
          children: [
            if (s.errorMessage != null) ...[
              AppErrorBanner(message: s.errorMessage!),
              const SizedBox(height: AppSpacing.md),
            ],
            LanVideoStage(state: s),
            const SizedBox(height: AppSpacing.md),
            LanLiveControlsCard(state: s, controller: widget.controller),
            const SizedBox(height: AppSpacing.md),
            LanTelemetryCard(state: s),
            const SizedBox(height: AppSpacing.md),
            _buildConnectionCard(s),
          ],
        );
      },
    );
  }

  Widget _buildConnectionCard(LanCallState s) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Kết nối Desktop App qua mạng LAN',
                    style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                  ),
                ),
                TextButton.icon(
                  onPressed: s.isConnected || s.isBusy
                      ? null
                      : widget.controller.discoverDesktops,
                  icon: const Icon(Icons.radar, size: 18),
                  label: const Text('Tìm máy tính LAN'),
                ),
              ],
            ),
            if (s.discoveredDesktops.isNotEmpty) ...[
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: s.discoveredDesktops
                    .map(
                      (d) => ActionChip(
                        avatar: const Icon(Icons.computer, size: 16),
                        label: Text(
                          d.displayLabel,
                          style: const TextStyle(fontSize: 12),
                        ),
                        onPressed: s.isConnected
                            ? null
                            : () {
                                widget.controller.selectDiscoveredDesktop(d);
                                _hostController.text = d.host;
                                _portController.text = '${d.port}';
                              },
                      ),
                    )
                    .toList(),
              ),
              const SizedBox(height: AppSpacing.sm),
            ],
            Row(
              children: [
                Expanded(
                  flex: 3,
                  child: TextField(
                    controller: _hostController,
                    enabled: !s.isConnected && !s.isBusy,
                    decoration: const InputDecoration(
                      labelText: 'IP máy tính (LAN)',
                      hintText: 'VD: 192.168.1.10',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                    keyboardType: TextInputType.url,
                    onChanged: widget.controller.setHost,
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  flex: 1,
                  child: TextField(
                    controller: _portController,
                    enabled: !s.isConnected && !s.isBusy,
                    decoration: const InputDecoration(
                      labelText: 'Cổng',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                    keyboardType: TextInputType.number,
                    onChanged: (val) {
                      final parsed = int.tryParse(val);
                      if (parsed != null) widget.controller.setPort(parsed);
                    },
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: s.isConnected
                    ? AppColors.stateDanger
                    : AppColors.brandBlue,
                padding: const EdgeInsets.symmetric(vertical: 13),
              ),
              onPressed: s.isBusy
                  ? null
                  : () {
                      if (s.isConnected) {
                        widget.controller.disconnectCall();
                      } else {
                        final port =
                            int.tryParse(_portController.text.trim()) ?? s.port;
                        widget.controller.connectAndStartCall(
                          hostOverride: _hostController.text.trim(),
                          portOverride: port,
                        );
                      }
                    },
              icon: Icon(s.isConnected ? Icons.call_end : Icons.video_call),
              label: Text(
                s.isConnected
                    ? 'Ngắt Cuộc Gọi LAN'
                    : (s.isBusy
                          ? 'Đang kết nối...'
                          : 'Kết nối & Gọi Video / Thoại LAN'),
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              s.statusMessage,
              style: const TextStyle(
                fontSize: 12,
                color: AppColors.textSecondary,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
