import 'dart:async';
import 'dart:typed_data';
import 'package:flutter/services.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Data Service cầu nối MethodChannel & EventChannel xuống Native Android (Kotlin) & iOS (Swift).
class NativeAudioChannelService {
  NativeAudioChannelService({required AppConfig appConfig})
    : _channel = MethodChannel(appConfig.audioMethodChannel),
      _audioStreamChannel = EventChannel(appConfig.audioStreamChannel),
      _videoStreamChannel = EventChannel(appConfig.videoStreamChannel);

  final MethodChannel _channel;
  final EventChannel _audioStreamChannel;
  final EventChannel _videoStreamChannel;

  Stream<Uint8List>? _micPcmBroadcast;
  Stream<Uint8List>? _cameraJpegBroadcast;

  /// Luồng âm thanh Micro 16 kHz Mono Int16 PCM từ phần cứng Android/iOS.
  Stream<Uint8List> get micPcmStream {
    _micPcmBroadcast ??= _audioStreamChannel
        .receiveBroadcastStream()
        .where((event) => event is Uint8List)
        .cast<Uint8List>();
    return _micPcmBroadcast!;
  }

  /// Luồng hình ảnh JPEG từ Camera trước Android/iOS (~9 fps).
  Stream<Uint8List> get cameraJpegStream {
    _cameraJpegBroadcast ??= _videoStreamChannel
        .receiveBroadcastStream()
        .where((event) => event is Uint8List)
        .cast<Uint8List>();
    return _cameraJpegBroadcast!;
  }

  Future<NativeAecCapabilities> getCapabilities() async {
    try {
      final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
        'getCapabilities',
      );
      if (raw == null) return NativeAecCapabilities.fallback;
      return NativeAecCapabilities.fromMap(raw);
    } on MissingPluginException {
      return NativeAecCapabilities.fallback;
    } on PlatformException {
      return NativeAecCapabilities.fallback;
    }
  }

  Future<bool> requestMicPermission() async {
    try {
      return await _channel.invokeMethod<bool>('requestMicPermission') ?? false;
    } on MissingPluginException {
      return false;
    } on PlatformException {
      return false;
    }
  }

  Future<bool> requestCameraPermission() async {
    try {
      return await _channel.invokeMethod<bool>('requestCameraPermission') ??
          false;
    } on MissingPluginException {
      return false;
    } on PlatformException {
      return false;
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
          message:
              'Tính năng Live Hardware AEC cần chạy trực tiếp trên thiết bị Android hoặc iOS.',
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

  // ---------------------------------------------------------------------------
  // API cho cuộc gọi Video & Thoại song công qua mạng LAN (Tab 3)
  // ---------------------------------------------------------------------------

  Future<AppResult<bool>> startLanAudio({
    required bool enableAec,
    required bool enableNs,
    required bool speakerphone,
  }) async {
    try {
      await _channel.invokeMethod<Map<Object?, Object?>>('startLanAudio', {
        'enableAec': enableAec,
        'enableNs': enableNs,
        'speakerphone': speakerphone,
      });
      return const AppSuccess(true);
    } on MissingPluginException catch (e) {
      return AppError(
        AppFailure(
          code: 'MISSING_NATIVE_PLUGIN',
          message:
              'Cần chạy trên thiết bị Android hoặc iOS để mở Micro/Loa gọi LAN.',
          cause: e,
        ),
      );
    } on PlatformException catch (e) {
      return AppError(
        AppFailure(
          code: e.code,
          message: e.message ?? 'Không thể khởi động luồng âm thanh gọi LAN.',
          cause: e,
        ),
      );
    }
  }

  Future<AppResult<bool>> setLanAec({
    required bool enableAec,
    required bool enableNs,
    required bool speakerphone,
  }) async {
    try {
      await _channel.invokeMethod<Map<Object?, Object?>>('setLanAec', {
        'enableAec': enableAec,
        'enableNs': enableNs,
        'speakerphone': speakerphone,
      });
      return const AppSuccess(true);
    } on MissingPluginException {
      return const AppSuccess(false);
    } on PlatformException catch (e) {
      return AppError(
        AppFailure(
          code: e.code,
          message: e.message ?? 'Không thể chuyển trạng thái AEC phần cứng.',
          cause: e,
        ),
      );
    }
  }

  Future<void> writeRemoteAudio(Uint8List pcmBytes) async {
    try {
      await _channel.invokeMethod<bool>('writeRemoteAudio', {'pcm': pcmBytes});
    } on MissingPluginException {
      // Bỏ qua trong môi trường test
    } on PlatformException {
      // Bỏ qua frame lỗi đơn lẻ
    }
  }

  Future<void> stopLanAudio() async {
    try {
      await _channel.invokeMethod<bool>('stopLanAudio');
    } on MissingPluginException {
      // Bỏ qua
    } on PlatformException {
      // Bỏ qua
    }
  }

  Future<AppResult<bool>> startLanCamera({bool frontCamera = true}) async {
    try {
      await _channel.invokeMethod<bool>('startLanCamera', {
        'frontCamera': frontCamera,
      });
      return const AppSuccess(true);
    } on MissingPluginException catch (e) {
      return AppError(
        AppFailure(
          code: 'MISSING_NATIVE_PLUGIN',
          message:
              'Camera Native cần chạy trên thiết bị Android hoặc iOS thật.',
          cause: e,
        ),
      );
    } on PlatformException catch (e) {
      return AppError(
        AppFailure(
          code: e.code,
          message: e.message ?? 'Không thể mở Camera thiết bị.',
          cause: e,
        ),
      );
    }
  }

  Future<void> stopLanCamera() async {
    try {
      await _channel.invokeMethod<bool>('stopLanCamera');
    } on MissingPluginException {
      // Bỏ qua
    } on PlatformException {
      // Bỏ qua
    }
  }

  // ---------------------------------------------------------------------------
  // API Thu-Phát Thật (Loa -> Phòng -> Micro) & Nghe lại cho Tab 1 DSP Studio
  // ---------------------------------------------------------------------------

  static Uint8List float64ToPcm16Bytes(Float64List signal) {
    final out = Uint8List(signal.length * 2);
    final bd = ByteData.sublistView(out);
    for (var i = 0; i < signal.length; i++) {
      final v = signal[i].clamp(-1.0, 1.0);
      bd.setInt16(i * 2, (v * 32767.0).round(), Endian.little);
    }
    return out;
  }

  static Float64List pcm16BytesToFloat64(Uint8List bytes) {
    final sampleCount = bytes.length ~/ 2;
    final out = Float64List(sampleCount);
    final bd = ByteData.sublistView(bytes);
    for (var i = 0; i < sampleCount; i++) {
      out[i] = bd.getInt16(i * 2, Endian.little) / 32768.0;
    }
    return out;
  }

  Future<AppResult<bool>> startLiveProbeRecording({
    required Float64List probeSignal,
    bool speakerphone = true,
  }) async {
    try {
      final probeBytes = float64ToPcm16Bytes(probeSignal);
      await _channel.invokeMethod<bool>('startLiveProbeRecording', {
        'probePcm': probeBytes,
        'speakerphone': speakerphone,
      });
      return const AppSuccess(true);
    } on MissingPluginException catch (e) {
      return AppError(
        AppFailure(
          code: 'MISSING_NATIVE_PLUGIN',
          message:
              'Tính năng thu Micro thật cần chạy trực tiếp trên điện thoại Android hoặc iOS.',
          cause: e,
        ),
      );
    } on PlatformException catch (e) {
      return AppError(
        AppFailure(
          code: e.code,
          message: e.message ?? 'Không thể bắt đầu thu âm trực tiếp từ Micro.',
          cause: e,
        ),
      );
    }
  }

  Future<AppResult<Float64List>> stopLiveProbeRecording() async {
    try {
      final recorded = await _channel.invokeMethod<Uint8List>(
        'stopLiveProbeRecording',
      );
      if (recorded == null || recorded.isEmpty) {
        return const AppError(
          AppFailure(
            code: 'EMPTY_CAPTURE',
            message:
                'Chưa thu được đủ dữ liệu từ Micro. Hãy thử thu ít nhất 1 giây rồi bấm Dừng.',
          ),
        );
      }
      return AppSuccess(pcm16BytesToFloat64(recorded));
    } on MissingPluginException catch (e) {
      return AppError(
        AppFailure(
          code: 'MISSING_NATIVE_PLUGIN',
          message:
              'Tính năng thu Micro thật cần chạy trực tiếp trên điện thoại Android hoặc iOS.',
          cause: e,
        ),
      );
    } on PlatformException catch (e) {
      return AppError(
        AppFailure(
          code: e.code,
          message: e.message ?? 'Không thể dừng và lấy dữ liệu thu âm Micro.',
          cause: e,
        ),
      );
    }
  }

  Future<AppResult<bool>> playFloatSignal(
    Float64List signal, {
    bool speakerphone = true,
  }) async {
    try {
      final pcmBytes = float64ToPcm16Bytes(signal);
      await _channel.invokeMethod<bool>('playPcmClip', {
        'pcm': pcmBytes,
        'speakerphone': speakerphone,
      });
      return const AppSuccess(true);
    } on MissingPluginException {
      return const AppSuccess(false);
    } on PlatformException catch (e) {
      return AppError(
        AppFailure(
          code: e.code,
          message: e.message ?? 'Không thể phát âm thanh ra loa.',
          cause: e,
        ),
      );
    }
  }

  Future<void> stopClipPlayback() async {
    try {
      await _channel.invokeMethod<bool>('stopPcmClip');
    } on MissingPluginException {
      // Bỏ qua
    } on PlatformException {
      // Bỏ qua
    }
  }
}
