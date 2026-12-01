import 'dart:typed_data';

/// Domain Models cho bài toán AEC (theo chuẩn `lib/features/*/domain/` của SourceCodeLeos).
///
/// Toàn bộ thuật toán DSP chạy trên tầng Python Backend (`aec_dsp_core` + `aec_dsp_backend`);
/// tầng Flutter chỉ giữ Domain DTO hiển thị giao diện và điều khiển thu/phát phần cứng.

enum AecEngineType {
  pbfdaf('PBFDAF', 'PBFDAF (Overlap-Save FFT)'),
  nlms('NLMS', 'NLMS (Miền thời gian + DTD)'),
  hardwareOs('HARDWARE_OS', 'OS Hardware AEC (Android / iOS)');

  const AecEngineType(this.code, this.label);
  final String code;
  final String label;
}

enum PostFilterMode {
  neuralTflite('Neural TFLite', 'Neural RES (TFLite)', 'neural_tflite'),
  wienerStft('Wiener STFT', 'Wiener STFT (Cổ điển)', 'wiener_stft'),
  off('Tắt', 'Tắt hậu lọc', 'off');

  const PostFilterMode(this.shortLabel, this.label, this.apiCode);
  final String shortLabel;
  final String label;
  final String apiCode;
}

enum AudioRouteType {
  speakerphone('speakerphone', 'Loa ngoài (Vang mạnh)'),
  earpiece('earpiece', 'Loa trong'),
  headset('headset', 'Tai nghe / Bluetooth');

  const AudioRouteType(this.code, this.label);
  final String code;
  final String label;
}

/// Thông tin một máy chủ Python DSP Backend tìm thấy tự động qua UDP LAN Discovery.
class DiscoveredDspServer {
  const DiscoveredDspServer({
    required this.host,
    required this.port,
    required this.hostname,
    this.neuralReady = false,
    this.neuralBackend = '',
    this.neuralModelBytes = 0,
  });

  final String host;
  final int port;
  final String hostname;
  final bool neuralReady;
  final String neuralBackend;
  final int neuralModelBytes;

  String get endpointLabel => '$host:$port';
}

/// Trạng thái kết nối thực tế tới tầng Python DSP Backend (`GET /api/v1/health`).
class PythonBackendStatus {
  const PythonBackendStatus({
    required this.connected,
    required this.host,
    required this.port,
    this.hostname = '',
    this.neuralReady = false,
    this.neuralBackend = 'Chưa kết nối Python DSP Backend',
    this.neuralModelBytes = 0,
    this.engines = const <String>[],
    this.roundTripMs = 0.0,
    this.errorMessage,
  });

  const PythonBackendStatus.disconnected({
    String host = 'http://127.0.0.1:8780',
    int port = 8780,
    String? errorMessage,
  }) : this(
         connected: false,
         host: host,
         port: port,
         errorMessage: errorMessage,
       );

  final bool connected;
  final String host;
  final int port;
  final String hostname;
  final bool neuralReady;
  final String neuralBackend;
  final int neuralModelBytes;
  final List<String> engines;
  final double roundTripMs;
  final String? errorMessage;

  String get endpointLabel {
    final trimmed = host.trim();
    if (trimmed.startsWith('http://') || trimmed.startsWith('https://')) {
      return trimmed.endsWith('/')
          ? trimmed.substring(0, trimmed.length - 1)
          : trimmed;
    }
    return trimmed.contains(':') ? trimmed : '$trimmed:$port';
  }
}

class AecConfig {
  const AecConfig({
    this.sampleRate = 16000,
    this.engine = AecEngineType.pbfdaf,
    this.filterLength = 1024,
    this.stepSize = 0.30,
    this.enableAec = true,
    this.enableHighPass = true,
    this.enableDelayAlign = true,
    this.enableDtd = true,
    this.postFilterMode = PostFilterMode.neuralTflite,
    this.dtdThreshold = 0.85,
    this.maxDelayMs = 150.0,
  });

  final int sampleRate;
  final AecEngineType engine;
  final int filterLength;
  final double stepSize;
  final bool enableAec;
  final bool enableHighPass;
  final bool enableDelayAlign;
  final bool enableDtd;
  final PostFilterMode postFilterMode;
  final double dtdThreshold;
  final double maxDelayMs;

  bool get enablePostFilter => postFilterMode != PostFilterMode.off;

  Map<String, dynamic> toApiJson() {
    final effectiveEngine = engine == AecEngineType.nlms ? 'NLMS' : 'PBFDAF';
    return <String, dynamic>{
      'sample_rate': sampleRate,
      'engine': effectiveEngine,
      'filter_length': filterLength,
      'step_size': stepSize,
      'enable_aec': enableAec,
      'enable_highpass': enableHighPass,
      'enable_delay_align': enableDelayAlign,
      'enable_dtd': enableDtd,
      'postfilter_mode': postFilterMode.apiCode,
      'dtd_threshold': dtdThreshold,
      'max_delay_ms': maxDelayMs,
    };
  }

  AecConfig copyWith({
    int? sampleRate,
    AecEngineType? engine,
    int? filterLength,
    double? stepSize,
    bool? enableAec,
    bool? enableHighPass,
    bool? enableDelayAlign,
    bool? enableDtd,
    PostFilterMode? postFilterMode,
    bool? enablePostFilter,
    double? dtdThreshold,
    double? maxDelayMs,
  }) {
    final nextPostFilter =
        postFilterMode ??
        (enablePostFilter == null
            ? this.postFilterMode
            : (enablePostFilter
                  ? (this.postFilterMode == PostFilterMode.off
                        ? PostFilterMode.neuralTflite
                        : this.postFilterMode)
                  : PostFilterMode.off));
    return AecConfig(
      sampleRate: sampleRate ?? this.sampleRate,
      engine: engine ?? this.engine,
      filterLength: filterLength ?? this.filterLength,
      stepSize: stepSize ?? this.stepSize,
      enableAec: enableAec ?? this.enableAec,
      enableHighPass: enableHighPass ?? this.enableHighPass,
      enableDelayAlign: enableDelayAlign ?? this.enableDelayAlign,
      enableDtd: enableDtd ?? this.enableDtd,
      postFilterMode: nextPostFilter,
      dtdThreshold: dtdThreshold ?? this.dtdThreshold,
      maxDelayMs: maxDelayMs ?? this.maxDelayMs,
    );
  }
}

class AecResult {
  const AecResult({
    required this.xFar,
    required this.dMic,
    required this.eOut,
    required this.yHat,
    required this.dtdMask,
    required this.delaySamples,
    required this.erleDb,
    required this.dtdRatioPct,
    required this.elapsedMs,
    this.postFilterBackend = 'Tắt hậu lọc',
    this.postFilterMs = 0.0,
    this.executionOrigin = 'Python DSP Backend',
    this.erleCurveDb = const <double>[],
  });

  final Float64List xFar;
  final Float64List dMic;
  final Float64List eOut;
  final Float64List yHat;
  final List<bool> dtdMask;
  final int delaySamples;
  final double erleDb;
  final double dtdRatioPct;
  final double elapsedMs;
  final String postFilterBackend;
  final double postFilterMs;
  final String executionOrigin;
  final List<double> erleCurveDb;
}

class DemoAudioSignals {
  const DemoAudioSignals({
    required this.xFar,
    required this.dMic,
    required this.sNear,
  });

  final Float64List xFar;
  final Float64List dMic;
  final Float64List sNear;
}

class NativeAecCapabilities {
  const NativeAecCapabilities({
    required this.platform,
    required this.deviceModel,
    required this.hardwareAecAvailable,
    required this.noiseSuppressorAvailable,
    required this.micPermissionGranted,
    required this.isLiveRunning,
  });

  final String platform;
  final String deviceModel;
  final bool hardwareAecAvailable;
  final bool noiseSuppressorAvailable;
  final bool micPermissionGranted;
  final bool isLiveRunning;

  static const fallback = NativeAecCapabilities(
    platform: 'Mô phỏng / Test',
    deviceModel: 'Virtual Device',
    hardwareAecAvailable: false,
    noiseSuppressorAvailable: false,
    micPermissionGranted: false,
    isLiveRunning: false,
  );

  factory NativeAecCapabilities.fromMap(Map<Object?, Object?> map) {
    return NativeAecCapabilities(
      platform: (map['platform'] as String?) ?? 'Unknown',
      deviceModel: (map['deviceModel'] as String?) ?? 'Unknown',
      hardwareAecAvailable: (map['hardwareAecAvailable'] as bool?) ?? false,
      noiseSuppressorAvailable:
          (map['noiseSuppressorAvailable'] as bool?) ?? false,
      micPermissionGranted: (map['micPermissionGranted'] as bool?) ?? false,
      isLiveRunning: (map['isLiveRunning'] as bool?) ?? false,
    );
  }
}
