import 'package:flutter_test/flutter_test.dart';

import 'package:aec_mobile_app/app/app.dart';
import 'package:aec_mobile_app/app/bootstrap.dart';
import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository_impl.dart';
import 'package:aec_mobile_app/data/services/aec_dsp_service.dart';
import 'package:aec_mobile_app/data/services/demo_signal_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

void main() {
  group('Data & Core DSP — AecRepositoryImpl (NLMS & PBFDAF)', () {
    test('NLMS & PBFDAF đạt ERLE > 10 dB, căn đúng trễ 25 ms và bảo toàn giọng nói đè', () {
      const sr = 16000;
      final config = AppConfig.defaults();
      final repo = AecRepositoryImpl(
        dspService: AecDspService(),
        demoService: DemoSignalService(),
        nativeAudioService: NativeAudioChannelService(appConfig: config),
      );

      final signals = repo.generateDemoSignals(
        sampleRate: sr,
        durationS: 3.5,
        delayMs: 25.0,
      );

      for (final engine in [AecEngineType.nlms, AecEngineType.pbfdaf]) {
        final cfg = AecConfig(
          sampleRate: sr,
          engine: engine,
          filterLength: 1024,
          stepSize: 0.30,
          enableAec: true,
          enableHighPass: true,
          enableDelayAlign: true,
          enableDtd: true,
          postFilterMode: PostFilterMode.wienerStft,
        );
        final res = repo.runDspPipeline(signals: signals, config: cfg);

        expect(
          (res.delaySamples - 400).abs(),
          lessThanOrEqualTo(30),
          reason: '${engine.code} sai lệch căn trễ: ${res.delaySamples}',
        );
        expect(
          res.erleDb,
          greaterThan(10.0),
          reason: '${engine.code} ERLE quá thấp: ${res.erleDb.toStringAsFixed(2)} dB',
        );

        final dtStart = (1.9 * sr).round();
        final dtEnd = (2.7 * sr).round();
        var nearPow = 0.0;
        var outPow = 0.0;
        for (var i = dtStart; i < dtEnd; i++) {
          nearPow += signals.sNear[i] * signals.sNear[i];
          outPow += res.eOut[i] * res.eOut[i];
        }
        expect(
          outPow,
          greaterThan(0.25 * nearPow),
          reason: '${engine.code} xóa mất giọng người nói gần trong đoạn Double-Talk',
        );
      }
    });

    test('PBFDAF hội tụ ổn định (ERLE > 10 dB) ngay cả ở bước học cao μ = 0.50 và 0.75', () {
      const sr = 16000;
      final config = AppConfig.defaults();
      final repo = AecRepositoryImpl(
        dspService: AecDspService(),
        demoService: DemoSignalService(),
        nativeAudioService: NativeAudioChannelService(appConfig: config),
      );
      final signals = repo.generateDemoSignals(
        sampleRate: sr,
        durationS: 3.5,
        delayMs: 25.0,
      );

      for (final mu in [0.15, 0.30, 0.50, 0.75]) {
        final res = repo.runDspPipeline(
          signals: signals,
          config: AecConfig(
            sampleRate: sr,
            engine: AecEngineType.pbfdaf,
            filterLength: 1024,
            stepSize: mu,
            enableAec: true,
            enableHighPass: true,
            enableDelayAlign: true,
            enableDtd: true,
            postFilterMode: PostFilterMode.wienerStft,
          ),
        );
        expect(
          res.erleDb,
          greaterThan(10.0),
          reason: 'PBFDAF mất ổn định ở μ = $mu: ERLE = ${res.erleDb.toStringAsFixed(2)} dB',
        );
      }
    });

    test('Neural-Hybrid AEC (PBFDAF + Neural RES TFLite) nạp model thật, đạt ERLE cao & giữ giọng nói đè', () {
      const sr = 16000;
      final dspService = AecDspService();
      final info = dspService.loadNeuralModelFromFile('assets/models/neural_res_aec.tflite');

      expect(
        info.isLoaded,
        isTrue,
        reason: 'Không nạp được mô hình TFLite: ${info.backendLabel} (${info.errorDetail})',
      );
      expect(info.modelSizeBytes, greaterThan(50 * 1024));

      final config = AppConfig.defaults();
      final repo = AecRepositoryImpl(
        dspService: dspService,
        demoService: DemoSignalService(),
        nativeAudioService: NativeAudioChannelService(appConfig: config),
      );
      final signals = repo.generateDemoSignals(
        sampleRate: sr,
        durationS: 3.5,
        delayMs: 25.0,
      );

      final resWiener = repo.runDspPipeline(
        signals: signals,
        config: const AecConfig(
          sampleRate: sr,
          engine: AecEngineType.pbfdaf,
          filterLength: 1024,
          stepSize: 0.30,
          postFilterMode: PostFilterMode.wienerStft,
        ),
      );
      final resNeural = repo.runDspPipeline(
        signals: signals,
        config: const AecConfig(
          sampleRate: sr,
          engine: AecEngineType.pbfdaf,
          filterLength: 1024,
          stepSize: 0.30,
          postFilterMode: PostFilterMode.neuralTflite,
        ),
      );

      expect(resNeural.postFilterBackend, startsWith('Neural TFLite'));
      expect(
        resNeural.erleDb,
        greaterThan(13.0),
        reason: 'Neural-Hybrid AEC ERLE quá thấp: ${resNeural.erleDb.toStringAsFixed(2)} dB',
      );
      expect(
        resNeural.erleDb,
        greaterThan(resWiener.erleDb),
        reason:
            'Neural RES (${resNeural.erleDb.toStringAsFixed(2)} dB) phải vượt trội hơn Wiener STFT (${resWiener.erleDb.toStringAsFixed(2)} dB)',
      );

      // Đo ERLE thuần trên đoạn chỉ có tiếng vang (0.4s..1.75s, trước khi nói đè)
      final stStart = (0.4 * sr).round();
      final stEnd = (1.75 * sr).round();
      var stInPow = 0.0;
      var stOutPow = 0.0;
      for (var i = stStart; i < stEnd; i++) {
        stInPow += resNeural.dMic[i] * resNeural.dMic[i];
        stOutPow += resNeural.eOut[i] * resNeural.eOut[i];
      }
      final pureSingleTalkErle = 10.0 * (stInPow > 0 && stOutPow > 0 ? (stInPow / stOutPow) : 1.0);
      expect(
        stInPow / (stOutPow + 1e-12),
        greaterThan(100.0), // > 20 dB suy giảm vang thuần
        reason: 'Suy giảm vang thuần của Neural RES phải > 20 dB (ratio=${pureSingleTalkErle.toStringAsFixed(1)})',
      );

      final dtStart = (1.9 * sr).round();
      final dtEnd = (2.7 * sr).round();
      var nearPow = 0.0;
      var outPow = 0.0;
      for (var i = dtStart; i < dtEnd; i++) {
        nearPow += signals.sNear[i] * signals.sNear[i];
        outPow += resNeural.eOut[i] * resNeural.eOut[i];
      }
      expect(
        outPow,
        greaterThan(0.25 * nearPow),
        reason: 'Neural RES làm mất giọng người nói gần trong đoạn Double-Talk!',
      );
      dspService.dispose();
    });
  });

  group('Presentation & AppShell — Feature-First Flutter UI', () {
    testWidgets('AppShell hiển thị DSP Studio và chuyển sang tab Live Hardware mượt mà',
        (tester) async {
      final deps = await AppBootstrap.initialize(loadNativeCapabilities: false);

      await tester.pumpWidget(AecMobileApp(dependencies: deps));
      await tester.pump();

      expect(deps.studioController.state.status, ScreenStatus.ready);
      expect(deps.studioController.state.result, isNotNull);
      expect(deps.studioController.state.result!.erleDb, greaterThan(10.0));
      expect(find.text('AEC Mobile Studio · DGT501'), findsOneWidget);
      expect(find.text('ERLE (giảm vang)'), findsOneWidget);

      // Chuyển sang tab Feature 2: Live Hardware AEC
      await tester.tap(find.text('Live Hardware'));
      await tester.pump();

      expect(find.text('Thông số Phần cứng Âm thanh'), findsOneWidget);
      expect(find.text('Điều khiển Audio Routing & Hardware AEC'), findsOneWidget);
    });
  });
}
