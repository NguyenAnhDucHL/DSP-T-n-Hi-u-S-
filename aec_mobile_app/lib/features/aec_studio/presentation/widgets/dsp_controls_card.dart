import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/aec_studio/presentation/widgets/dsp_config_expanded_body.dart';

export 'package:aec_mobile_app/features/aec_studio/presentation/widgets/studio_recorder_player_card.dart';

/// Thanh Cấu hình Thuật toán Neural-Hybrid AEC gọn gàng có nút Ẩn / Hiện.
class DspConfigAccordion extends StatefulWidget {
  const DspConfigAccordion({
    super.key,
    required this.config,
    required this.backendStatus,
    required this.isBusy,
    required this.isRecordingLive,
    required this.onConfigChanged,
    required this.onRunPressed,
  });

  final AecConfig config;
  final PythonBackendStatus backendStatus;
  final bool isBusy;
  final bool isRecordingLive;
  final void Function(AecConfig nextConfig, {bool autoRun}) onConfigChanged;
  final VoidCallback onRunPressed;

  @override
  State<DspConfigAccordion> createState() => _DspConfigAccordionState();
}

class _DspConfigAccordionState extends State<DspConfigAccordion> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final cfg = widget.config;
    final disabled = widget.isBusy || widget.isRecordingLive;

    return Card(
      elevation: 0.5,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppRadius.md),
        side: const BorderSide(color: AppColors.border),
      ),
      child: Column(
        children: [
          InkWell(
            borderRadius: BorderRadius.circular(AppRadius.md),
            onTap: () => setState(() => _expanded = !_expanded),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(6),
                    decoration: BoxDecoration(
                      color: AppColors.surfaceHighlight,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Icon(
                      Icons.tune_rounded,
                      size: 16,
                      color: AppColors.brandAccent,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Cấu hình Neural-Hybrid AEC',
                          style: TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 13.5,
                          ),
                        ),
                        const SizedBox(height: 3),
                        Wrap(
                          spacing: 6,
                          runSpacing: 4,
                          children: [
                            _miniTag(cfg.engine.code, AppColors.brandAccent),
                            _miniTag(
                              'μ = ${cfg.stepSize.toStringAsFixed(2)}',
                              AppColors.brandBlue,
                            ),
                            _miniTag(
                              cfg.postFilterMode.shortLabel,
                              cfg.postFilterMode == PostFilterMode.neuralTflite
                                  ? AppColors.brandTeal
                                  : (cfg.postFilterMode ==
                                            PostFilterMode.wienerStft
                                        ? AppColors.brandPrimary
                                        : AppColors.textMuted),
                            ),
                            if (!cfg.enableAec)
                              _miniTag('AEC: TẮT', AppColors.stateDanger),
                          ],
                        ),
                      ],
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: AppColors.surfaceSoft,
                      borderRadius: BorderRadius.circular(AppRadius.pill),
                      border: Border.all(color: AppColors.border),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          _expanded ? 'Ẩn' : 'Chỉnh',
                          style: const TextStyle(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textSecondary,
                          ),
                        ),
                        const SizedBox(width: 2),
                        Icon(
                          _expanded
                              ? Icons.keyboard_arrow_up
                              : Icons.keyboard_arrow_down,
                          size: 16,
                          color: AppColors.textSecondary,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
          AnimatedCrossFade(
            duration: const Duration(milliseconds: 200),
            crossFadeState: _expanded
                ? CrossFadeState.showSecond
                : CrossFadeState.showFirst,
            firstChild: const SizedBox.shrink(),
            secondChild: DspConfigExpandedBody(
              config: cfg,
              backendStatus: widget.backendStatus,
              disabled: disabled,
              onConfigChanged: widget.onConfigChanged,
              onRunPressed: widget.onRunPressed,
            ),
          ),
        ],
      ),
    );
  }

  Widget _miniTag(String text, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.10),
        borderRadius: BorderRadius.circular(AppRadius.pill),
      ),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 10.5,
          fontWeight: FontWeight.w700,
          color: color,
        ),
      ),
    );
  }
}
