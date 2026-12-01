import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_controller.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/dsp_controls_card.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/python_backend_card.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/waveform_panel.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';
import 'package:aec_mobile_app/shared/widgets/metric_card.dart';

/// Màn hình Feature 1: Phòng thí nghiệm DSP & Khử tiếng vang (Thin UI Client ↔ Python DSP Backend).
///
/// Thứ tự tối ưu cho thao tác 1 tay:
/// 1. Thẻ Kết nối Tầng Python DSP Backend (Quét LAN tự động / IP:Port / Chế độ chạy).
/// 2. Thanh Cấu hình Thuật toán DSP (thu gọn mặc định 1 dòng, bấm để mở/ẩn).
/// 3. Studio Thu Micro thật & Trình phát đối chiếu (có độ dài & thanh tua).
/// 4. 4 Chỉ số KPI đánh giá (ERLE, Độ trễ, DTD, Thời gian DSP) & Đồ thị sóng âm.
class AecStudioScreen extends StatelessWidget {
  const AecStudioScreen({super.key, required this.controller});

  final AecStudioController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final st = controller.state;
        final res = st.result;

        return ListView(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.md,
            AppSpacing.md,
            AppSpacing.md,
            AppSpacing.xl,
          ),
          children: [
            // 1. Thẻ Kết nối tầng xử lý Python DSP Backend (Cloud / LAN)
            PythonBackendCard(
              host: st.pythonHost,
              port: st.pythonPort,
              backendStatus: st.pythonBackendStatus,
              discoveredBackends: st.discoveredBackends,
              isScanning: st.isScanningBackend,
              isConnecting: st.isConnectingBackend,
              onScanPressed: () =>
                  controller.scanPythonBackends(autoConnectFirst: true),
              onConnectPressed: (host, port) => controller.connectPythonBackend(
                host: host,
                port: port,
                runAfterConnect: true,
              ),
            ),
            const SizedBox(height: AppSpacing.sm),

            if (st.errorMessage != null) ...[
              AppErrorBanner(message: st.errorMessage!),
              const SizedBox(height: AppSpacing.sm),
            ],

            // 2. Thanh Cấu hình Thuật toán Neural-Hybrid AEC (thu gọn / mở rộng)
            DspConfigAccordion(
              config: st.config,
              backendStatus: st.pythonBackendStatus,
              isBusy: st.isBusy,
              isRecordingLive: st.isRecordingLive,
              onConfigChanged: controller.updateConfig,
              onRunPressed: controller.runDspProcessing,
            ),
            const SizedBox(height: AppSpacing.sm),

            // 3. Studio Thu Micro thật & Trình phát đối chiếu Trước/Sau AEC
            StudioRecorderPlayerCard(
              inputSource: st.inputSource,
              isBusy: st.isBusy,
              isRecordingLive: st.isRecordingLive,
              recordingSeconds: st.recordingSeconds,
              liveMicDb: st.liveMicDb,
              totalDurationSec: st.totalDurationSec,
              playbackPositionSec: st.playbackPositionSec,
              playingTrack: st.playingTrack,
              onToggleLiveMicPressed: controller.toggleRealMicRecording,
              onUseDemoPressed: controller.loadDemoSignals,
              onPlaySignal: controller.playSignal,
              onSeekPlayback: controller.seekPlayback,
              onStopPlayback: controller.stopPlayback,
            ),
            const SizedBox(height: AppSpacing.sm),

            // 4. Chỉ số đo lường & Đồ thị sóng âm
            if (res != null) ...[
              _buildPostFilterPill(res),
              const SizedBox(height: AppSpacing.sm),
              _buildMetricsGrid(res, st.config.sampleRate),
              const SizedBox(height: AppSpacing.sm),
              WaveformPanel(
                result: res,
                sampleRate: st.config.sampleRate,
                updatedAt: st.lastUpdatedAt,
              ),
            ],
          ],
        );
      },
    );
  }

  Widget _buildPostFilterPill(AecResult res) {
    final isPython = res.executionOrigin.startsWith('Python DSP');
    final isNeural = res.postFilterBackend.startsWith('Neural TFLite');
    final isNpu = res.postFilterBackend.contains('NPU');
    final color = isPython
        ? AppColors.brandTeal
        : (isNpu
              ? AppColors.brandTeal
              : (isNeural ? AppColors.brandBlue : AppColors.brandPrimary));
    final msNote = res.postFilterMs > 0
        ? ' (${res.postFilterMs.toStringAsFixed(1)} ms)'
        : '';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Row(
        children: [
          Icon(
            isPython
                ? Icons.dns_rounded
                : (isNpu ? Icons.memory_rounded : Icons.hub_outlined),
            size: 16,
            color: color,
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              '${res.executionOrigin} · ${res.postFilterBackend}$msNote',
              style: TextStyle(
                fontSize: 11.5,
                fontWeight: FontWeight.w700,
                color: color,
              ),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildMetricsGrid(AecResult res, int sampleRate) {
    final delayMs = (1000.0 * res.delaySamples / sampleRate).toStringAsFixed(1);
    final sign = res.erleDb >= 0 ? '+' : '';
    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      crossAxisSpacing: 8,
      mainAxisSpacing: 8,
      childAspectRatio: 2.35,
      children: [
        MetricCard(
          title: 'ERLE (giảm vang)',
          value: '$sign${res.erleDb.toStringAsFixed(2)} dB',
          accentColor: res.erleDb >= 6.0
              ? AppColors.brandTeal
              : AppColors.stateDanger,
          icon: Icons.trending_up,
        ),
        MetricCard(
          title: 'Độ trễ ước lượng',
          value: '${res.delaySamples} mẫu ($delayMs ms)',
          accentColor: AppColors.brandBlue,
          icon: Icons.timer_outlined,
        ),
        MetricCard(
          title: 'Khung nói đè (DTD)',
          value: '${res.dtdRatioPct.toStringAsFixed(1)} %',
          accentColor: AppColors.brandAmber,
          icon: Icons.record_voice_over_outlined,
        ),
        MetricCard(
          title: 'Thời gian chạy DSP',
          value: '${res.elapsedMs.toStringAsFixed(1)} ms',
          accentColor: AppColors.brandAccent,
          icon: Icons.speed,
        ),
      ],
    );
  }
}
