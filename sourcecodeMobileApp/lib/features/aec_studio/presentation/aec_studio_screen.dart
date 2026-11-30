import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_controller.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/dsp_controls_card.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/waveform_panel.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';
import 'package:aec_mobile_app/shared/widgets/metric_card.dart';

/// Màn hình Feature 1: Phòng thí nghiệm DSP & Khử tiếng vang (Bố cục Pro Audio gọn gàng).
///
/// Thứ tự tối ưu cho thao tác 1 tay:
/// 1. Thanh Cấu hình Thuật toán DSP (thu gọn mặc định 1 dòng, bấm để mở/ẩn).
/// 2. Studio Thu Micro thật & Trình phát đối chiếu (có độ dài & thanh tua).
/// 3. 4 Chỉ số KPI đánh giá (ERLE, Độ trễ, DTD, Thời gian DSP).
/// 4. Đồ thị so sánh sóng âm Loa x(n) và Micro d(n) vs Sau AEC e(n).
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
          padding: const EdgeInsets.fromLTRB(AppSpacing.md, AppSpacing.md, AppSpacing.md, AppSpacing.xl),
          children: [
            if (st.errorMessage != null) ...[
              AppErrorBanner(message: st.errorMessage!),
              const SizedBox(height: AppSpacing.sm),
            ],

            // 1. Thanh Cấu hình Thuật toán DSP (thu gọn / mở rộng ngay trên đầu)
            DspConfigAccordion(
              config: st.config,
              isBusy: st.isBusy,
              isRecordingLive: st.isRecordingLive,
              onConfigChanged: controller.updateConfig,
              onRunPressed: controller.runDspProcessing,
            ),
            const SizedBox(height: AppSpacing.sm),

            // 2. Studio Thu Micro thật & Trình phát đối chiếu Trước/Sau AEC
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

            // 3. Chỉ số đo lường & Đồ thị sóng âm
            if (res != null) ...[
              _buildMetricsGrid(res, st.config.sampleRate),
              const SizedBox(height: AppSpacing.sm),
              WaveformPanel(result: res),
            ],
          ],
        );
      },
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
          accentColor: res.erleDb >= 6.0 ? AppColors.brandTeal : AppColors.stateDanger,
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
