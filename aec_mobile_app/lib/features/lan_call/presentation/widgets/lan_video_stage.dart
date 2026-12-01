import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';

/// Khung hiển thị Video 2 chiều (Desktop toàn khung + PiP Camera điện thoại + huy hiệu AEC).
class LanVideoStage extends StatelessWidget {
  const LanVideoStage({super.key, required this.state});

  final LanCallState state;

  @override
  Widget build(BuildContext context) {
    final s = state;
    final aecOn = s.aecMode.isEnabled;
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.lg),
      child: Container(
        height: 270,
        color: const Color(0xFF0F172A),
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (s.remoteVideoFrame != null && s.peerTelemetry.videoEnabled)
              Image.memory(
                s.remoteVideoFrame!,
                fit: BoxFit.cover,
                gaplessPlayback: true,
              )
            else
              Center(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.lg),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        s.isConnected
                            ? (s.peerTelemetry.videoEnabled
                                  ? Icons.videocam_outlined
                                  : Icons.videocam_off_outlined)
                            : (s.isCloudRelayMode
                                  ? Icons.cloud_outlined
                                  : Icons.wifi_tethering),
                        color: const Color(0xFF94A3B8),
                        size: 42,
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      Text(
                        s.isConnected
                            ? (s.peerTelemetry.videoEnabled
                                  ? 'Đã kết nối âm thanh 2 chiều\n(Đang chờ khung hình từ Webcam Desktop)'
                                  : 'Camera Desktop đang TẮT\n(Âm thanh 2 chiều và AEC vẫn đang hoạt động)')
                            : (s.isCloudRelayMode
                                  ? 'Gọi Video & Thoại qua Cloud Relay (Khác mạng)\n4G/5G ↔ Wi-Fi · Mã phòng #${s.roomId.isEmpty ? "DGT501" : s.roomId}'
                                  : 'Gọi Video & Thoại qua Wi-Fi LAN nội bộ\nDesktop Python ↔ Mobile Android/iOS'),
                        textAlign: TextAlign.center,
                        style: const TextStyle(
                          color: Color(0xFFCBD5E1),
                          fontSize: 13,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            Positioned(
              top: 10,
              left: 10,
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 5,
                ),
                decoration: BoxDecoration(
                  color:
                      (aecOn ? AppColors.stateSuccess : AppColors.stateDanger)
                          .withValues(alpha: 0.90),
                  borderRadius: BorderRadius.circular(AppRadius.pill),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      aecOn ? Icons.verified_user : Icons.warning_amber_rounded,
                      color: Colors.white,
                      size: 14,
                    ),
                    const SizedBox(width: 5),
                    Text(
                      aecOn ? 'Mobile AEC: BẬT' : 'Mobile AEC: TẮT (Echo)',
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ),
            ),
            if (s.isConnected)
              Positioned(
                bottom: 10,
                left: 10,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.65),
                    borderRadius: BorderRadius.circular(AppRadius.sm),
                  ),
                  child: Text(
                    'Desktop AEC: ${s.peerTelemetry.aecEnabled ? "BẬT" : "TẮT"} · '
                    'ERLE ${s.peerTelemetry.erleDb >= 0 ? "+" : ""}${s.peerTelemetry.erleDb.toStringAsFixed(1)} dB',
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
            Positioned(
              right: 10,
              bottom: 10,
              child: Container(
                width: 92,
                height: 122,
                decoration: BoxDecoration(
                  color: const Color(0xFF1E293B),
                  borderRadius: BorderRadius.circular(AppRadius.md),
                  border: Border.all(
                    color: Colors.white.withValues(alpha: 0.55),
                    width: 1.5,
                  ),
                ),
                clipBehavior: Clip.antiAlias,
                child: s.localVideoFrame != null && s.videoEnabled
                    ? Image.memory(
                        s.localVideoFrame!,
                        fit: BoxFit.cover,
                        gaplessPlayback: true,
                      )
                    : Center(
                        child: Icon(
                          s.videoEnabled
                              ? Icons.photo_camera_front
                              : Icons.videocam_off,
                          color: const Color(0xFF94A3B8),
                          size: 24,
                        ),
                      ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
