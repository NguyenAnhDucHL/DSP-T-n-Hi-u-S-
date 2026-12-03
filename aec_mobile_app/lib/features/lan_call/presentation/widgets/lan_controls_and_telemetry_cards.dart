import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/shared/widgets/status_badge.dart';

/// Thẻ điều khiển nóng AEC / Loa ngoài / Camera / Mute trong phiên gọi LAN.
class LanLiveControlsCard extends StatelessWidget {
  const LanLiveControlsCard({
    super.key,
    required this.state,
    required this.controller,
  });

  final LanCallState state;
  final LanCallController controller;

  @override
  Widget build(BuildContext context) {
    final s = state;
    final aecOn = s.aecMode.isEnabled;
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
                    'Điều khiển AEC nóng trong cuộc gọi',
                    style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                  ),
                ),
                StatusBadge(
                  label: s.isWaitingForPeers
                      ? 'CHỜ THÀNH VIÊN (1/8)'
                      : (s.isConnected
                            ? (s.isCloudRelayMode
                                  ? (s.remotePeers.length >= 2
                                        ? 'PHÒNG · ${s.totalParticipants} MÁY'
                                        : 'ĐANG GỌI CLOUD')
                                  : 'ĐANG GỌI LAN')
                            : 'CHỜ KẾT NỐI'),
                  color: s.isWaitingForPeers
                      ? AppColors.brandPrimary
                      : (s.isConnected
                            ? AppColors.stateSuccess
                            : AppColors.textMuted),
                  icon: s.isWaitingForPeers
                      ? Icons.meeting_room
                      : (s.isConnected
                            ? (s.isCloudRelayMode
                                  ? (s.remotePeers.length >= 2
                                        ? Icons.groups
                                        : Icons.cloud_done)
                                  : Icons.call)
                            : Icons.call_end),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: aecOn
                    ? AppColors.stateSuccess
                    : AppColors.stateDanger,
                padding: const EdgeInsets.symmetric(vertical: 14),
              ),
              onPressed: () => controller.setAecEnabled(!aecOn),
              icon: Icon(aecOn ? Icons.hearing : Icons.volume_up),
              label: Text(
                aecOn
                    ? 'AEC MOBILE ĐANG BẬT · CHẠM ĐỂ TẮT (NGHE VỌNG)'
                    : 'AEC MOBILE ĐANG TẮT · CHẠM ĐỂ BẬT KHỬ VỌNG',
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () =>
                        controller.setSpeakerphone(!s.speakerphone),
                    icon: Icon(
                      s.speakerphone ? Icons.volume_up : Icons.phone_in_talk,
                      size: 18,
                    ),
                    label: Text(
                      s.speakerphone ? 'Loa ngoài' : 'Loa trong',
                      style: const TextStyle(fontSize: 12),
                    ),
                  ),
                ),
                const SizedBox(width: AppSpacing.xs),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () => controller.setMicMuted(!s.micMuted),
                    icon: Icon(
                      s.micMuted ? Icons.mic_off : Icons.mic,
                      size: 18,
                    ),
                    label: Text(
                      s.micMuted ? 'Đã tắt Mic' : 'Mic MỞ',
                      style: const TextStyle(fontSize: 12),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.xs),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () =>
                        controller.setVideoEnabled(!s.videoEnabled),
                    icon: Icon(
                      s.videoEnabled ? Icons.videocam : Icons.videocam_off,
                      size: 18,
                    ),
                    label: Text(
                      s.videoEnabled ? 'Cam BẬT' : 'Cam TẮT',
                      style: const TextStyle(fontSize: 12),
                    ),
                  ),
                ),
                const SizedBox(width: AppSpacing.xs),
                Expanded(
                  child: OutlinedButton.icon(
                    key: const ValueKey<String>('call_camera_facing_toggle'),
                    onPressed: s.videoEnabled
                        ? controller.toggleCameraFacing
                        : null,
                    icon: const Icon(Icons.cameraswitch_rounded, size: 18),
                    label: Text(
                      s.useFrontCamera ? 'Cam trước' : 'Cam sau',
                      style: const TextStyle(fontSize: 12),
                    ),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// Thẻ đo mức tín hiệu Micro/Loa và chỉ số Telemetry 2 đầu thời gian thực.
class LanTelemetryCard extends StatelessWidget {
  const LanTelemetryCard({super.key, required this.state});

  final LanCallState state;

  double _dbToProgress(double db) => ((db + 60.0) / 60.0).clamp(0.0, 1.0);

  @override
  Widget build(BuildContext context) {
    final s = state;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Mức tín hiệu & Trạng thái 2 đầu (Real-Time)',
              style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: AppSpacing.sm),
            _buildLevelRow(
              'Mic Mobile gửi đi',
              s.localMicDb,
              AppColors.waveClean,
            ),
            const SizedBox(height: 6),
            _buildLevelRow(
              'Loa nhận từ phòng gọi',
              s.remoteAudioDb,
              AppColors.waveFar,
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              s.isWaitingForPeers
                  ? 'Phòng Cloud #${s.roomId} đang mở (1/8 máy) — chờ thiết bị khác tham gia...'
                  : (s.isConnected && s.remotePeers.length >= 2
                        ? 'Phòng họp ${s.totalParticipants} thiết bị: '
                              '${s.remotePeers.values.map((p) => p.displayName).join(", ")}'
                        : 'Đối phương: ${s.isConnected ? (s.peerTelemetry.platform.isEmpty ? "Đang kết nối" : s.peerTelemetry.platform) : "Chưa kết nối"} '
                              '· AEC: ${s.isConnected ? (s.peerTelemetry.aecEnabled ? "BẬT" : "TẮT") : "—"} '
                              '· ERLE: ${s.isConnected ? "${s.peerTelemetry.erleDb.toStringAsFixed(1)} dB" : "—"}'),
              style: const TextStyle(
                fontSize: 12,
                color: AppColors.textSecondary,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              'Audio TX/RX: ${s.txAudioFrames}/${s.rxAudioFrames} · '
              'Video TX/RX: ${s.txVideoFrames}/${s.rxVideoFrames}',
              style: const TextStyle(fontSize: 11, color: AppColors.textMuted),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildLevelRow(String label, double db, Color color) {
    return Row(
      children: [
        SizedBox(
          width: 132,
          child: Text(
            label,
            style: const TextStyle(
              fontSize: 12,
              color: AppColors.textSecondary,
            ),
          ),
        ),
        Expanded(
          child: ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: _dbToProgress(db),
              minHeight: 10,
              backgroundColor: AppColors.canvas,
              valueColor: AlwaysStoppedAnimation<Color>(color),
            ),
          ),
        ),
        const SizedBox(width: 8),
        SizedBox(
          width: 48,
          child: Text(
            '${db.toStringAsFixed(0)} dB',
            textAlign: TextAlign.right,
            style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
          ),
        ),
      ],
    );
  }
}
