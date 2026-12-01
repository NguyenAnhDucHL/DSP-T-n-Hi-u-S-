import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/core/network/pcm_audio_codec.dart';
import 'package:aec_mobile_app/core/network/ws_aec_frame_codec.dart';
import 'package:aec_mobile_app/data/api/dsp_ws_streaming_client.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_state.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Application Controller cho Feature 2: Quản lý Live Hardware AEC & Binary WebSocket Cloud Streaming 16 ms.
class LiveHardwareController extends ChangeNotifier {
  LiveHardwareController({
    required AecRepository repository,
    AppConfig? appConfig,
    DspWsStreamingClient? wsClient,
  }) : _repository = repository,
       _appConfig = appConfig ?? AppConfig.defaults(),
       _wsClient =
           wsClient ??
           DspWsStreamingClient(appConfig: appConfig ?? AppConfig.defaults());

  final AecRepository _repository;
  final AppConfig _appConfig;
  final DspWsStreamingClient _wsClient;

  LiveHardwareState _state = const LiveHardwareState.initial();
  StreamSubscription<Uint8List>? _micSub;
  StreamSubscription<WsAecOutFrame>? _wsFrameSub;
  StreamSubscription<String>? _wsDisconnectSub;
  Timer? _wsFeedTimer;
  Float64List? _latestMicBlock;
  int _phaseSample = 0;

  DateTime _lastUiPush = DateTime.fromMillisecondsSinceEpoch(0);
  final List<double> _waveRing = List<double>.filled(120, 0.0, growable: true);
  bool _disposed = false;

  LiveHardwareState get state => _state;

  void _safeNotify() {
    if (!_disposed) {
      notifyListeners();
    }
  }

  Future<void> refreshCapabilities() async {
    final cap = await _repository.getHardwareCapabilities();
    _state = _state.copyWith(
      status: ScreenStatus.ready,
      capabilities: cap,
      isLiveRunning: cap.isLiveRunning,
      clearError: true,
    );
    _safeNotify();
  }

  Future<void> setEnableHardwareAec(bool enabled) async {
    _state = _state.copyWith(enableHardwareAec: enabled, clearError: true);
    _wsClient.updateParams(enableAec: enabled);
    _safeNotify();
    if (_state.isLiveRunning) {
      await _restartLoopbackWithCurrentSettings();
    }
  }

  Future<void> setEnableNoiseSuppressor(bool enabled) async {
    _state = _state.copyWith(enableNoiseSuppressor: enabled, clearError: true);
    _safeNotify();
    if (_state.isLiveRunning) {
      await _restartLoopbackWithCurrentSettings();
    }
  }

  Future<void> setAudioRoute(AudioRouteType route) async {
    await _repository.setAudioRoute(route);
    _state = _state.copyWith(
      audioRoute: route,
      statusMessage: 'Đã chuyển định tuyến âm thanh sang: ${route.label}.',
      clearError: true,
    );
    _safeNotify();
    if (_state.isLiveRunning) {
      await _restartLoopbackWithCurrentSettings();
    }
  }

  Future<void> toggleLiveLoopback() async {
    if (_state.isLiveRunning) {
      await _stopMicStream();
      await _repository.stopHardwareLoopback();
      _waveRing.fillRange(0, _waveRing.length, 0.0);
      _state = _state.copyWith(
        status: ScreenStatus.ready,
        isLiveRunning: false,
        liveRmsDb: -60.0,
        liveWaveform: List<double>.from(_waveRing),
        statusMessage: 'Đã dừng luồng thu-phát Live Hardware AEC.',
        clearError: true,
      );
      _safeNotify();
      return;
    }

    await _restartLoopbackWithCurrentSettings();
  }

  /// Bật / tắt phiên truyền luồng khung nhị phân 16 ms (256 mẫu) lên `/api/v1/ws/stream-aec`.
  Future<void> toggleWsCloudStreaming() async {
    if (_state.isWsStreaming) {
      await _stopWsStreaming();
      _state = _state.copyWith(
        isWsStreaming: false,
        statusMessage: 'Đã ngắt luồng Binary WebSocket Streaming 16 ms.',
        clearError: true,
      );
      _safeNotify();
      return;
    }

    final backendStatus = _repository.pythonBackendStatus;
    final host = backendStatus.host.trim().isNotEmpty
        ? backendStatus.host
        : _appConfig.initialDspEndpoint;
    final port = backendStatus.port > 0
        ? backendStatus.port
        : _appConfig.defaultDspApiPort;

    try {
      final wsUri = await _wsClient.connect(hostOrUrl: host, port: port);
      _wsClient.updateParams(enableAec: _state.enableHardwareAec);

      await _wsFrameSub?.cancel();
      _wsFrameSub = _wsClient.onFrameReceived.listen((frame) {
        final nextCount = _state.wsFramesProcessed + 1;
        if (nextCount == 1 || nextCount % 4 == 0) {
          _state = _state.copyWith(
            wsFramesProcessed: nextCount,
            wsErleDb: frame.erleDb,
            wsDtdActive: frame.dtdActive,
          );
          _safeNotify();
        } else {
          _state = _state.copyWith(wsFramesProcessed: nextCount);
        }
      });

      await _wsDisconnectSub?.cancel();
      _wsDisconnectSub = _wsClient.onDisconnected.listen((reason) {
        _wsFeedTimer?.cancel();
        _wsFeedTimer = null;
        _state = _state.copyWith(
          isWsStreaming: false,
          statusMessage: reason,
        );
        _safeNotify();
      });

      _phaseSample = 0;
      _wsFeedTimer?.cancel();
      _wsFeedTimer = Timer.periodic(const Duration(milliseconds: 32), (_) {
        _pushNext16msWsBlock();
      });

      _state = _state.copyWith(
        isWsStreaming: true,
        wsFramesProcessed: 0,
        wsErleDb: 0.0,
        wsDtdActive: false,
        wsEndpointLabel: wsUri.toString(),
        statusMessage: 'Đang stream Binary WebSocket 16 ms tới $wsUri',
        clearError: true,
      );
      _safeNotify();
    } catch (exc) {
      await _stopWsStreaming();
      _state = _state.copyWith(
        status: ScreenStatus.error,
        isWsStreaming: false,
        errorMessage: 'Không mở được WebSocket DSP Backend: $exc',
      );
      _safeNotify();
    }
  }

  void _pushNext16msWsBlock() {
    if (!_wsClient.isConnected) return;
    const blockLen = 256;
    final xFar = Float64List(blockLen);
    for (var i = 0; i < blockLen; i++) {
      final t = (_phaseSample + i) / 16000.0;
      xFar[i] =
          0.35 * math.sin(2.0 * math.pi * 320.0 * t) +
          0.15 * math.sin(2.0 * math.pi * 640.0 * t);
    }
    _phaseSample += blockLen;

    final micCapture = _latestMicBlock;
    final Float64List dMic;
    if (micCapture != null && micCapture.length >= blockLen) {
      dMic = Float64List.sublistView(micCapture, 0, blockLen);
    } else {
      dMic = Float64List(blockLen);
      for (var i = 0; i < blockLen; i++) {
        dMic[i] = 0.62 * xFar[i];
      }
    }
    _wsClient.sendAudioBlock(xFar, dMic);
  }

  Future<void> _stopWsStreaming() async {
    _wsFeedTimer?.cancel();
    _wsFeedTimer = null;
    await _wsFrameSub?.cancel();
    _wsFrameSub = null;
    await _wsDisconnectSub?.cancel();
    _wsDisconnectSub = null;
    await _wsClient.close();
  }

  Future<void> _restartLoopbackWithCurrentSettings() async {
    final result = await _repository.startHardwareLoopback(
      enableAec: _state.enableHardwareAec,
      enableNs: _state.enableNoiseSuppressor,
      route: _state.audioRoute,
    );

    switch (result) {
      case AppSuccess():
        _startMicStream();
        final cap = await _repository.getHardwareCapabilities();
        _state = _state.copyWith(
          status: ScreenStatus.ready,
          capabilities: cap,
          isLiveRunning: true,
          statusMessage:
              'Đang chạy Live Hardware AEC (${_state.enableHardwareAec ? "BẬT" : "TẮT"}) · ${_state.audioRoute.label}',
          clearError: true,
        );
      case AppError(:final failure):
        await _stopMicStream();
        _state = _state.copyWith(
          status: ScreenStatus.error,
          isLiveRunning: false,
          errorMessage: failure.message,
        );
    }
    _safeNotify();
  }

  void _startMicStream() {
    _micSub?.cancel();
    _micSub = _repository.liveMicPcmStream.listen((pcmBytes) {
      if (!_state.isLiveRunning || pcmBytes.length < 2) return;
      final db = PcmAudioCodec.computePcm16RmsDb(pcmBytes);

      final bd = ByteData.sublistView(pcmBytes);
      final count = pcmBytes.length ~/ 2;
      final floatSamples = Float64List(count);
      var peakAbs = 0.0;
      var signedPeak = 0.0;
      for (var i = 0; i < count; i++) {
        final v = bd.getInt16(i * 2, Endian.little) / 32768.0;
        floatSamples[i] = v;
        if (i.isEven && v.abs() > peakAbs) {
          peakAbs = v.abs();
          signedPeak = v;
        }
      }
      if (count >= 256) {
        _latestMicBlock = floatSamples;
      }

      _waveRing
        ..removeAt(0)
        ..add(signedPeak);

      final now = DateTime.now();
      if (now.difference(_lastUiPush).inMilliseconds >= 45) {
        _lastUiPush = now;
        _state = _state.copyWith(
          liveRmsDb: db,
          liveWaveform: List<double>.from(_waveRing),
        );
        _safeNotify();
      }
    });
  }

  Future<void> _stopMicStream() async {
    _latestMicBlock = null;
    await _micSub?.cancel();
    _micSub = null;
  }

  @override
  void dispose() {
    _disposed = true;
    _micSub?.cancel();
    _wsFeedTimer?.cancel();
    _wsFrameSub?.cancel();
    _wsDisconnectSub?.cancel();
    unawaited(_wsClient.dispose());
    if (_state.isLiveRunning) {
      unawaited(_repository.stopHardwareLoopback());
    }
    super.dispose();
  }
}
