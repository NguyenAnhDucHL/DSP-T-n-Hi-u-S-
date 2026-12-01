import 'dart:async';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/network/http_api_client.dart';
import 'package:aec_mobile_app/data/api/dsp_api_client.dart';
import 'package:aec_mobile_app/data/api/dsp_ws_streaming_client.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository_impl.dart';
import 'package:aec_mobile_app/data/services/dsp_lan_discovery_service.dart';
import 'package:aec_mobile_app/data/services/lan_call_socket_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_controller.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_controller.dart';

/// Gói Dependency tập trung đã được lắp ráp bởi `AppBootstrap`.
class AppDependencies {
  const AppDependencies({
    required this.config,
    required this.repository,
    required this.studioController,
    required this.liveController,
    required this.lanCallController,
  });

  final AppConfig config;
  final AecRepository repository;
  final AecStudioController studioController;
  final LiveHardwareController liveController;
  final LanCallController lanCallController;
}

/// Khởi tạo tập trung các dịch vụ và dependency của ứng dụng (`lib/app/bootstrap.dart`).
///
/// 100% Thin UI Client: Flutter chỉ kết nối tầng Python DSP Backend (`aec_dsp_backend`)
/// và Native Audio Channel, không mang lõi DSP hay runtime TFLite trên điện thoại.
class AppBootstrap {
  AppBootstrap._();

  static Future<AppDependencies> initialize({
    bool loadNativeCapabilities = true,
    bool autoConnectOnStart = true,
    AppConfig? customConfig,
    AecRepository? customRepository,
  }) async {
    final config = customConfig ?? AppConfig.defaults();
    final httpClient = HttpApiClient(appConfig: config);
    final nativeAudioService = NativeAudioChannelService(appConfig: config);
    final repository =
        customRepository ??
        AecRepositoryImpl(
          apiClient: DspApiClient(httpClient: httpClient),
          discoveryService: DspLanDiscoveryService(appConfig: config),
          nativeAudioService: nativeAudioService,
          appConfig: config,
        );

    final studioController = AecStudioController(
      repository: repository,
      appConfig: config,
    );

    if (autoConnectOnStart) {
      if (loadNativeCapabilities) {
        // Kết nối bất đồng bộ để mở UI tức thì không chặn khung hình đầu tiên
        unawaited(studioController.initialize());
      } else {
        await studioController.initialize();
      }
    }

    final liveController = LiveHardwareController(
      repository: repository,
      appConfig: config,
      wsClient: DspWsStreamingClient(appConfig: config),
    );
    if (loadNativeCapabilities) {
      await liveController.refreshCapabilities();
    }

    final lanCallController = LanCallController(
      nativeAudioService: nativeAudioService,
      socketService: LanCallSocketService(),
      appConfig: config,
      enableNativeMedia: loadNativeCapabilities,
    );

    return AppDependencies(
      config: config,
      repository: repository,
      studioController: studioController,
      liveController: liveController,
      lanCallController: lanCallController,
    );
  }
}
