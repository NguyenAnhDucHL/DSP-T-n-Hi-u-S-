import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_controller.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/dsp_controls_card.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/waveform_panel.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';
import 'package:aec_mobile_app/shared/widgets/metric_card.dart';

/// Màn hình Feature 1: Phòng thí nghiệm DSP & Khử tiếng vang (`features/aec_studio/presentation/`).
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
          padding: const EdgeInsets.all(AppSpacing.lg),
          children: [
            _buildStatusBanner(st.statusMessage),
            if (st.errorMessage != null) ...[
              const SizedBox(height: AppSpacing.md),
              AppErrorBanner(message: st.errorMessage!),
            ],
            const SizedBox(height: AppSpacing.md),
            if (res != null) ...[
              _buildMetricsGrid(res, st.config.sampleRate),
              const SizedBox(height: AppSpacing.md),
              WaveformPanel(result: res),
              const SizedBox(height: AppSpacing.md),
            ],
            DspControlsCard(
              config: st.config,
              isBusy: st.isBusy,
              onConfigChanged: controller.updateConfig,
              onRunPressed: controller.runDspProcessing,
            ),
            const SizedBox(height: AppSpacing.xl),
          ],
        );
      },
    );
  }

  Widget _buildStatusBanner(String message) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: 10),
      decoration: BoxDecoration(
        color: AppColors.surfaceHighlight,
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.borderAccent),
      ),
      child: Row(
        children: [
          const Icon(Icons.graphic_eq, size: 18, color: AppColors.brandAccent),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: const TextStyle(
                fontSize: 12.5,
                color: AppColors.brandPrimary,
                fontWeight: FontWeight.w600,
              ),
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
      crossAxisSpacing: 10,
      mainAxisSpacing: 10,
      childAspectRatio: 2.15,
      children: [
        MetricCard(
          title: 'ERLE (giảm vang)',
          value: '$sign${res.erleDb.toStringAsFixed(2)} dB',
          accentColor: AppColors.brandTeal,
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
