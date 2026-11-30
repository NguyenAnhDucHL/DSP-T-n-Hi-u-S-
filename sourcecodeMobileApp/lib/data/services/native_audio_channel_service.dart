import 'package:flutter/services.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Data Service cầu nối MethodChannel xuống Native Android (Kotlin) & iOS (Swift).
class NativeAudioChannelService {
  NativeAudioChannelService({required AppConfig appConfig})
      : _channel = MethodChannel(appConfig.audioMethodChannel);

  final MethodChannel _channel;

  Future<NativeAecCapabilities> getCapabilities() async {
    try {
      final raw = await _channel.invokeMethod<Map<Object?, Object?>>('getCapabilities');
      if (raw == null) return NativeAecCapabilities.fallback;
      return NativeAecCapabilities.fromMap(raw);
    } on MissingPluginException {
      return NativeAecCapabilities.fallback;
    } on PlatformException {
      return NativeAecCapabilities.fallback;
    }
  }

  Future<bool> setAudioRoute(AudioRouteType route) async {
    try {
      return await _channel.invokeMethod<bool>('setAudioRoute', {
            'route': route.code,
          }) ??
          false;
    } on MissingPluginException {
      return false;
    } on PlatformException {
      return false;
    }
  }

  Future<AppResult<bool>> startLiveLoopback({
    required bool enableAec,
    required bool enableNs,
    required AudioRouteType route,
  }) async {
    try {
      await _channel.invokeMethod<Map<Object?, Object?>>('startLiveLoopback', {
        'enableAec': enableAec,
        'enableNs': enableNs,
        'speakerphone': route == AudioRouteType.speakerphone,
      });
      return const AppSuccess(true);
    } on MissingPluginException catch (e) {
      return AppError(
        AppFailure(
          code: 'MISSING_NATIVE_PLUGIN',
          message: 'Tính năng Live Hardware AEC cần chạy trực tiếp trên thiết bị Android hoặc iOS.',
          cause: e,
        ),
      );
    } on PlatformException catch (e) {
      return AppError(
        AppFailure(
          code: e.code,
          message: e.message ?? 'Không thể khởi tạo luồng thu-phát phần cứng.',
          cause: e,
        ),
      );
    }
  }

  Future<void> stopLiveLoopback() async {
    try {
      await _channel.invokeMethod<bool>('stopLiveLoopback');
    } on MissingPluginException {
      // Bỏ qua trong môi trường Unit/Widget Test
    } on PlatformException {
      // Bỏ qua lỗi khi đóng phiên âm thanh
    }
  }
}
