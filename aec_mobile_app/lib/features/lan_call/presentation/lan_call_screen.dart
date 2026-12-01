import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';
import 'package:aec_mobile_app/shared/widgets/status_badge.dart';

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

  double _dbToProgress(double db) {
    return ((db + 60.0) / 60.0).clamp(0.0, 1.0);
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

            // 1. Khung Video 2 chiều (Desktop lớn + Mobile PiP)
            _buildVideoStage(s),
            const SizedBox(height: AppSpacing.md),

            // 2. Công tắc Bật/Tắt AEC nóng cỡ lớn + Nút Loa ngoài / Camera / Mute
            _buildLiveControlsCard(s),
            const SizedBox(height: AppSpacing.md),

            // 3. Thẻ đo mức âm thanh & Telemetry đầu Desktop
            _buildTelemetryCard(s),
            const SizedBox(height: AppSpacing.md),

            // 4. Kết nối phòng gọi mạng LAN (Tự quét UDP + Nhập IP thủ công)
            _buildConnectionCard(s),
          ],
        );
      },
    );
  }

  Widget _buildVideoStage(LanCallState s) {
    final aecOn = s.aecMode.isEnabled;
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.lg),
      child: Container(
        height: 270,
        color: const Color(0xFF0F172A),
        child: Stack(
          fit: StackFit.expand,
          children: [
            // Video nhận từ Desktop Python
            if (s.remoteVideoFrame != null)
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
                            ? Icons.videocam_outlined
                            : Icons.wifi_tethering,
                        color: const Color(0xFF94A3B8),
                        size: 42,
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      Text(
                        s.isConnected
                            ? 'Đã kết nối âm thanh 2 chiều\n(Đang chờ khung hình từ Webcam Desktop)'
                            : 'Gọi Video & Thoại qua Wi-Fi LAN\nDesktop Python ↔ Mobile Android/iOS',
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

            // Badge trạng thái AEC trên góc trái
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

            // Badge trạng thái AEC đầu Desktop góc dưới trái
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

            // Khung PiP Camera trước của điện thoại (góc phải dưới)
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

  Widget _buildLiveControlsCard(LanCallState s) {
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
                  label: s.isConnected ? 'ĐANG GỌI LAN' : 'CHỜ KẾT NỐI',
                  color: s.isConnected
                      ? AppColors.stateSuccess
                      : AppColors.textMuted,
                  icon: s.isConnected ? Icons.call : Icons.call_end,
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),

            // Công tắc lớn đổi màu Xanh / Đỏ để bấm thử ngay trước Hội đồng
            FilledButton.icon(
              style: FilledButton.styleFrom(
                backgroundColor: aecOn
                    ? AppColors.stateSuccess
                    : AppColors.stateDanger,
                padding: const EdgeInsets.symmetric(vertical: 14),
              ),
              onPressed: () => widget.controller.setAecEnabled(!aecOn),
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

            // 3 nút điều khiển nhanh: Loa ngoài, Camera, Micro
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () =>
                        widget.controller.setSpeakerphone(!s.speakerphone),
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
                    onPressed: () =>
                        widget.controller.setVideoEnabled(!s.videoEnabled),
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
                    onPressed: () => widget.controller.setMicMuted(!s.micMuted),
                    icon: Icon(
                      s.micMuted ? Icons.mic_off : Icons.mic,
                      size: 18,
                    ),
                    label: Text(
                      s.micMuted ? 'Đã tắt' : 'Mic MỞ',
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

  Widget _buildTelemetryCard(LanCallState s) {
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
              'Loa nhận từ Desktop',
              s.remoteAudioDb,
              AppColors.waveFar,
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              'Đầu Desktop: ${s.isConnected ? (s.peerTelemetry.platform.isEmpty ? "Desktop Python" : s.peerTelemetry.platform) : "Chưa kết nối"} '
              '· AEC: ${s.isConnected ? (s.peerTelemetry.aecEnabled ? "BẬT" : "TẮT") : "—"} '
              '· ERLE: ${s.isConnected ? "${s.peerTelemetry.erleDb.toStringAsFixed(1)} dB" : "—"}',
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
