import 'dart:typed_data';

import 'package:aec_mobile_app/core/dsp/neural_res_postfilter.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Repository Interface (theo đúng Repository Pattern của SourceCodeLeos:
/// `lib/data/repositories/*_repository.dart` + `*_repository_impl.dart`).
abstract class AecRepository {
  NeuralResRuntimeInfo get neuralRuntimeInfo;

  Future<NeuralResRuntimeInfo> initializeNeuralPostFilter();

  DemoAudioSignals generateDemoSignals({
    int sampleRate = 16000,
    double durationS = 3.5,
    double delayMs = 25.0,
  });

  AecResult runDspPipeline({
    required DemoAudioSignals signals,
    required AecConfig config,
  });

  Stream<Uint8List> get liveMicPcmStream;

  Future<AppResult<bool>> startLiveProbeRecording({
    required Float64List probeSignal,
    bool speakerphone = true,
  });

  Future<AppResult<Float64List>> stopLiveProbeRecording();

  Future<AppResult<bool>> playAudioSignal(
    Float64List signal, {
    bool speakerphone = true,
  });

  Future<void> stopAudioPlayback();

  Future<NativeAecCapabilities> getHardwareCapabilities();

  Future<bool> setAudioRoute(AudioRouteType route);

  Future<AppResult<bool>> startHardwareLoopback({
    required bool enableAec,
    required bool enableNs,
    required AudioRouteType route,
  });

  Future<void> stopHardwareLoopback();
}
