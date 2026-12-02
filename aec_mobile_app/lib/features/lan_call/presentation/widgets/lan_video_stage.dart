import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';

/// Khung hiển thị Video 2 chiều / Phòng họp nhiều người (1 đối phương toàn khung hoặc lưới nhiều ô).
class LanVideoStage extends StatelessWidget {
  const LanVideoStage({super.key, required this.state});

  final LanCallState state;

  @override
  Widget build(BuildContext context) {
    final s = state;
    final aecOn = s.aecMode.isEnabled;
    final peers = s.remotePeers.values.toList(growable: false);
    final isMultiGrid = s.isConnected && peers.length >= 2;
    final stageHeight = isMultiGrid ? (peers.length > 2 ? 330.0 : 270.0) : 270.0;

    return ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.lg),
      child: Container(
        height: stageHeight,
        color: const Color(0xFF0F172A),
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (isMultiGrid)
              _buildMultiPeerGrid(peers)
            else if (s.remoteVideoFrame != null && s.peerTelemetry.videoEnabled)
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
                        s.isWaitingForPeers
                            ? Icons.meeting_room_outlined
                            : (s.isConnected
                                  ? (s.peerTelemetry.videoEnabled
                                        ? Icons.videocam_outlined
                                        : Icons.videocam_off_outlined)
                                  : (s.isCloudRelayMode
                                        ? Icons.cloud_outlined
                                        : Icons.wifi_tethering)),
                        color: const Color(0xFF94A3B8),
                        size: 42,
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      Text(
                        s.isWaitingForPeers
                            ? 'Phòng Cloud #${s.roomId} đã tạo (1/8 máy)\nĐang chờ Windows, Mac hoặc điện thoại khác bấm "Vào phòng Cloud"...'
                            : (s.isConnected
                                  ? (s.peerTelemetry.videoEnabled
                                        ? 'Đã kết nối âm thanh 2 chiều\n(Đang chờ khung hình từ đối phương)'
                                        : 'Camera đối phương đang TẮT\n(Âm thanh 2 chiều và AEC vẫn đang hoạt động)')
                                  : (s.isCloudRelayMode
                                        ? 'Phòng họp Cloud Relay (Khác mạng) · tối đa 8 máy\n4G/5G ↔ Wi-Fi · Mã phòng #${s.roomId.isEmpty ? "DGT501" : s.roomId}'
                                        : 'Gọi Video & Thoại qua Wi-Fi LAN nội bộ\nDesktop Python ↔ Mobile Android/iOS')),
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
            if (isMultiGrid || s.isWaitingForPeers)
              Positioned(
                top: 10,
                right: 10,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.72),
                    borderRadius: BorderRadius.circular(AppRadius.pill),
                  ),
                  child: Text(
                    s.isWaitingForPeers
                        ? '1/8 máy · Đang chờ'
                        : '${s.totalParticipants} máy trong phòng',
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ),
            if (s.isConnected && !isMultiGrid && !s.isWaitingForPeers)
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
                    'Đối phương AEC: ${s.peerTelemetry.aecEnabled ? "BẬT" : "TẮT"} · '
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
                width: isMultiGrid ? 72 : 92,
                height: isMultiGrid ? 96 : 122,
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
                          size: 22,
                        ),
                      ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildMultiPeerGrid(List<RemotePeerParticipant> peers) {
    final rowCount = (peers.length / 2).ceil();
    return Padding(
      padding: const EdgeInsets.fromLTRB(6, 40, 6, 6),
      child: Column(
        children: List<Widget>.generate(rowCount, (rowIdx) {
          final start = rowIdx * 2;
          final end = (start + 2 > peers.length) ? peers.length : start + 2;
          final rowPeers = peers.sublist(start, end);
          return Expanded(
            child: Padding(
              padding: EdgeInsets.only(top: rowIdx == 0 ? 0 : 6),
              child: Row(
                children: [
                  for (var i = 0; i < rowPeers.length; i++) ...[
                    if (i > 0) const SizedBox(width: 6),
                    Expanded(child: _buildPeerTile(rowPeers[i])),
                  ],
                ],
              ),
            ),
          );
        }),
      ),
    );
  }

  Widget _buildPeerTile(RemotePeerParticipant peer) {
    final hasVideo = peer.videoFrame != null && peer.telemetry.videoEnabled;
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.md),
      child: Container(
        color: const Color(0xFF1E293B),
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (hasVideo)
              Image.memory(
                peer.videoFrame!,
                fit: BoxFit.cover,
                gaplessPlayback: true,
              )
            else
              Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      peer.telemetry.videoEnabled
                          ? Icons.videocam_outlined
                          : Icons.videocam_off_outlined,
                      color: const Color(0xFF94A3B8),
                      size: 26,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      peer.telemetry.videoEnabled
                          ? 'Đang chờ video...'
                          : 'Cam đang TẮT',
                      style: const TextStyle(
                        color: Color(0xFFCBD5E1),
                        fontSize: 11,
                      ),
                    ),
                  ],
                ),
              ),
            Positioned(
              left: 6,
              right: 6,
              bottom: 6,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
                decoration: BoxDecoration(
                  color: Colors.black.withValues(alpha: 0.68),
                  borderRadius: BorderRadius.circular(AppRadius.sm),
                ),
                child: Text(
                  '${peer.displayName} · AEC ${peer.telemetry.aecEnabled ? "BẬT" : "TẮT"}',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 10,
                    fontWeight: FontWeight.w600,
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
