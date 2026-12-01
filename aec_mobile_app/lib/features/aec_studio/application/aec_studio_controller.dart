import 'dart:async';
import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_state.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Application Controller cho Feature AEC Studio (chỉ làm việc qua `AecRepository`).
class AecStudioController extends ChangeNotifier {
  AecStudioController({
    required AecRepository repository,
    required AppConfig appConfig,
  })  : _repository = repository,
        _appConfig = appConfig;

  static const int _maxRecordingSeconds = 30;

  final AecRepository _repository;
  final AppConfig _appConfig;

  AecStudioState _state = const AecStudioState.initial();
  DemoAudioSignals? _activeSignals;
  Float64List? _activeProbeLoop;
  Timer? _recordTimer;
  Timer? _playbackTimer;
  final Stopwatch _playbackWatch = Stopwatch();
  double _playbackStartOffsetSec = 0.0;
  StreamSubscription<Uint8List>? _micLevelSub;
  DateTime _lastMeterUpdate = DateTime.fromMillisecondsSinceEpoch(0);

  AecStudioState get state => _state;

  void initialize() {
    loadDemoSignals();
  }

  void loadDemoSignals() {
    _stopPlaybackTracker();
    _repository.stopAudioPlayback();
    _activeSignals = _repository.generateDemoSignals(
      sampleRate: _appConfig.defaultSampleRate,
      durationS: _appConfig.defaultDemoDurationS,
      delayMs: _appConfig.defaultDemoDelayMs,
    );
    _state = _state.copyWith(
      inputSource: StudioInputSource.demoSimulation,
      playbackPositionSec: 0.0,
      clearPlayingTrack: true,
      clearError: true,
    );
    runDspProcessing();
  }

  /// Bật / Tắt thu âm Micro & phát Loa thật chủ động (người dùng thích dừng lúc nào thì bấm Dừng).
  Future<void> toggleRealMicRecording() async {
    if (_state.isRecordingLive) {
      await _stopAndProcessRealMic();
    } else {
      await _startRealMicRecording();
    }
  }

  Future<void> _startRealMicRecording() async {
    await stopPlayback();
    final probe = _repository.generateDemoSignals(
      sampleRate: _appConfig.defaultSampleRate,
      durationS: 3.0,
      delayMs: 0.0,
    );
    _activeProbeLoop = probe.xFar;

    final startRes = await _repository.startLiveProbeRecording(
      probeSignal: probe.xFar,
      speakerphone: true,
    );

    switch (startRes) {
      case AppSuccess():
        _startMeterAndTimer();
        _state = _state.copyWith(
          status: ScreenStatus.ready,
          isRecordingLive: true,
          recordingSeconds: 0,
          liveMicDb: -60.0,
          statusMessage:
              'Đang phát Loa ngoài & thu Micro thật — hãy nói vào điện thoại, bấm DỪNG bất kỳ lúc nào!',
          clearError: true,
        );
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.error,
          isRecordingLive: false,
          errorMessage: failure.message,
          statusMessage: 'Không bắt đầu thu được — kiểm tra quyền Micro trên điện thoại.',
        );
    }
    notifyListeners();
  }

  Future<void> _stopAndProcessRealMic() async {
    _stopMeterAndTimer();
    _state = _state.copyWith(
      status: ScreenStatus.submitting,
      isRecordingLive: false,
      liveMicDb: -60.0,
      statusMessage: 'Đang dừng thu và chạy thuật toán khử tiếng vang AEC...',
      clearError: true,
    );
    notifyListeners();

    final stopRes = await _repository.stopLiveProbeRecording();
    final probeLoop = _activeProbeLoop;

    switch (stopRes) {
      case AppSuccess(:final data):
        if (probeLoop == null || probeLoop.isEmpty || data.length < 1600) {
          _state = _state.copyWith(
            status: ScreenStatus.ready,
            errorMessage: 'Đoạn thu quá ngắn (< 0.1 giây). Hãy bấm thu và nói ít nhất 1–2 giây rồi dừng.',
          );
          notifyListeners();
          return;
        }
        final xFarMatched = Float64List(data.length);
        final loopLen = probeLoop.length;
        for (var i = 0; i < data.length; i++) {
          xFarMatched[i] = probeLoop[i % loopLen];
        }
        _activeSignals = DemoAudioSignals(
          xFar: xFarMatched,
          dMic: data,
          sNear: Float64List(data.length),
        );
        _state = _state.copyWith(
          inputSource: StudioInputSource.liveMicCapture,
          playbackPositionSec: 0.0,
          clearPlayingTrack: true,
          clearError: true,
        );
        runDspProcessing();
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.error,
          errorMessage: failure.message,
          statusMessage: 'Thu âm thật thất bại.',
        );
        notifyListeners();
    }
  }

  void _startMeterAndTimer() {
    _stopMeterAndTimer();
    _recordTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!_state.isRecordingLive) return;
      final nextSec = _state.recordingSeconds + 1;
      if (nextSec >= _maxRecordingSeconds) {
        _stopAndProcessRealMic();
        return;
      }
      _state = _state.copyWith(recordingSeconds: nextSec);
      notifyListeners();
    });

    _micLevelSub = _repository.liveMicPcmStream.listen((pcmBytes) {
      if (!_state.isRecordingLive) return;
      final now = DateTime.now();
      if (now.difference(_lastMeterUpdate).inMilliseconds < 70) return;
      _lastMeterUpdate = now;
      _state = _state.copyWith(liveMicDb: computePcm16RmsDb(pcmBytes));
      notifyListeners();
    });
  }

  void _stopMeterAndTimer() {
    _recordTimer?.cancel();
    _recordTimer = null;
    _micLevelSub?.cancel();
    _micLevelSub = null;
  }

  Future<void> playSignal(String which, {double startAtSec = 0.0}) async {
    final res = _state.result;
    if (res == null) return;
    final sr = _state.config.sampleRate;
    final Float64List fullSig;
    final String label;
    switch (which) {
      case 'far':
        fullSig = res.xFar;
        label = 'Đang phát tín hiệu Loa tham chiếu x(n)...';
      case 'mic':
        fullSig = res.dMic;
        label = 'Đang phát tín hiệu Micro gốc d(n) (trước AEC)...';
      default:
        fullSig = res.eOut;
        label = 'Đang phát tín hiệu sạch e(n) (sau AEC)...';
    }

    final totalSec = fullSig.length / sr;
    final clampedStart = startAtSec.clamp(0.0, totalSec);
    final startIdx = (clampedStart * sr).round().clamp(0, fullSig.length);
    if (startIdx >= fullSig.length) {
      await stopPlayback();
      return;
    }

    final slice = startIdx == 0 ? fullSig : Float64List.sublistView(fullSig, startIdx);
    _stopPlaybackTracker();

    final playRes = await _repository.playAudioSignal(slice, speakerphone: true);
    if (playRes is AppError<bool>) {
      _state = _state.copyWith(
        clearPlayingTrack: true,
        errorMessage: playRes.failure.message,
      );
      notifyListeners();
      return;
    }

    _playbackStartOffsetSec = clampedStart;
    _playbackWatch
      ..reset()
      ..start();

    _state = _state.copyWith(
      playingTrack: which,
      totalDurationSec: totalSec,
      playbackPositionSec: clampedStart,
      statusMessage: label,
      clearError: true,
    );
    notifyListeners();

    _playbackTimer = Timer.periodic(const Duration(milliseconds: 50), (_) {
      final elapsed = _playbackStartOffsetSec + (_playbackWatch.elapsedMilliseconds / 1000.0);
      if (elapsed >= totalSec) {
        _stopPlaybackTracker();
        _state = _state.copyWith(
          playbackPositionSec: 0.0,
          clearPlayingTrack: true,
        );
        notifyListeners();
      } else {
        _state = _state.copyWith(playbackPositionSec: elapsed);
        notifyListeners();
      }
    });
  }

  /// Kéo thanh tiến độ để tua đến vị trí bất kỳ (nếu đang phát sẽ phát tiếp từ vị trí mới).
  Future<void> seekPlayback(double targetSec) async {
    final total = _state.totalDurationSec;
    if (total <= 0) return;
    final clamped = targetSec.clamp(0.0, total);
    final activeTrack = _state.playingTrack;
    if (activeTrack != null) {
      await playSignal(activeTrack, startAtSec: clamped);
    } else {
      _state = _state.copyWith(playbackPositionSec: clamped);
      notifyListeners();
    }
  }

  Future<void> stopPlayback() async {
    _stopPlaybackTracker();
    await _repository.stopAudioPlayback();
    _state = _state.copyWith(
      playbackPositionSec: 0.0,
      clearPlayingTrack: true,
    );
    notifyListeners();
  }

  void _stopPlaybackTracker() {
    _playbackTimer?.cancel();
    _playbackTimer = null;
    _playbackWatch
      ..stop()
      ..reset();
  }

  void updateConfig(AecConfig nextConfig, {bool autoRun = false}) {
    _state = _state.copyWith(config: nextConfig, clearError: true);
    if (autoRun && !_state.isRecordingLive) {
      runDspProcessing();
    } else {
      notifyListeners();
    }
  }

  void runDspProcessing() {
    final signals = _activeSignals;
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
      final durSec = signals.dMic.length / _state.config.sampleRate;
      final sign = result.erleDb >= 0 ? '+' : '';
      final srcTag = _state.inputSource == StudioInputSource.liveMicCapture
          ? '[MICRO THẬT ${durSec.toStringAsFixed(1)}s]'
          : '[DEMO ${durSec.toStringAsFixed(1)}s]';
      _state = _state.copyWith(
        status: ScreenStatus.ready,
        neuralRuntimeInfo: _repository.neuralRuntimeInfo,
        result: result,
        totalDurationSec: durSec,
        playbackPositionSec: 0.0,
        clearPlayingTrack: true,
        statusMessage:
            '$srcTag ${_state.config.engine.code} + ${_state.config.postFilterMode.shortLabel} · ERLE: $sign${result.erleDb.toStringAsFixed(2)} dB · Trễ: $delayMs ms',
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

  @override
  void dispose() {
    _stopMeterAndTimer();
    _stopPlaybackTracker();
    super.dispose();
  }
}
