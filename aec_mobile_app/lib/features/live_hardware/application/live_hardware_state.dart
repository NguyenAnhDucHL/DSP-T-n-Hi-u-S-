import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Immutable State cho Feature 2: Thu-phát Live Hardware AEC trên Android / iOS.
class LiveHardwareState {
  const LiveHardwareState({
    required this.status,
    required this.capabilities,
    this.audioRoute = AudioRouteType.speakerphone,
    this.enableHardwareAec = true,
    this.enableNoiseSuppressor = true,
    this.isLiveRunning = false,
    this.liveRmsDb = -60.0,
    this.liveWaveform = const [],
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
    String? statusMessage,
    String? errorMessage,
    bool clearError = false,
  }) {
    return LiveHardwareState(
      status: status ?? this.status,
      capabilities: capabilities ?? this.capabilities,
      audioRoute: audioRoute ?? this.audioRoute,
      enableHardwareAec: enableHardwareAec ?? this.enableHardwareAec,
      enableNoiseSuppressor: enableNoiseSuppressor ?? this.enableNoiseSuppressor,
      isLiveRunning: isLiveRunning ?? this.isLiveRunning,
      liveRmsDb: liveRmsDb ?? this.liveRmsDb,
      liveWaveform: liveWaveform ?? this.liveWaveform,
      statusMessage: statusMessage ?? this.statusMessage,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}
