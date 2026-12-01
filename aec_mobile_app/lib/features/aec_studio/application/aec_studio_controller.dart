import 'dart:async';
import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_state.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Application Controller cho Feature AEC Studio (100% Thin Client ↔ Python DSP Backend).
///
/// Toàn bộ phép toán DSP chạy trên máy chủ Cloud / Python LAN;
/// Controller chỉ quản lý trạng thái UI, thu Micro thật, phát Loa và gọi `AecRepository`.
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

  AecStudioState _state;
  DemoAudioSignals? _activeSignals;
  Float64List? _activeProbeLoop;
  Timer? _recordTimer;
  Timer? _playbackTimer;
  final Stopwatch _playbackWatch = Stopwatch();
  double _playbackStartOffsetSec = 0.0;
  StreamSubscription<Uint8List>? _micLevelSub;
  DateTime _lastMeterUpdate = DateTime.fromMillisecondsSinceEpoch(0);
  bool _disposed = false;

  AecStudioState get state => _state;

  void _safeNotify() {
    if (!_disposed) {
      notifyListeners();
    }
  }

  /// Khởi tạo: kết nối thẳng tới máy chủ Cloud/Python mặc định, sau đó tải Demo & chạy AEC.
  Future<void> initialize() async {
    await connectPythonBackend(
      host: _state.pythonHost,
      port: _state.pythonPort,
      runAfterConnect: true,
    );
  }

  /// Quét tự động máy chủ Python DSP Backend đang chạy trên cùng mạng Wi-Fi LAN (UDP 8781).
  Future<void> scanPythonBackends({bool autoConnectFirst = true}) async {
    _state = _state.copyWith(
      isScanningBackend: true,
      statusMessage:
          'Đang quét tìm Python DSP Backend trên mạng LAN (UDP ${_appConfig.dspDiscoveryPort})...',
      clearError: true,
    );
    _safeNotify();

    final found = await _repository.discoverPythonBackends();
    _state = _state.copyWith(
      isScanningBackend: false,
      discoveredBackends: found,
    );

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
        await connectPythonBackend(
          host: first.host,
          port: first.port,
          runAfterConnect: true,
        );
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

  /// Kiểm tra sức khỏe và kết nối tới máy chủ Python DSP Backend theo URL/IP & Port.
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

    final res = await _repository.connectPythonBackend(
      host: cleanHost,
      port: port,
    );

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
          if (_activeSignals == null) {
            await loadDemoSignals();
          } else {
            await runDspProcessing();
          }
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
    final wasPlaying = _state.isPlaying;
    _stopPlaybackTracker();
    if (wasPlaying) {
      await _repository.stopAudioPlayback();
    }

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

  /// Bật / Tắt thu âm Micro & phát Loa thật chủ động.
  Future<void> toggleRealMicRecording() async {
    if (_state.isRecordingLive) {
      await _stopAndProcessRealMic();
    } else {
      await _startRealMicRecording();
    }
  }

  Future<void> _startRealMicRecording() async {
    await stopPlayback();
    final probeRes = await _repository.generateDemoSignals(
      sampleRate: _appConfig.defaultSampleRate,
      durationS: 3.0,
      delayMs: 0.0,
    );

    final Float64List probeSignal;
    switch (probeRes) {
      case AppSuccess(:final data):
        probeSignal = data.xFar;
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.error,
          errorMessage: failure.message,
          statusMessage: 'Không lấy được tín hiệu loa tham chiếu từ Python Backend.',
        );
        _safeNotify();
        return;
    }

    _activeProbeLoop = probeSignal;

    final startRes = await _repository.startLiveProbeRecording(
      probeSignal: probeSignal,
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
              'Đang phát Loa ngoài & thu Micro thật — nói vào điện thoại rồi bấm DỪNG để gửi lên Python DSP!',
          clearError: true,
        );
      case AppError(:final failure):
        _state = _state.copyWith(
          status: ScreenStatus.error,
          isRecordingLive: false,
          errorMessage: failure.message,
          statusMessage:
              'Không bắt đầu thu được — kiểm tra quyền Micro trên điện thoại.',
        );
    }
    _safeNotify();
  }

  Future<void> _stopAndProcessRealMic() async {
    _stopMeterAndTimer();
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
            errorMessage:
                'Đoạn thu quá ngắn (< 0.1 giây). Hãy bấm thu và nói ít nhất 1–2 giây rồi dừng.',
          );
          _safeNotify();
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
      _safeNotify();
    });

    _micLevelSub = _repository.liveMicPcmStream.listen((pcmBytes) {
      if (!_state.isRecordingLive) return;
      final now = DateTime.now();
      if (now.difference(_lastMeterUpdate).inMilliseconds < 70) return;
      _lastMeterUpdate = now;
      _state = _state.copyWith(liveMicDb: computePcm16RmsDb(pcmBytes));
      _safeNotify();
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

    final slice =
        startIdx == 0 ? fullSig : Float64List.sublistView(fullSig, startIdx);
    _stopPlaybackTracker();

    final playRes = await _repository.playAudioSignal(slice, speakerphone: true);
    if (playRes is AppError<bool>) {
      _state = _state.copyWith(
        clearPlayingTrack: true,
        errorMessage: playRes.failure.message,
      );
      _safeNotify();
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
    _safeNotify();

    _playbackTimer = Timer.periodic(const Duration(milliseconds: 50), (_) {
      final elapsed =
          _playbackStartOffsetSec + (_playbackWatch.elapsedMilliseconds / 1000.0);
      if (elapsed >= totalSec) {
        _stopPlaybackTracker();
        _state = _state.copyWith(
          playbackPositionSec: 0.0,
          clearPlayingTrack: true,
        );
        _safeNotify();
      } else {
        _state = _state.copyWith(playbackPositionSec: elapsed);
        _safeNotify();
      }
    });
  }

  Future<void> seekPlayback(double targetSec) async {
    final total = _state.totalDurationSec;
    if (total <= 0) return;
    final clamped = targetSec.clamp(0.0, total);
    final activeTrack = _state.playingTrack;
    if (activeTrack != null) {
      await playSignal(activeTrack, startAtSec: clamped);
    } else {
      _state = _state.copyWith(playbackPositionSec: clamped);
      _safeNotify();
    }
  }

  Future<void> stopPlayback() async {
    _stopPlaybackTracker();
    await _repository.stopAudioPlayback();
    _state = _state.copyWith(
      playbackPositionSec: 0.0,
      clearPlayingTrack: true,
    );
    _safeNotify();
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
      _safeNotify();
    }
  }

  Future<void> runDspProcessing() async {
    final signals = _activeSignals;
    if (signals == null) {
      if (!_state.pythonBackendStatus.connected) {
        await connectPythonBackend(
          host: _state.pythonHost,
          port: _state.pythonPort,
          runAfterConnect: true,
        );
        return;
      }
      await loadDemoSignals();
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
    _stopMeterAndTimer();
    _stopPlaybackTracker();
    super.dispose();
  }
}
