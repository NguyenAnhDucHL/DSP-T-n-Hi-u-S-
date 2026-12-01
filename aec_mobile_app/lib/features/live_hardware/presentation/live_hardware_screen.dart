import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_controller.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_state.dart';
import 'package:aec_mobile_app/features/live_hardware/presentation/widgets/ws_cloud_stream_card.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';
import 'package:aec_mobile_app/shared/widgets/status_badge.dart';

/// Màn hình Feature 2: Thu-phát Live Hardware AEC (Android AcousticEchoCanceler / iOS VoiceProcessingIO)
/// kèm đồ thị sóng âm Micro nhảy trực tiếp theo giọng nói thời gian thực.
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
            _buildLiveWaveformCard(st),
            const SizedBox(height: AppSpacing.md),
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
            const SizedBox(height: AppSpacing.md),
            WsCloudStreamCard(
              state: st,
              onTogglePressed: controller.toggleWsCloudStreaming,
            ),
          ],
        );
      },
    );
  }

  Widget _buildLiveWaveformCard(LiveHardwareState st) {
    final levelProgress = ((st.liveRmsDb + 60.0) / 60.0).clamp(0.0, 1.0);
    final waveColor = st.enableHardwareAec ? AppColors.waveClean : AppColors.stateDanger;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Sóng âm Micro trực tiếp (Real-Time)',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5),
                  ),
                ),
                Text(
                  st.isLiveRunning ? '${st.liveRmsDb.toStringAsFixed(1)} dBFS' : 'Đang tắt',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 12.5,
                    color: st.isLiveRunning ? waveColor : AppColors.textMuted,
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            Container(
              height: 92,
              width: double.infinity,
              decoration: BoxDecoration(
                color: const Color(0xFF0F172A),
                borderRadius: BorderRadius.circular(AppRadius.md),
              ),
              child: CustomPaint(
                painter: _LiveMicWaveformPainter(
                  samples: st.liveWaveform,
                  color: st.isLiveRunning ? waveColor : const Color(0xFF475569),
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            ClipRRect(
              borderRadius: BorderRadius.circular(4),
              child: LinearProgressIndicator(
                value: st.isLiveRunning ? levelProgress : 0.0,
                minHeight: 8,
                backgroundColor: AppColors.canvas,
                valueColor: AlwaysStoppedAnimation<Color>(waveColor),
              ),
            ),
            const SizedBox(height: 6),
            Text(
              st.isLiveRunning
                  ? 'Hãy nói trực tiếp vào điện thoại để quan sát sóng âm nhảy theo giọng nói.'
                  : 'Bấm "Bắt Đầu Thu-Phát Live" bên dưới để mở Micro và xem sóng âm thực tế.',
              style: const TextStyle(fontSize: 11.5, color: AppColors.textSecondary),
            ),
          ],
        ),
      ),
    );
  }
}

class _LiveMicWaveformPainter extends CustomPainter {
  const _LiveMicWaveformPainter({required this.samples, required this.color});

  final List<double> samples;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final midY = size.height / 2;
    final axisPaint = Paint()
      ..color = const Color(0xFF334155)
      ..strokeWidth = 1.0;
    canvas.drawLine(Offset(0, midY), Offset(size.width, midY), axisPaint);

    if (samples.isEmpty) return;

    final barPaint = Paint()
      ..color = color
      ..strokeWidth = 2.0
      ..strokeCap = StrokeCap.round;

    final stepX = size.width / samples.length;
    for (var i = 0; i < samples.length; i++) {
      final x = i * stepX + stepX / 2;
      final amp = (samples[i].abs() * 1.6).clamp(0.0, 1.0) * (size.height * 0.44);
      final h = amp < 1.5 ? 1.5 : amp;
      canvas.drawLine(Offset(x, midY - h), Offset(x, midY + h), barPaint);
    }
  }

  @override
  bool shouldRepaint(covariant _LiveMicWaveformPainter oldDelegate) {
    return oldDelegate.samples != samples || oldDelegate.color != color;
  }
}
