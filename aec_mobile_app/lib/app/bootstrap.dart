import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository_impl.dart';
import 'package:aec_mobile_app/data/services/aec_dsp_service.dart';
import 'package:aec_mobile_app/data/services/demo_signal_service.dart';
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

/// Khởi tạo hệ thống theo chuẩn `lib/app/bootstrap.dart` của SourceCodeLeos.
class AppBootstrap {
  AppBootstrap._();

  static Future<AppDependencies> initialize({bool loadNativeCapabilities = true}) async {
    final config = AppConfig.defaults();
    final nativeAudioService = NativeAudioChannelService(appConfig: config);
    final repository = AecRepositoryImpl(
      dspService: AecDspService(),
      demoService: DemoSignalService(),
      nativeAudioService: nativeAudioService,
    );

    if (loadNativeCapabilities) {
      await repository.initializeNeuralPostFilter();
    }

    final studioController = AecStudioController(
      repository: repository,
      appConfig: config,
    )..initialize();

    final liveController = LiveHardwareController(repository: repository);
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
