import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_state.dart';

/// Thẻ Studio Thu Micro thật & Trình phát đối chiếu Trước / Sau AEC chuyên nghiệp.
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
