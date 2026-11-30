import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_state.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Application Controller cho Feature 2: Quản lý Live Hardware AEC & Audio Routing.
class LiveHardwareController extends ChangeNotifier {
  LiveHardwareController({required AecRepository repository})
      : _repository = repository;

  final AecRepository _repository;
  LiveHardwareState _state = const LiveHardwareState.initial();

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

  void setEnableHardwareAec(bool enabled) {
    _state = _state.copyWith(enableHardwareAec: enabled, clearError: true);
    notifyListeners();
  }

  void setEnableNoiseSuppressor(bool enabled) {
    _state = _state.copyWith(enableNoiseSuppressor: enabled, clearError: true);
    notifyListeners();
  }

  Future<void> setAudioRoute(AudioRouteType route) async {
    await _repository.setAudioRoute(route);
    _state = _state.copyWith(
      audioRoute: route,
      statusMessage: 'Đã chuyển định tuyến âm thanh sang: ${route.label}.',
      clearError: true,
    );
    notifyListeners();
  }

  Future<void> toggleLiveLoopback() async {
    if (_state.isLiveRunning) {
      await _repository.stopHardwareLoopback();
      _state = _state.copyWith(
        status: ScreenStatus.ready,
        isLiveRunning: false,
        statusMessage: 'Đã dừng luồng thu-phát Live Hardware AEC.',
        clearError: true,
      );
      notifyListeners();
      return;
    }

    final result = await _repository.startHardwareLoopback(
      enableAec: _state.enableHardwareAec,
      enableNs: _state.enableNoiseSuppressor,
      route: _state.audioRoute,
    );

    switch (result) {
      case AppSuccess():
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
        _state = _state.copyWith(
          status: ScreenStatus.error,
          isLiveRunning: false,
          errorMessage: failure.message,
        );
    }
    notifyListeners();
  }

  @override
  void dispose() {
    if (_state.isLiveRunning) {
      _repository.stopHardwareLoopback();
    }
    super.dispose();
  }
}
