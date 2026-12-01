import 'dart:typed_data';

/// Domain Models cho bài toán AEC (theo chuẩn `lib/features/*/domain/` của SourceCodeLeos).

enum AecEngineType {
  pbfdaf('PBFDAF', 'PBFDAF (Overlap-Save FFT)'),
  nlms('NLMS', 'NLMS (Miền thời gian + DTD)'),
  hardwareOs('HARDWARE_OS', 'OS Hardware AEC (Android / iOS)');

  const AecEngineType(this.code, this.label);
  final String code;
  final String label;
}

enum PostFilterMode {
  neuralTflite('Neural TFLite', 'Neural RES (TFLite NPU)'),
  wienerStft('Wiener STFT', 'Wiener STFT (Cổ điển)'),
  off('Tắt', 'Tắt hậu lọc');

  const PostFilterMode(this.shortLabel, this.label);
  final String shortLabel;
  final String label;
}

enum AudioRouteType {
  speakerphone('speakerphone', 'Loa ngoài (Vang mạnh)'),
  earpiece('earpiece', 'Loa trong'),
  headset('headset', 'Tai nghe / Bluetooth');

  const AudioRouteType(this.code, this.label);
  final String code;
  final String label;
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
    final nextPostFilter = postFilterMode ??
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
