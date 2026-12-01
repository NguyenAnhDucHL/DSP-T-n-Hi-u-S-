import 'dart:typed_data';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/api/dsp_api_client.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/data/services/dsp_lan_discovery_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Repository Thin Client thuần túy: 100% thuật toán DSP chạy trên tầng Python Backend.
///
/// Không chứa bất kỳ thuật toán DSP viết bằng Dart hay runtime TFLite nào trong ứng dụng Flutter:
/// - `DspApiClient` (dùng `HttpApiClient`): kết nối Cloud/LAN tới `aec_dsp_backend` (FastAPI + LiteRT).
/// - `DspLanDiscoveryService`: quét tự động máy chủ DSP trên mạng Wi-Fi LAN qua UDP `8781`.
/// - `NativeAudioChannelService`: thu Micro thật, phát Loa & bật Hardware OS AEC (iOS/Android).
class AecRepositoryImpl implements AecRepository {
  AecRepositoryImpl({
    required DspApiClient apiClient,
    required DspLanDiscoveryService discoveryService,
    required NativeAudioChannelService nativeAudioService,
    required AppConfig appConfig,
  }) : _apiClient = apiClient,
       _discoveryService = discoveryService,
       _nativeAudioService = nativeAudioService,
       _host = appConfig.initialDspEndpoint,
       _port = appConfig.defaultDspApiPort,
       _status = PythonBackendStatus.disconnected(
         host: appConfig.initialDspEndpoint,
         port: appConfig.defaultDspApiPort,
       );

  final DspApiClient _apiClient;
  final DspLanDiscoveryService _discoveryService;
  final NativeAudioChannelService _nativeAudioService;

  String _host;
  int _port;
  PythonBackendStatus _status;

  @override
  PythonBackendStatus get pythonBackendStatus => _status;

  @override
  Future<List<DiscoveredDspServer>> discoverPythonBackends() {
    return _discoveryService.discoverServers();
  }

  @override
  Future<AppResult<PythonBackendStatus>> connectPythonBackend({
    required String host,
    required int port,
  }) async {
    _host = host.trim();
    _port = port;
    final res = await _apiClient.getHealth(host: _host, port: _port);
    switch (res) {
      case AppSuccess(:final data):
        _status = data;
      case AppError(:final failure):
        _status = PythonBackendStatus.disconnected(
          host: _host,
          port: _port,
          errorMessage: failure.message,
        );
    }
    return res;
  }

  @override
  Future<AppResult<DemoAudioSignals>> generateDemoSignals({
    int sampleRate = 16000,
    double durationS = 3.5,
    double delayMs = 25.0,
  }) {
    return _apiClient.generateDemo(
      host: _host,
      port: _port,
      sampleRate: sampleRate,
      durationS: durationS,
      delayMs: delayMs,
    );
  }

  @override
  Future<AppResult<AecResult>> runDspPipeline({
    required DemoAudioSignals signals,
    required AecConfig config,
  }) {
    final effectiveConfig = config.engine == AecEngineType.hardwareOs
        ? config.copyWith(engine: AecEngineType.pbfdaf)
        : config;
    return _apiClient.processAec(
      host: _host,
      port: _port,
      signals: signals,
      config: effectiveConfig,
    );
  }

  @override
  Stream<Uint8List> get liveMicPcmStream => _nativeAudioService.micPcmStream;

  @override
  Future<AppResult<bool>> startLiveProbeRecording({
    required Float64List probeSignal,
    bool speakerphone = true,
  }) {
    return _nativeAudioService.startLiveProbeRecording(
      probeSignal: probeSignal,
      speakerphone: speakerphone,
    );
  }

  @override
  Future<AppResult<Float64List>> stopLiveProbeRecording() {
    return _nativeAudioService.stopLiveProbeRecording();
  }

  @override
  Future<AppResult<bool>> playAudioSignal(
    Float64List signal, {
    bool speakerphone = true,
  }) {
    return _nativeAudioService.playFloatSignal(
      signal,
      speakerphone: speakerphone,
    );
  }

  @override
  Future<void> stopAudioPlayback() {
    return _nativeAudioService.stopClipPlayback();
  }

  @override
  Future<NativeAecCapabilities> getHardwareCapabilities() {
    return _nativeAudioService.getCapabilities();
  }

  @override
  Future<bool> setAudioRoute(AudioRouteType route) {
    return _nativeAudioService.setAudioRoute(route);
  }

  @override
  Future<AppResult<bool>> startHardwareLoopback({
    required bool enableAec,
    required bool enableNs,
    required AudioRouteType route,
  }) {
    return _nativeAudioService.startLiveLoopback(
      enableAec: enableAec,
      enableNs: enableNs,
      route: route,
    );
  }

  @override
  Future<void> stopHardwareLoopback() {
    return _nativeAudioService.stopLiveLoopback();
  }
}
