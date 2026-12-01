import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Immutable State cho Feature 2: Thu-phát Live Hardware AEC & Binary WebSocket Cloud Streaming 16 ms.
class LiveHardwareState {
  const LiveHardwareState({
    required this.status,
    required this.capabilities,
    this.audioRoute = AudioRouteType.speakerphone,
    this.enableHardwareAec = true,
    this.enableNoiseSuppressor = true,
    this.isLiveRunning = false,
    this.liveRmsDb = -60.0,
    this.liveWaveform = const <double>[],
    this.isWsStreaming = false,
    this.wsFramesProcessed = 0,
    this.wsErleDb = 0.0,
    this.wsDtdActive = false,
    this.wsEndpointLabel = '',
    this.statusMessage = 'Sẵn sàng kiểm tra phần cứng Audio AEC.',
    this.errorMessage,
  });

  const LiveHardwareState.initial()
    : this(
        status: ScreenStatus.ready,
        capabilities: NativeAecCapabilities.fallback,
      );

  final ScreenStatus status;
  final NativeAecCapabilities capabilities;
  final AudioRouteType audioRoute;
  final bool enableHardwareAec;
  final bool enableNoiseSuppressor;
  final bool isLiveRunning;
  final double liveRmsDb;
  final List<double> liveWaveform;

  final bool isWsStreaming;
  final int wsFramesProcessed;
  final double wsErleDb;
  final bool wsDtdActive;
  final String wsEndpointLabel;

  final String statusMessage;
  final String? errorMessage;

  LiveHardwareState copyWith({
    ScreenStatus? status,
    NativeAecCapabilities? capabilities,
    AudioRouteType? audioRoute,
    bool? enableHardwareAec,
    bool? enableNoiseSuppressor,
    bool? isLiveRunning,
    double? liveRmsDb,
    List<double>? liveWaveform,
    bool? isWsStreaming,
    int? wsFramesProcessed,
    double? wsErleDb,
    bool? wsDtdActive,
    String? wsEndpointLabel,
    String? statusMessage,
    String? errorMessage,
    bool clearError = false,
  }) {
    return LiveHardwareState(
      status: status ?? this.status,
      capabilities: capabilities ?? this.capabilities,
      audioRoute: audioRoute ?? this.audioRoute,
      enableHardwareAec: enableHardwareAec ?? this.enableHardwareAec,
      enableNoiseSuppressor:
          enableNoiseSuppressor ?? this.enableNoiseSuppressor,
      isLiveRunning: isLiveRunning ?? this.isLiveRunning,
      liveRmsDb: liveRmsDb ?? this.liveRmsDb,
      liveWaveform: liveWaveform ?? this.liveWaveform,
      isWsStreaming: isWsStreaming ?? this.isWsStreaming,
      wsFramesProcessed: wsFramesProcessed ?? this.wsFramesProcessed,
      wsErleDb: wsErleDb ?? this.wsErleDb,
      wsDtdActive: wsDtdActive ?? this.wsDtdActive,
      wsEndpointLabel: wsEndpointLabel ?? this.wsEndpointLabel,
      statusMessage: statusMessage ?? this.statusMessage,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}
