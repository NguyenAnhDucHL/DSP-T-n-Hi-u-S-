import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Nguồn tín hiệu đầu vào cho phòng thí nghiệm DSP (Tab 1).
enum StudioInputSource {
  demoSimulation('Demo mô phỏng phòng vang'),
  liveMicCapture('Micro & Loa thật');

  const StudioInputSource(this.label);
  final String label;
}

/// Immutable State cho Feature AEC Studio (100% Thin Client ↔ Python DSP Backend).
class AecStudioState {
  const AecStudioState({
    required this.status,
    required this.config,
    this.pythonHost = 'http://127.0.0.1:8780',
    this.pythonPort = 8780,
    this.pythonBackendStatus = const PythonBackendStatus.disconnected(),
    this.discoveredBackends = const <DiscoveredDspServer>[],
    this.isScanningBackend = false,
    this.isConnectingBackend = false,
    this.inputSource = StudioInputSource.demoSimulation,
    this.isRecordingLive = false,
    this.recordingSeconds = 0,
    this.liveMicDb = -60.0,
    this.totalDurationSec = 0.0,
    this.playbackPositionSec = 0.0,
    this.playingTrack,
    this.result,
    this.lastUpdatedAt,
    this.statusMessage = '',
    this.errorMessage,
  });

  factory AecStudioState.initial({
    String pythonHost = 'http://127.0.0.1:8780',
    int pythonPort = 8780,
  }) => AecStudioState(
    status: ScreenStatus.loading,
    config: const AecConfig(),
    pythonHost: pythonHost,
    pythonPort: pythonPort,
    pythonBackendStatus: PythonBackendStatus.disconnected(
      host: pythonHost,
      port: pythonPort,
    ),
    statusMessage: 'Đang kết nối tầng xử lý Python DSP Backend...',
  );

  final ScreenStatus status;
  final AecConfig config;
  final String pythonHost;
  final int pythonPort;
  final PythonBackendStatus pythonBackendStatus;
  final List<DiscoveredDspServer> discoveredBackends;
  final bool isScanningBackend;
  final bool isConnectingBackend;
  final StudioInputSource inputSource;
  final bool isRecordingLive;
  final int recordingSeconds;
  final double liveMicDb;
  final double totalDurationSec;
  final double playbackPositionSec;

  /// Kênh đang phát lại: `'mic'`, `'out'`, hoặc `null` khi không phát.
  final String? playingTrack;

  final AecResult? result;
  final DateTime? lastUpdatedAt;
  final String statusMessage;
  final String? errorMessage;

  bool get isPlaying => playingTrack != null;

  bool get isBusy =>
      status == ScreenStatus.loading || status == ScreenStatus.submitting;

  AecStudioState copyWith({
    ScreenStatus? status,
    AecConfig? config,
    String? pythonHost,
    int? pythonPort,
    PythonBackendStatus? pythonBackendStatus,
    List<DiscoveredDspServer>? discoveredBackends,
    bool? isScanningBackend,
    bool? isConnectingBackend,
    StudioInputSource? inputSource,
    bool? isRecordingLive,
    int? recordingSeconds,
    double? liveMicDb,
    double? totalDurationSec,
    double? playbackPositionSec,
    String? playingTrack,
    bool clearPlayingTrack = false,
    AecResult? result,
    DateTime? lastUpdatedAt,
    String? statusMessage,
    String? errorMessage,
    bool clearError = false,
  }) {
    return AecStudioState(
      status: status ?? this.status,
      config: config ?? this.config,
      pythonHost: pythonHost ?? this.pythonHost,
      pythonPort: pythonPort ?? this.pythonPort,
      pythonBackendStatus: pythonBackendStatus ?? this.pythonBackendStatus,
      discoveredBackends: discoveredBackends ?? this.discoveredBackends,
      isScanningBackend: isScanningBackend ?? this.isScanningBackend,
      isConnectingBackend: isConnectingBackend ?? this.isConnectingBackend,
      inputSource: inputSource ?? this.inputSource,
      isRecordingLive: isRecordingLive ?? this.isRecordingLive,
      recordingSeconds: recordingSeconds ?? this.recordingSeconds,
      liveMicDb: liveMicDb ?? this.liveMicDb,
      totalDurationSec: totalDurationSec ?? this.totalDurationSec,
      playbackPositionSec: playbackPositionSec ?? this.playbackPositionSec,
      playingTrack:
          clearPlayingTrack ? null : (playingTrack ?? this.playingTrack),
      result: result ?? this.result,
      lastUpdatedAt: lastUpdatedAt ?? this.lastUpdatedAt,
      statusMessage: statusMessage ?? this.statusMessage,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}
