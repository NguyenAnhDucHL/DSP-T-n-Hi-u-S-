import 'dart:async';
import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_state.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Application Controller cho Feature 2: Quản lý Live Hardware AEC, Audio Routing & Sóng âm thật.
class LiveHardwareController extends ChangeNotifier {
  LiveHardwareController({required AecRepository repository})
      : _repository = repository;

  final AecRepository _repository;
  LiveHardwareState _state = const LiveHardwareState.initial();
  StreamSubscription<Uint8List>? _micSub;
  DateTime _lastUiPush = DateTime.fromMillisecondsSinceEpoch(0);
  final List<double> _waveRing = List<double>.filled(120, 0.0, growable: true);

  LiveHardwareState get state => _state;

  Future<void> refreshCapabilities() async {
    final cap = await _repository.getHardwareCapabilities();
    _state = _state.copyWith(
      status: ScreenStatus.ready,
      capabilities: cap,
      isLiveRunning: cap.isLiveRunning,
      clearError: true,
    );
    notifyListeners();
  }

  Future<void> setEnableHardwareAec(bool enabled) async {
    _state = _state.copyWith(enableHardwareAec: enabled, clearError: true);
    notifyListeners();
    if (_state.isLiveRunning) {
      await _restartLoopbackWithCurrentSettings();
    }
  }

  Future<void> setEnableNoiseSuppressor(bool enabled) async {
    _state = _state.copyWith(enableNoiseSuppressor: enabled, clearError: true);
    notifyListeners();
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
    notifyListeners();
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
      notifyListeners();
      return;
    }

    await _restartLoopbackWithCurrentSettings();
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
    notifyListeners();
  }

  void _startMicStream() {
    _micSub?.cancel();
    _micSub = _repository.liveMicPcmStream.listen((pcmBytes) {
      if (!_state.isLiveRunning || pcmBytes.length < 2) return;
      final db = computePcm16RmsDb(pcmBytes);

      // Lấy biên độ đỉnh có dấu đại diện cho khung 20ms để sóng cuộn sống động theo giọng nói
      final bd = ByteData.sublistView(pcmBytes);
      final count = pcmBytes.length ~/ 2;
      var peakAbs = 0.0;
      var signedPeak = 0.0;
      for (var i = 0; i < count; i += 2) {
        final v = bd.getInt16(i * 2, Endian.little) / 32768.0;
        if (v.abs() > peakAbs) {
          peakAbs = v.abs();
          signedPeak = v;
        }
      }
      _waveRing.removeAt(0);
      _waveRing.add(signedPeak);

      final now = DateTime.now();
      if (now.difference(_lastUiPush).inMilliseconds >= 45) {
        _lastUiPush = now;
        _state = _state.copyWith(
          liveRmsDb: db,
          liveWaveform: List<double>.from(_waveRing),
        );
        notifyListeners();
      }
    });
  }

  Future<void> _stopMicStream() async {
    await _micSub?.cancel();
    _micSub = null;
  }

  @override
  void dispose() {
    _micSub?.cancel();
    if (_state.isLiveRunning) {
      _repository.stopHardwareLoopback();
    }
    super.dispose();
  }
}
