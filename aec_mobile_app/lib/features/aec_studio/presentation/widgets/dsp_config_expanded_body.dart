import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Thân bảng mở rộng tinh chỉnh tham số cho `DspConfigAccordion`.
class DspConfigExpandedBody extends StatelessWidget {
  const DspConfigExpandedBody({
    super.key,
    required this.config,
    required this.backendStatus,
    required this.disabled,
    required this.onConfigChanged,
    required this.onRunPressed,
  });

  final AecConfig config;
  final PythonBackendStatus backendStatus;
  final bool disabled;
  final void Function(AecConfig nextConfig, {bool autoRun}) onConfigChanged;
  final VoidCallback onRunPressed;

  @override
  Widget build(BuildContext context) {
    final cfg = config;
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 0, 14, 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Divider(height: 12),
          const SizedBox(height: 4),
          Row(
            children: [
              const Text(
                'Thuật toán:',
                style: TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textSecondary,
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: SegmentedButton<AecEngineType>(
                  showSelectedIcon: false,
                  style: ButtonStyle(
                    visualDensity: VisualDensity.compact,
                    textStyle: WidgetStateProperty.all(
                      const TextStyle(fontSize: 12, fontWeight: FontWeight.w700),
                    ),
                  ),
                  segments: const [
                    ButtonSegment(
                      value: AecEngineType.pbfdaf,
                      label: Text('PBFDAF (FFT)'),
                    ),
                    ButtonSegment(value: AecEngineType.nlms, label: Text('NLMS')),
                  ],
                  selected: {
                    cfg.engine == AecEngineType.nlms
                        ? AecEngineType.nlms
                        : AecEngineType.pbfdaf,
                  },
                  onSelectionChanged: disabled
                      ? null
                      : (set) => onConfigChanged(
                          cfg.copyWith(engine: set.first),
                          autoRun: true,
                        ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              const Text(
                'Bước học (μ):',
                style: TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textSecondary,
                ),
              ),
              Expanded(
                child: SliderTheme(
                  data: SliderTheme.of(context).copyWith(
                    trackHeight: 4,
                    thumbShape: const RoundSliderThumbShape(
                      enabledThumbRadius: 7,
                    ),
                  ),
                  child: Slider(
                    value: cfg.stepSize.clamp(0.05, 0.80),
                    min: 0.05,
                    max: 0.80,
                    divisions: 15,
                    label: cfg.stepSize.toStringAsFixed(2),
                    onChanged: disabled
                        ? null
                        : (v) => onConfigChanged(cfg.copyWith(stepSize: v)),
                    onChangeEnd: disabled
                        ? null
                        : (v) => onConfigChanged(
                            cfg.copyWith(stepSize: v),
                            autoRun: true,
                          ),
                  ),
                ),
              ),
              SizedBox(
                width: 36,
                child: Text(
                  cfg.stepSize.toStringAsFixed(2),
                  textAlign: TextAlign.right,
                  style: const TextStyle(
                    fontWeight: FontWeight.w800,
                    fontSize: 12.5,
                  ),
                ),
              ),
            ],
          ),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              _moduleChip(
                label: 'Khử vang AEC',
                selected: cfg.enableAec,
                color: AppColors.brandTeal,
                onSelected: (v) =>
                    onConfigChanged(cfg.copyWith(enableAec: v), autoRun: true),
              ),
              _moduleChip(
                label: 'High-pass 85Hz',
                selected: cfg.enableHighPass,
                color: AppColors.brandAccent,
                onSelected: (v) => onConfigChanged(
                  cfg.copyWith(enableHighPass: v),
                  autoRun: true,
                ),
              ),
              _moduleChip(
                label: 'Căn trễ FFT',
                selected: cfg.enableDelayAlign,
                color: AppColors.brandBlue,
                onSelected: (v) => onConfigChanged(
                  cfg.copyWith(enableDelayAlign: v),
                  autoRun: true,
                ),
              ),
              _moduleChip(
                label: 'Geigel DTD',
                selected: cfg.enableDtd,
                color: AppColors.brandAmber,
                onSelected: (v) =>
                    onConfigChanged(cfg.copyWith(enableDtd: v), autoRun: true),
              ),
            ],
          ),
          const SizedBox(height: 10),
          const Text(
            'Tầng 2 · Hậu lọc vang dư:',
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: AppColors.textSecondary,
            ),
          ),
          const SizedBox(height: 6),
          SizedBox(
            width: double.infinity,
            child: SegmentedButton<PostFilterMode>(
              showSelectedIcon: false,
              style: ButtonStyle(
                visualDensity: VisualDensity.compact,
                textStyle: WidgetStateProperty.all(
                  const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700),
                ),
              ),
              segments: const [
                ButtonSegment(
                  value: PostFilterMode.neuralTflite,
                  label: Text('Neural TFLite'),
                ),
                ButtonSegment(
                  value: PostFilterMode.wienerStft,
                  label: Text('Wiener STFT'),
                ),
                ButtonSegment(value: PostFilterMode.off, label: Text('Tắt')),
              ],
              selected: {cfg.postFilterMode},
              onSelectionChanged: disabled
                  ? null
                  : (set) => onConfigChanged(
                      cfg.copyWith(postFilterMode: set.first),
                      autoRun: true,
                    ),
            ),
          ),
          if (cfg.postFilterMode == PostFilterMode.neuralTflite) ...[
            const SizedBox(height: 8),
            _buildNeuralRuntimeBadge(backendStatus),
          ],
          const SizedBox(height: 10),
          SizedBox(
            width: double.infinity,
            child: FilledButton.tonalIcon(
              onPressed: disabled ? null : onRunPressed,
              icon: const Icon(Icons.refresh_rounded, size: 17),
              label: const Text(
                'Áp dụng & Chạy lại Neural-Hybrid AEC',
                style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildNeuralRuntimeBadge(PythonBackendStatus status) {
    final ready = status.connected && status.neuralReady;
    final color = ready ? AppColors.brandTeal : AppColors.brandAmber;
    final kbStr = status.neuralModelBytes > 0
        ? ' · ${(status.neuralModelBytes / 1024.0).toStringAsFixed(0)} KB'
        : '';
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: color.withValues(alpha: 0.28)),
      ),
      child: Row(
        children: [
          Icon(
            ready ? Icons.dns_rounded : Icons.cloud_off_rounded,
            size: 15,
            color: color,
          ),
          const SizedBox(width: 7),
          Expanded(
            child: Text(
              'Python Server Runtime: ${status.neuralBackend}$kbStr',
              style: TextStyle(
                fontSize: 11.5,
                fontWeight: FontWeight.w700,
                color: color,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _moduleChip({
    required String label,
    required bool selected,
    required Color color,
    required ValueChanged<bool> onSelected,
  }) {
    return FilterChip(
      label: Text(
        label,
        style: TextStyle(
          fontSize: 11.5,
          fontWeight: FontWeight.w600,
          color: selected ? Colors.white : AppColors.textSecondary,
        ),
      ),
      selected: selected,
      showCheckmark: false,
      visualDensity: VisualDensity.compact,
      selectedColor: color,
      backgroundColor: AppColors.surfaceSoft,
      side: BorderSide(color: selected ? color : AppColors.border),
      onSelected: disabled ? null : onSelected,
    );
  }
}
