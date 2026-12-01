import 'dart:async';
import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_state.dart';
import 'package:aec_mobile_app/features/aec_studio/application/studio_audio_session_tracker.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Application Controller cho Feature AEC Studio (100% Thin Client ↔ Python DSP Backend).
class AecStudioController extends ChangeNotifier {
  AecStudioController({
    required AecRepository repository,
    required AppConfig appConfig,
  }) : _repository = repository,
       _appConfig = appConfig,
       _state = AecStudioState.initial(
         pythonHost: appConfig.initialDspEndpoint,
         pythonPort: appConfig.defaultDspApiPort,
       );

  static const int _maxRecordingSeconds = 30;

  final AecRepository _repository;
  final AppConfig _appConfig;
  final StudioAudioSessionTracker _tracker = StudioAudioSessionTracker();

  AecStudioState _state;
  DemoAudioSignals? _activeSignals;
  Float64List? _activeProbeLoop;
  bool _disposed = false;

  AecStudioState get state => _state;

  void _safeNotify() {
    if (!_disposed) notifyListeners();
  }

  Future<void> initialize() => connectPythonBackend(
    host: _state.pythonHost,
    port: _state.pythonPort,
    runAfterConnect: true,
  );

  Future<void> scanPythonBackends({bool autoConnectFirst = true}) async {
    _state = _state.copyWith(
      isScanningBackend: true,
      statusMessage:
          'Đang quét tìm Python DSP Backend trên mạng LAN (UDP ${_appConfig.dspDiscoveryPort})...',
      clearError: true,
    );
    _safeNotify();

    final found = await _repository.discoverPythonBackends();
    _state = _state.copyWith(isScanningBackend: false, discoveredBackends: found);
    if (found.isNotEmpty) {
      final first = found.first;
      _state = _state.copyWith(
        pythonHost: first.host,
        pythonPort: first.port,
        statusMessage:
            'Tìm thấy ${found.length} máy chủ Python LAN: ${first.hostname} (${first.endpointLabel}).',
      );
      _safeNotify();
      if (autoConnectFirst) {
        await connectPythonBackend(host: first.host, port: first.port);
      }
      return;
    }
    _state = _state.copyWith(
      status: ScreenStatus.ready,
      statusMessage:
          'Không thấy máy chủ LAN — hãy nhập URL máy chủ Cloud (${_appConfig.initialDspEndpoint}) hoặc kiểm tra Wi-Fi.',
    );
    _safeNotify();
  }

  Future<void> connectPythonBackend({
    required String host,
    required int port,
    bool runAfterConnect = true,
  }) async {
    final cleanHost = host.trim();
    _state = _state.copyWith(
      pythonHost: cleanHost,
      pythonPort: port,
      isConnectingBackend: true,
      statusMessage: 'Đang kết nối Python DSP Backend ($cleanHost)...',
      clearError: true,
    );
    _safeNotify();

    final res = await _repository.connectPythonBackend(host: cleanHost, port: port);
    switch (res) {
      case AppSuccess(:final data):
        _state = _state.copyWith(
          status: ScreenStatus.ready,
          isConnectingBackend: false,
          pythonBackendStatus: data,
          statusMessage:
              'Đã kết nối Python DSP (${data.endpointLabel} · ${data.roundTripMs.toStringAsFixed(0)} ms).',
          clearError: true,
        );
        _safeNotify();
        if (runAfterConnect) {
          await (_activeSignals == null ? loadDemoSignals() : runDspProcessing());
        }
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.ready,
          isConnectingBackend: false,
          pythonBackendStatus: _repository.pythonBackendStatus,
          errorMessage: failure.message,
          statusMessage:
              'Chưa kết nối được Python DSP Backend — kiểm tra mạng hoặc bấm Kết nối lại.',
        );
        _safeNotify();
    }
  }

  Future<void> loadDemoSignals() async {
    if (_state.isPlaying) await stopPlayback();
    _state = _state.copyWith(
      status: ScreenStatus.loading,
      inputSource: StudioInputSource.demoSimulation,
      playbackPositionSec: 0.0,
      clearPlayingTrack: true,
      clearError: true,
      statusMessage: 'Đang gọi Python DSP Backend sinh tín hiệu mô phỏng 16 kHz...',
    );
    _safeNotify();

    final demoRes = await _repository.generateDemoSignals(
      sampleRate: _appConfig.defaultSampleRate,
      durationS: _appConfig.defaultDemoDurationS,
      delayMs: _appConfig.defaultDemoDelayMs,
    );
    switch (demoRes) {
      case AppSuccess(:final data):
        _activeSignals = data;
        await runDspProcessing();
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.error,
          errorMessage: failure.message,
          statusMessage: 'Không thể lấy tín hiệu mô phỏng từ Python Backend.',
        );
        _safeNotify();
    }
  }

  Future<void> toggleRealMicRecording() => _state.isRecordingLive
      ? _stopAndProcessRealMic()
      : _startRealMicRecording();

  Future<void> _startRealMicRecording() async {
    if (_state.isBusy || _state.isRecordingLive) return;
    await stopPlayback();
    _state = _state.copyWith(
      status: ScreenStatus.submitting,
      statusMessage: 'Đang chuẩn bị tín hiệu loa tham chiếu & Micro...',
      clearError: true,
    );
    _safeNotify();
    final probeRes = await _repository.generateDemoSignals(
      sampleRate: _appConfig.defaultSampleRate,
      durationS: 3.0,
      delayMs: 0.0,
    );
    if (probeRes is AppError<DemoAudioSignals>) {
      _state = _state.copyWith(
        status: ScreenStatus.error,
        errorMessage: probeRes.failure.message,
        statusMessage: 'Không lấy được tín hiệu loa tham chiếu từ Python Backend.',
      );
      _safeNotify();
      return;
    }

    final probeSignal = (probeRes as AppSuccess<DemoAudioSignals>).data.xFar;
    _activeProbeLoop = probeSignal;
    final startRes = await _repository.startLiveProbeRecording(
      probeSignal: probeSignal,
    );
    if (startRes is AppError<bool>) {
      _state = _state.copyWith(
        status: ScreenStatus.error,
        isRecordingLive: false,
        errorMessage: startRes.failure.message,
        statusMessage: 'Không bắt đầu thu được — kiểm tra quyền Micro trên điện thoại.',
      );
      _safeNotify();
      return;
    }

    _tracker.startRecordingMeter(
      micStream: _repository.liveMicPcmStream,
      maxRecordingSeconds: _maxRecordingSeconds,
      getCurrentSeconds: () => _state.recordingSeconds,
      onSecondTick: (sec) {
        if (!_state.isRecordingLive) return;
        _state = _state.copyWith(recordingSeconds: sec);
        _safeNotify();
      },
      onMaxDurationReached: () => unawaited(_stopAndProcessRealMic()),
      onMicDbUpdate: (rmsDb) {
        if (!_state.isRecordingLive) return;
        _state = _state.copyWith(liveMicDb: rmsDb);
        _safeNotify();
      },
    );
    _state = _state.copyWith(
      status: ScreenStatus.ready,
      isRecordingLive: true,
      recordingSeconds: 0,
      liveMicDb: -60.0,
      statusMessage:
          'Đang phát Loa ngoài & thu Micro thật — nói vào điện thoại rồi bấm DỪNG để gửi lên Python DSP!',
      clearError: true,
    );
    _safeNotify();
  }

  Future<void> _stopAndProcessRealMic() async {
    _tracker.stopRecordingMeter();
    _state = _state.copyWith(
      status: ScreenStatus.submitting,
      isRecordingLive: false,
      liveMicDb: -60.0,
      statusMessage: 'Đang gửi bản thu Micro lên Python DSP Backend khử tiếng vang...',
      clearError: true,
    );
    _safeNotify();

    final stopRes = await _repository.stopLiveProbeRecording();
    final probeLoop = _activeProbeLoop;
    switch (stopRes) {
      case AppSuccess(:final data):
        if (probeLoop == null || probeLoop.isEmpty || data.length < 1600) {
          _state = _state.copyWith(
            status: ScreenStatus.ready,
            errorMessage: 'Đoạn thu quá ngắn (< 0.1 giây). Hãy nói ít nhất 1–2 giây.',
          );
          _safeNotify();
          return;
        }
        _activeSignals = StudioAudioSessionTracker.buildLiveMicSignals(
          probeLoop: probeLoop,
          recordedMic: data,
        );
        _state = _state.copyWith(
          inputSource: StudioInputSource.liveMicCapture,
          playbackPositionSec: 0.0,
          clearPlayingTrack: true,
          clearError: true,
        );
        await runDspProcessing();
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.error,
          errorMessage: failure.message,
          statusMessage: 'Thu âm thật thất bại.',
        );
        _safeNotify();
    }
  }

  Future<void> playSignal(String which, {double startAtSec = 0.0}) async {
    final res = _state.result;
    if (res == null) return;
    final resolved = StudioAudioSessionTracker.resolveTrackSlice(
      result: res,
      sampleRate: _state.config.sampleRate,
      which: which,
      startAtSec: startAtSec,
    );
    if (resolved == null) {
      await stopPlayback();
      return;
    }

    _tracker.stopPlaybackProgress();
    final playRes = await _repository.playAudioSignal(resolved.slice);
    if (playRes is AppError<bool>) {
      _state = _state.copyWith(
        clearPlayingTrack: true,
        errorMessage: playRes.failure.message,
      );
      _safeNotify();
      return;
    }

    _state = _state.copyWith(
      playingTrack: which,
      totalDurationSec: resolved.totalSec,
      playbackPositionSec: resolved.clampedStartSec,
      statusMessage: resolved.label,
      clearError: true,
    );
    _safeNotify();

    _tracker.startPlaybackProgress(
      startOffsetSec: resolved.clampedStartSec,
      totalDurationSec: resolved.totalSec,
      onPositionTick: (pos) {
        _state = _state.copyWith(playbackPositionSec: pos);
        _safeNotify();
      },
      onCompleted: () {
        _state = _state.copyWith(playbackPositionSec: 0.0, clearPlayingTrack: true);
        _safeNotify();
      },
    );
  }

  Future<void> seekPlayback(double targetSec) async {
    if (_state.totalDurationSec <= 0) return;
    final clamped = targetSec.clamp(0.0, _state.totalDurationSec);
    final activeTrack = _state.playingTrack;
    if (activeTrack != null) {
      await playSignal(activeTrack, startAtSec: clamped);
    } else {
      _state = _state.copyWith(playbackPositionSec: clamped);
      _safeNotify();
    }
  }

  Future<void> stopPlayback() async {
    _tracker.stopPlaybackProgress();
    await _repository.stopAudioPlayback();
    _state = _state.copyWith(playbackPositionSec: 0.0, clearPlayingTrack: true);
    _safeNotify();
  }

  void updateConfig(AecConfig nextConfig, {bool autoRun = false}) {
    _state = _state.copyWith(config: nextConfig, clearError: true);
    if (autoRun && !_state.isRecordingLive) {
      unawaited(runDspProcessing());
    } else {
      _safeNotify();
    }
  }

  Future<void> runDspProcessing() async {
    final signals = _activeSignals;
    if (signals == null) {
      await (_state.pythonBackendStatus.connected
          ? loadDemoSignals()
          : initialize());
      return;
    }
    _state = _state.copyWith(
      status: ScreenStatus.submitting,
      statusMessage:
          'Đang xử lý ${_state.config.engine.code} + ${_state.config.postFilterMode.shortLabel} trên Python Cloud...',
      clearError: true,
    );
    _safeNotify();

    final procRes = await _repository.runDspPipeline(
      signals: signals,
      config: _state.config,
    );
    switch (procRes) {
      case AppSuccess(:final data):
        final delayMs = (1000.0 * data.delaySamples / _state.config.sampleRate)
            .toStringAsFixed(1);
        final durSec = signals.dMic.length / _state.config.sampleRate;
        final sign = data.erleDb >= 0 ? '+' : '';
        final srcTag = _state.inputSource == StudioInputSource.liveMicCapture
            ? '[MICRO THẬT ${durSec.toStringAsFixed(1)}s]'
            : '[DEMO ${durSec.toStringAsFixed(1)}s]';
        _state = _state.copyWith(
          status: ScreenStatus.ready,
          result: data,
          lastUpdatedAt: DateTime.now(),
          totalDurationSec: durSec,
          playbackPositionSec: 0.0,
          clearPlayingTrack: true,
          statusMessage:
              '$srcTag ${data.executionOrigin} · ERLE: $sign${data.erleDb.toStringAsFixed(2)} dB · Trễ: $delayMs ms',
          clearError: true,
        );
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.error,
          errorMessage: failure.message,
          statusMessage: 'Xử lý DSP trên Python Backend thất bại.',
        );
    }
    _safeNotify();
  }

  @override
  void dispose() {
    _disposed = true;
    _tracker.dispose();
    super.dispose();
  }
}
