import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Bảng tùy chỉnh tham số thuật toán DSP (`lib/features/aec_studio/presentation/widgets/`).
class DspControlsCard extends StatelessWidget {
  const DspControlsCard({
    super.key,
    required this.config,
    required this.isBusy,
    required this.onConfigChanged,
    required this.onRunPressed,
  });

  final AecConfig config;
  final bool isBusy;
  final ValueChanged<AecConfig> onConfigChanged;
  final VoidCallback onRunPressed;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Cấu hình Thuật toán DSP (Offline / Demo Simulation)',
              style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5),
            ),
            const SizedBox(height: AppSpacing.md),
            DropdownButtonFormField<AecEngineType>(
              initialValue: config.engine,
              decoration: const InputDecoration(
                labelText: 'Thuật toán lõi',
                border: OutlineInputBorder(),
                isDense: true,
              ),
              items: AecEngineType.values
                  .map((e) => DropdownMenuItem(value: e, child: Text(e.label)))
                  .toList(),
              onChanged: (val) {
                if (val != null) {
                  onConfigChanged(config.copyWith(engine: val));
                }
              },
            ),
            const SizedBox(height: AppSpacing.md),
            Row(
              children: [
                const Text('Bước học (μ):', style: TextStyle(fontWeight: FontWeight.w500)),
                Expanded(
                  child: Slider(
                    value: config.stepSize.clamp(0.05, 0.80),
                    min: 0.05,
                    max: 0.80,
                    divisions: 15,
                    label: config.stepSize.toStringAsFixed(2),
                    onChanged: (v) => onConfigChanged(config.copyWith(stepSize: v)),
                  ),
                ),
                Text(
                  config.stepSize.toStringAsFixed(2),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
              ],
            ),
            SwitchListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: const Text('Bật khử tiếng vang (AEC)'),
              value: config.enableAec,
              onChanged: (v) => onConfigChanged(config.copyWith(enableAec: v)),
            ),
            SwitchListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: const Text('Tiền lọc thông cao Butterworth (< 85 Hz)'),
              value: config.enableHighPass,
              onChanged: (v) => onConfigChanged(config.copyWith(enableHighPass: v)),
            ),
            SwitchListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: const Text('Tự căn trễ Loa–Micro (FFT Cross-Correlation)'),
              value: config.enableDelayAlign,
              onChanged: (v) => onConfigChanged(config.copyWith(enableDelayAlign: v)),
            ),
            SwitchListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: const Text('Chống nói đè (Geigel DTD)'),
              value: config.enableDtd,
              onChanged: (v) => onConfigChanged(config.copyWith(enableDtd: v)),
            ),
            SwitchListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: const Text('Hậu xử lý vang dư (STFT + Wiener)'),
              value: config.enablePostFilter,
              onChanged: (v) => onConfigChanged(config.copyWith(enablePostFilter: v)),
            ),
            const SizedBox(height: AppSpacing.sm),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: AppColors.brandAccent,
                  padding: const EdgeInsets.symmetric(vertical: 13),
                ),
                onPressed: isBusy ? null : onRunPressed,
                icon: const Icon(Icons.play_arrow_rounded),
                label: const Text(
                  'Chạy Xử Lý DSP Ngay',
                  style: TextStyle(fontWeight: FontWeight.w700),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
