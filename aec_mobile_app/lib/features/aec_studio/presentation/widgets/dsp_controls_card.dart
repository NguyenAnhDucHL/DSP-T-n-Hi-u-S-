import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/core/dsp/neural_res_postfilter.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_state.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// 1. Thanh Cấu hình Thuật toán Neural-Hybrid AEC gọn gàng có nút Ẩn / Hiện (đặt trên cùng màn hình).
class DspConfigAccordion extends StatefulWidget {
  const DspConfigAccordion({
    super.key,
    required this.config,
    required this.neuralRuntimeInfo,
    required this.isBusy,
    required this.isRecordingLive,
    required this.onConfigChanged,
    required this.onRunPressed,
  });

  final AecConfig config;
  final NeuralResRuntimeInfo neuralRuntimeInfo;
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
          // Header 1 dòng gọn gàng: hiển thị tóm tắt tham số + nút Ẩn / Hiện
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
                                  : (cfg.postFilterMode == PostFilterMode.wienerStft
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

          // Phần cấu hình chi tiết trượt mở mượt mà
          AnimatedCrossFade(
            duration: const Duration(milliseconds: 200),
            crossFadeState: _expanded
                ? CrossFadeState.showSecond
                : CrossFadeState.showFirst,
            firstChild: const SizedBox.shrink(),
            secondChild: Padding(
              padding: const EdgeInsets.fromLTRB(14, 0, 14, 14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Divider(height: 12),
                  const SizedBox(height: 4),

                  // Chọn thuật toán lõi dạng Segmented 2 nút cực gọn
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
                              const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                          segments: const [
                            ButtonSegment(
                              value: AecEngineType.pbfdaf,
                              label: Text('PBFDAF (FFT)'),
                            ),
                            ButtonSegment(
                              value: AecEngineType.nlms,
                              label: Text('NLMS'),
                            ),
                          ],
                          selected: {
                            cfg.engine == AecEngineType.nlms
                                ? AecEngineType.nlms
                                : AecEngineType.pbfdaf,
                          },
                          onSelectionChanged: disabled
                              ? null
                              : (set) => widget.onConfigChanged(
                                  cfg.copyWith(engine: set.first),
                                  autoRun: true,
                                ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),

                  // Thanh bước học μ gọn gàng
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
                                : (v) => widget.onConfigChanged(
                                    cfg.copyWith(stepSize: v),
                                  ),
                            onChangeEnd: disabled
                                ? null
                                : (v) => widget.onConfigChanged(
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

                  // 5 mô-đun DSP dạng FilterChip 2 hàng siêu gọn thay cho 5 SwitchListTile dài
                  Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      _moduleChip(
                        label: 'Khử vang AEC',
                        selected: cfg.enableAec,
                        color: AppColors.brandTeal,
                        disabled: disabled,
                        onSelected: (v) => widget.onConfigChanged(
                          cfg.copyWith(enableAec: v),
                          autoRun: true,
                        ),
                      ),
                      _moduleChip(
                        label: 'High-pass 85Hz',
                        selected: cfg.enableHighPass,
                        color: AppColors.brandAccent,
                        disabled: disabled,
                        onSelected: (v) => widget.onConfigChanged(
                          cfg.copyWith(enableHighPass: v),
                          autoRun: true,
                        ),
                      ),
                      _moduleChip(
                        label: 'Căn trễ FFT',
                        selected: cfg.enableDelayAlign,
                        color: AppColors.brandBlue,
                        disabled: disabled,
                        onSelected: (v) => widget.onConfigChanged(
                          cfg.copyWith(enableDelayAlign: v),
                          autoRun: true,
                        ),
                      ),
                      _moduleChip(
                        label: 'Geigel DTD',
                        selected: cfg.enableDtd,
                        color: AppColors.brandAmber,
                        disabled: disabled,
                        onSelected: (v) => widget.onConfigChanged(
                          cfg.copyWith(enableDtd: v),
                          autoRun: true,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),

                  // Tầng 2: Hậu lọc phi tuyến — Neural RES (TFLite NPU) / Wiener STFT / Tắt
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
                          const TextStyle(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w700,
                          ),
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
                        ButtonSegment(
                          value: PostFilterMode.off,
                          label: Text('Tắt'),
                        ),
                      ],
                      selected: {cfg.postFilterMode},
                      onSelectionChanged: disabled
                          ? null
                          : (set) => widget.onConfigChanged(
                                cfg.copyWith(postFilterMode: set.first),
                                autoRun: true,
                              ),
                    ),
                  ),

                  // Nhãn phần cứng thực tế (NPU / GPU / CPU XNNPACK) của mô hình TFLite
                  if (cfg.postFilterMode == PostFilterMode.neuralTflite) ...[
                    const SizedBox(height: 8),
                    _buildNeuralRuntimeBadge(widget.neuralRuntimeInfo),
                  ],
                  const SizedBox(height: 10),

                  SizedBox(
                    width: double.infinity,
                    child: FilledButton.tonalIcon(
                      onPressed: disabled ? null : widget.onRunPressed,
                      icon: const Icon(Icons.refresh_rounded, size: 17),
                      label: const Text(
                        'Áp dụng & Chạy lại Neural-Hybrid AEC',
                        style: TextStyle(
                          fontWeight: FontWeight.w700,
                          fontSize: 12.5,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildNeuralRuntimeBadge(NeuralResRuntimeInfo info) {
    final color = info.isNpuActive
        ? AppColors.brandTeal
        : (info.isHardwareAccelerated
            ? AppColors.brandBlue
            : AppColors.brandAccent);
    final kbStr = info.modelSizeBytes > 0
        ? ' · ${(info.modelSizeBytes / 1024.0).toStringAsFixed(0)} KB'
        : '';
    final devStr = info.verificationDeviationPct != null
        ? ' · Δ ${info.verificationDeviationPct!.toStringAsFixed(2)}%'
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
            info.isNpuActive ? Icons.memory_rounded : Icons.auto_awesome_rounded,
            size: 15,
            color: color,
          ),
          const SizedBox(width: 7),
          Expanded(
            child: Text(
              'TFLite Runtime: ${info.backendLabel}$kbStr$devStr',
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

  Widget _moduleChip({
    required String label,
    required bool selected,
    required Color color,
    required bool disabled,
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

/// 2. Thẻ Studio Thu Micro thật & Trình phát đối chiếu Trước / Sau AEC chuyên nghiệp.
class StudioRecorderPlayerCard extends StatelessWidget {
  const StudioRecorderPlayerCard({
    super.key,
    required this.inputSource,
    required this.isBusy,
    required this.isRecordingLive,
    required this.recordingSeconds,
    required this.liveMicDb,
    required this.totalDurationSec,
    required this.playbackPositionSec,
    required this.playingTrack,
    required this.onToggleLiveMicPressed,
    required this.onUseDemoPressed,
    required this.onPlaySignal,
    required this.onSeekPlayback,
    required this.onStopPlayback,
  });

  final StudioInputSource inputSource;
  final bool isBusy;
  final bool isRecordingLive;
  final int recordingSeconds;
  final double liveMicDb;
  final double totalDurationSec;
  final double playbackPositionSec;
  final String? playingTrack;
  final VoidCallback onToggleLiveMicPressed;
  final VoidCallback onUseDemoPressed;
  final ValueChanged<String> onPlaySignal;
  final ValueChanged<double> onSeekPlayback;
  final VoidCallback onStopPlayback;

  String _formatSeconds(int sec) {
    final m = (sec ~/ 60).toString().padLeft(2, '0');
    final s = (sec % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  String _formatTimePrecise(double seconds) {
    final safe = seconds < 0 ? 0.0 : seconds;
    final mins = safe ~/ 60;
    final secs = safe - mins * 60;
    final secStr = secs.toStringAsFixed(1).padLeft(4, '0');
    return '${mins.toString().padLeft(2, '0')}:$secStr';
  }

  @override
  Widget build(BuildContext context) {
    final micProgress = ((liveMicDb + 60.0) / 60.0).clamp(0.0, 1.0);
    final isMicPlaying = playingTrack == 'mic';
    final isOutPlaying = playingTrack == 'out';
    final isRealMic = inputSource == StudioInputSource.liveMicCapture;
    final maxDur = totalDurationSec > 0 ? totalDurationSec : 1.0;
    final posVal = playbackPositionSec.clamp(0.0, maxDur);

    return Card(
      elevation: 0.5,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppRadius.md),
        side: const BorderSide(color: AppColors.border),
      ),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Hàng tiêu đề + Badge nguồn âm thanh + nút Demo gọn
            Row(
              children: [
                Container(
                  width: 8,
                  height: 8,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: isRecordingLive
                        ? AppColors.stateDanger
                        : (isRealMic
                              ? AppColors.brandTeal
                              : AppColors.brandAccent),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    isRecordingLive
                        ? 'Đang thu Micro thật...'
                        : '${inputSource.label} · ${totalDurationSec.toStringAsFixed(1)}s',
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      fontSize: 13.5,
                    ),
                  ),
                ),
                if (isRealMic && !isRecordingLive)
                  TextButton(
                    style: TextButton.styleFrom(
                      visualDensity: VisualDensity.compact,
                      padding: const EdgeInsets.symmetric(horizontal: 8),
                    ),
                    onPressed: isBusy ? null : onUseDemoPressed,
                    child: const Text(
                      'Dùng Demo',
                      style: TextStyle(fontSize: 12),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 10),

            // Nút thu âm chính (Bắt đầu / Dừng chủ động)
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: isRecordingLive
                      ? AppColors.stateDanger
                      : AppColors.brandTeal,
                  padding: const EdgeInsets.symmetric(vertical: 13),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(AppRadius.md),
                  ),
                ),
                onPressed: isBusy ? null : onToggleLiveMicPressed,
                icon: Icon(
                  isRecordingLive ? Icons.stop_rounded : Icons.mic_rounded,
                  size: 20,
                ),
                label: Text(
                  isRecordingLive
                      ? 'Dừng Thu & Xử Lý AEC (${_formatSeconds(recordingSeconds)})'
                      : 'Phát Loa & Thu Micro Thật',
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 13.5,
                  ),
                ),
              ),
            ),

            // Thanh đo mức âm thanh Micro live khi đang ghi
            if (isRecordingLive) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  const Icon(
                    Icons.graphic_eq,
                    size: 15,
                    color: AppColors.stateDanger,
                  ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(4),
                      child: LinearProgressIndicator(
                        value: micProgress,
                        minHeight: 7,
                        backgroundColor: AppColors.canvas,
                        valueColor: const AlwaysStoppedAnimation<Color>(
                          AppColors.stateDanger,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    '${liveMicDb.toStringAsFixed(0)} dB',
                    style: const TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
            ],

            // Khung nghe kiểm chứng Trước / Sau AEC + Thanh tiến độ kéo tua
            if (totalDurationSec > 0 && !isRecordingLive) ...[
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.fromLTRB(10, 8, 10, 4),
                decoration: BoxDecoration(
                  color: AppColors.surfaceSoft,
                  borderRadius: BorderRadius.circular(AppRadius.md),
                  border: Border.all(color: AppColors.border),
                ),
                child: Column(
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: _playerButton(
                            label: 'Nghe Mic gốc',
                            active: isMicPlaying,
                            activeColor: AppColors.stateDanger,
                            disabled: isBusy,
                            onPressed: isMicPlaying
                                ? onStopPlayback
                                : () => onPlaySignal('mic'),
                          ),
                        ),
                        const SizedBox(width: 6),
                        Expanded(
                          child: _playerButton(
                            label: 'Nghe Sau AEC',
                            active: isOutPlaying,
                            activeColor: AppColors.brandTeal,
                            disabled: isBusy,
                            onPressed: isOutPlaying
                                ? onStopPlayback
                                : () => onPlaySignal('out'),
                          ),
                        ),
                        const SizedBox(width: 4),
                        IconButton(
                          visualDensity: VisualDensity.compact,
                          tooltip: 'Dừng phát',
                          onPressed: playingTrack != null
                              ? onStopPlayback
                              : null,
                          icon: Icon(
                            Icons.stop_circle_rounded,
                            size: 22,
                            color: playingTrack != null
                                ? AppColors.stateDanger
                                : AppColors.textMuted,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 2),
                    Row(
                      children: [
                        Text(
                          _formatTimePrecise(posVal),
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: AppColors.brandPrimary,
                          ),
                        ),
                        Expanded(
                          child: SliderTheme(
                            data: SliderTheme.of(context).copyWith(
                              trackHeight: 3.5,
                              thumbShape: const RoundSliderThumbShape(
                                enabledThumbRadius: 6,
                              ),
                              overlayShape: const RoundSliderOverlayShape(
                                overlayRadius: 12,
                              ),
                            ),
                            child: Slider(
                              value: posVal,
                              min: 0.0,
                              max: maxDur,
                              activeColor: isMicPlaying
                                  ? AppColors.stateDanger
                                  : (isOutPlaying
                                        ? AppColors.brandTeal
                                        : AppColors.brandAccent),
                              onChanged: isBusy ? null : onSeekPlayback,
                            ),
                          ),
                        ),
                        Text(
                          _formatTimePrecise(totalDurationSec),
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textMuted,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _playerButton({
    required String label,
    required bool active,
    required Color activeColor,
    required bool disabled,
    required VoidCallback onPressed,
  }) {
    if (active) {
      return FilledButton.icon(
        style: FilledButton.styleFrom(
          backgroundColor: activeColor,
          visualDensity: VisualDensity.compact,
          padding: const EdgeInsets.symmetric(vertical: 9, horizontal: 8),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
        ),
        onPressed: onPressed,
        icon: const Icon(Icons.volume_up_rounded, size: 15),
        label: Text(
          label,
          style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700),
        ),
      );
    }
    return OutlinedButton.icon(
      style: OutlinedButton.styleFrom(
        visualDensity: VisualDensity.compact,
        padding: const EdgeInsets.symmetric(vertical: 9, horizontal: 8),
        side: const BorderSide(color: AppColors.border),
        backgroundColor: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
      ),
      onPressed: disabled ? null : onPressed,
      icon: const Icon(Icons.play_arrow_rounded, size: 16),
      label: Text(
        label,
        style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600),
      ),
    );
  }
}
