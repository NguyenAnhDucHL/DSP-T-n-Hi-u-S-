import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository_impl.dart';
import 'package:aec_mobile_app/data/services/aec_dsp_service.dart';
import 'package:aec_mobile_app/data/services/demo_signal_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/aec_studio/application/aec_studio_controller.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_controller.dart';

/// Gói Dependency tập trung đã được lắp ráp bởi `AppBootstrap`.
class AppDependencies {
  const AppDependencies({
    required this.config,
    required this.repository,
    required this.studioController,
    required this.liveController,
  });

  final AppConfig config;
  final AecRepository repository;
  final AecStudioController studioController;
  final LiveHardwareController liveController;
}

/// Khởi tạo hệ thống theo chuẩn `lib/app/bootstrap.dart` của SourceCodeLeos.
class AppBootstrap {
  AppBootstrap._();

  static Future<AppDependencies> initialize({bool loadNativeCapabilities = true}) async {
    final config = AppConfig.defaults();
    final repository = AecRepositoryImpl(
      dspService: AecDspService(),
      demoService: DemoSignalService(),
      nativeAudioService: NativeAudioChannelService(appConfig: config),
    );

    final studioController = AecStudioController(
      repository: repository,
      appConfig: config,
    )..initialize();

    final liveController = LiveHardwareController(repository: repository);
    if (loadNativeCapabilities) {
      await liveController.refreshCapabilities();
    }

    return AppDependencies(
      config: config,
      repository: repository,
      studioController: studioController,
      liveController: liveController,
    );
  }
}
