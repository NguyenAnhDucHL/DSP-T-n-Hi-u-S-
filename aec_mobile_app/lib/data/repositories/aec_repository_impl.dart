import 'dart:typed_data';

import 'package:aec_mobile_app/core/dsp/neural_res_postfilter.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/data/services/aec_dsp_service.dart';
import 'package:aec_mobile_app/data/services/demo_signal_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Cài đặt cụ thể của `AecRepository` kết nối các Data Service (`lib/data/repositories/`).
class AecRepositoryImpl implements AecRepository {
  AecRepositoryImpl({
    required AecDspService dspService,
    required DemoSignalService demoService,
    required NativeAudioChannelService nativeAudioService,
  }) : _dspService = dspService,
       _demoService = demoService,
       _nativeAudioService = nativeAudioService;

  final AecDspService _dspService;
  final DemoSignalService _demoService;
  final NativeAudioChannelService _nativeAudioService;

  @override
  NeuralResRuntimeInfo get neuralRuntimeInfo => _dspService.neuralRuntimeInfo;

  @override
  Future<NeuralResRuntimeInfo> initializeNeuralPostFilter() {
    return _dspService.initializeNeuralModel();
  }

  @override
  DemoAudioSignals generateDemoSignals({
    int sampleRate = 16000,
    double durationS = 3.5,
    double delayMs = 25.0,
  }) {
    return _demoService.generate(
      sampleRate: sampleRate,
      durationS: durationS,
      delayMs: delayMs,
    );
  }

  @override
  AecResult runDspPipeline({
    required DemoAudioSignals signals,
    required AecConfig config,
  }) {
    final effectiveConfig = config.engine == AecEngineType.hardwareOs
        ? config.copyWith(engine: AecEngineType.pbfdaf)
        : config;
    return _dspService.process(signals.xFar, signals.dMic, effectiveConfig);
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
