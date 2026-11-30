import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_controller.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';
import 'package:aec_mobile_app/shared/widgets/status_badge.dart';

/// Màn hình Feature 2: Thu-phát Live Hardware AEC (Android AcousticEchoCanceler / iOS VoiceProcessingIO).
class LiveHardwareScreen extends StatelessWidget {
  const LiveHardwareScreen({super.key, required this.controller});

  final LiveHardwareController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final st = controller.state;
        final cap = st.capabilities;

        return ListView(
          padding: const EdgeInsets.all(AppSpacing.lg),
          children: [
            if (st.errorMessage != null) ...[
              AppErrorBanner(message: st.errorMessage!),
              const SizedBox(height: AppSpacing.md),
            ],
            Card(
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.lg),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Expanded(
                          child: Text(
                            'Thông số Phần cứng Âm thanh',
                            style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                          ),
                        ),
                        StatusBadge(
                          label: cap.hardwareAecAvailable ? 'AEC Ready' : 'Simulator',
                          color: cap.hardwareAecAvailable
                              ? AppColors.stateSuccess
                              : AppColors.textMuted,
                          icon: Icons.memory,
                        ),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.md),
                    Text(
                      'Thiết bị: ${cap.deviceModel}',
                      style: const TextStyle(color: AppColors.textSecondary),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Hệ điều hành: ${cap.platform}',
                      style: const TextStyle(color: AppColors.textSecondary),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Trạng thái: ${st.statusMessage}',
                      style: const TextStyle(
                        color: AppColors.brandPrimary,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(AppSpacing.lg),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Điều khiển Audio Routing & Hardware AEC',
                      style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                    ),
                    const SizedBox(height: AppSpacing.md),
                    DropdownButtonFormField<AudioRouteType>(
                      initialValue: st.audioRoute,
                      decoration: const InputDecoration(
                        labelText: 'Định tuyến âm thanh (Audio Routing)',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      items: AudioRouteType.values
                          .map((r) => DropdownMenuItem(value: r, child: Text(r.label)))
                          .toList(),
                      onChanged: (route) {
                        if (route != null) {
                          controller.setAudioRoute(route);
                        }
                      },
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    SwitchListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Bật Hardware AEC (Android / iOS OS)'),
                      subtitle: const Text('Tắt để nghe rõ tiếng vọng khi bật loa ngoài'),
                      value: st.enableHardwareAec,
                      onChanged: controller.setEnableHardwareAec,
                    ),
                    SwitchListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Bật lọc ồn phần cứng (Noise Suppressor)'),
                      value: st.enableNoiseSuppressor,
                      onChanged: controller.setEnableNoiseSuppressor,
                    ),
                    const SizedBox(height: AppSpacing.md),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(
                          backgroundColor: st.isLiveRunning
                              ? AppColors.stateDanger
                              : AppColors.brandTeal,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                        onPressed: controller.toggleLiveLoopback,
                        icon: Icon(st.isLiveRunning ? Icons.stop : Icons.mic),
                        label: Text(
                          st.isLiveRunning
                              ? 'Dừng Thu-Phát Live'
                              : 'Bắt Đầu Thu-Phát Live (${st.enableHardwareAec ? "Có AEC" : "Tắt AEC"})',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}
