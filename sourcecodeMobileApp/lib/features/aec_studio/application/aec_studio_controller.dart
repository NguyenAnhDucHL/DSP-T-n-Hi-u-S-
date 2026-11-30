import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_state.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Application Controller cho Feature AEC Studio (chỉ làm việc qua `AecRepository`).
class AecStudioController extends ChangeNotifier {
  AecStudioController({
    required AecRepository repository,
    required AppConfig appConfig,
  })  : _repository = repository,
        _appConfig = appConfig;

  final AecRepository _repository;
  final AppConfig _appConfig;

  AecStudioState _state = const AecStudioState.initial();
  DemoAudioSignals? _demoSignals;

  AecStudioState get state => _state;

  void initialize() {
    _demoSignals = _repository.generateDemoSignals(
      sampleRate: _appConfig.defaultSampleRate,
      durationS: _appConfig.defaultDemoDurationS,
      delayMs: _appConfig.defaultDemoDelayMs,
    );
    runDspProcessing();
  }

  void updateConfig(AecConfig nextConfig) {
    _state = _state.copyWith(config: nextConfig, clearError: true);
    notifyListeners();
  }

  void runDspProcessing() {
    final signals = _demoSignals;
    if (signals == null) {
      _state = _state.copyWith(
        status: ScreenStatus.empty,
        errorMessage: 'Chưa có dữ liệu âm thanh đầu vào.',
      );
      notifyListeners();
      return;
    }

    try {
      final result = _repository.runDspPipeline(
        signals: signals,
        config: _state.config,
      );
      final delayMs =
          (1000.0 * result.delaySamples / _state.config.sampleRate).toStringAsFixed(1);
      final sign = result.erleDb >= 0 ? '+' : '';
      _state = _state.copyWith(
        status: ScreenStatus.ready,
        result: result,
        statusMessage:
            'Hoàn tất (${_state.config.engine.code}) · ERLE: $sign${result.erleDb.toStringAsFixed(2)} dB · Trễ: $delayMs ms',
        clearError: true,
      );
    } catch (exc) {
      _state = _state.copyWith(
        status: ScreenStatus.error,
        errorMessage: 'Lỗi xử lý DSP: $exc',
      );
    }
    notifyListeners();
  }
}
