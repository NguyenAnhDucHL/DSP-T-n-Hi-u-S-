import 'package:aec_mobile_app/core/dsp/neural_res_postfilter.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Nguồn tín hiệu đầu vào cho phòng thí nghiệm DSP (Tab 1).
enum StudioInputSource {
  demoSimulation('Demo mô phỏng phòng vang'),
  liveMicCapture('Micro & Loa thật');

  const StudioInputSource(this.label);
  final String label;
}

/// Immutable State cho Feature AEC Studio (theo chuẩn `*_state.dart` của SourceCodeLeos).
class AecStudioState {
  const AecStudioState({
    required this.status,
    required this.config,
    this.inputSource = StudioInputSource.demoSimulation,
    this.isRecordingLive = false,
    this.recordingSeconds = 0,
    this.liveMicDb = -60.0,
    this.totalDurationSec = 0.0,
    this.playbackPositionSec = 0.0,
    this.playingTrack,
    this.neuralRuntimeInfo = NeuralResRuntimeInfo.unloaded,
    this.result,
    this.statusMessage = '',
    this.errorMessage,
  });

  const AecStudioState.initial()
      : this(
          status: ScreenStatus.loading,
          config: const AecConfig(),
          statusMessage: 'Đang khởi tạo tín hiệu mô phỏng 16 kHz...',
        );

  final ScreenStatus status;
  final AecConfig config;
  final StudioInputSource inputSource;
  final bool isRecordingLive;
  final int recordingSeconds;
  final double liveMicDb;
  final double totalDurationSec;
  final double playbackPositionSec;

  /// Kênh đang phát lại: `'mic'`, `'out'`, hoặc `null` khi không phát.
  final String? playingTrack;

  final NeuralResRuntimeInfo neuralRuntimeInfo;
  final AecResult? result;
  final String statusMessage;
  final String? errorMessage;

  bool get isPlaying => playingTrack != null;

  bool get isBusy =>
      status == ScreenStatus.loading || status == ScreenStatus.submitting;

  AecStudioState copyWith({
    ScreenStatus? status,
    AecConfig? config,
    StudioInputSource? inputSource,
    bool? isRecordingLive,
    int? recordingSeconds,
    double? liveMicDb,
    double? totalDurationSec,
    double? playbackPositionSec,
    String? playingTrack,
    bool clearPlayingTrack = false,
    NeuralResRuntimeInfo? neuralRuntimeInfo,
    AecResult? result,
    String? statusMessage,
    String? errorMessage,
    bool clearError = false,
  }) {
    return AecStudioState(
      status: status ?? this.status,
      config: config ?? this.config,
      inputSource: inputSource ?? this.inputSource,
      isRecordingLive: isRecordingLive ?? this.isRecordingLive,
      recordingSeconds: recordingSeconds ?? this.recordingSeconds,
      liveMicDb: liveMicDb ?? this.liveMicDb,
      totalDurationSec: totalDurationSec ?? this.totalDurationSec,
      playbackPositionSec: playbackPositionSec ?? this.playbackPositionSec,
      playingTrack: clearPlayingTrack ? null : (playingTrack ?? this.playingTrack),
      neuralRuntimeInfo: neuralRuntimeInfo ?? this.neuralRuntimeInfo,
      result: result ?? this.result,
      statusMessage: statusMessage ?? this.statusMessage,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}
