import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aec_mobile_app/app/app.dart';
import 'package:aec_mobile_app/app/bootstrap.dart';
import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/core/network/http_api_client.dart';
import 'package:aec_mobile_app/core/network/pcm_audio_codec.dart';
import 'package:aec_mobile_app/core/network/ws_aec_frame_codec.dart';
import 'package:aec_mobile_app/data/api/dsp_api_client.dart';
import 'package:aec_mobile_app/data/api/dsp_ws_streaming_client.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository.dart';
import 'package:aec_mobile_app/data/repositories/aec_repository_impl.dart';
import 'package:aec_mobile_app/data/services/dsp_lan_discovery_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

T _unwrap<T>(AppResult<T> res) {
  return switch (res) {
    AppSuccess(:final data) => data,
    AppError(:final failure) => throw StateError(failure.message),
  };
}

class _StubThinClientRepository implements AecRepository {
  PythonBackendStatus _status = const PythonBackendStatus.disconnected();

  @override
  PythonBackendStatus get pythonBackendStatus => _status;

  @override
  Future<List<DiscoveredDspServer>> discoverPythonBackends() async =>
      const <DiscoveredDspServer>[];

  @override
  Future<AppResult<PythonBackendStatus>> connectPythonBackend({
    required String host,
    required int port,
  }) async {
    _status = PythonBackendStatus(
      connected: true,
      host: host,
      port: port,
      hostname: 'cloud-dsp-stub',
      neuralReady: true,
      neuralBackend: 'Neural TFLite · LiteRT',
      neuralModelBytes: 312560,
      engines: const <String>['PBFDAF', 'NLMS'],
      roundTripMs: 32.0,
    );
    return AppSuccess(_status);
  }

  @override
  Future<AppResult<DemoAudioSignals>> generateDemoSignals({
    int sampleRate = 16000,
    double durationS = 3.5,
    double delayMs = 25.0,
  }) async {
    final n = 1024;
    return AppSuccess(
      DemoAudioSignals(
        xFar: Float64List(n),
        dMic: Float64List(n),
        sNear: Float64List(n),
      ),
    );
  }

  @override
  Future<AppResult<AecResult>> runDspPipeline({
    required DemoAudioSignals signals,
    required AecConfig config,
  }) async {
    final n = signals.dMic.length;
    return AppSuccess(
      AecResult(
        xFar: signals.xFar,
        dMic: signals.dMic,
        eOut: Float64List(n),
        yHat: Float64List(n),
        dtdMask: List<bool>.filled(n, false),
        delaySamples: 400,
        erleDb: 18.75,
        dtdRatioPct: 21.5,
        elapsedMs: 120.0,
        postFilterBackend: 'Neural TFLite · LiteRT',
        postFilterMs: 95.0,
        executionOrigin: 'Python DSP (cloud-dsp-stub · https://dsp.example.com/aec-dsp)',
        erleCurveDb: const <double>[6.0, 14.5, 18.75],
      ),
    );
  }

  @override
  Stream<Uint8List> get liveMicPcmStream => const Stream<Uint8List>.empty();

  @override
  Future<AppResult<bool>> startLiveProbeRecording({
    required Float64List probeSignal,
    bool speakerphone = true,
  }) async => const AppSuccess(true);

  @override
  Future<AppResult<Float64List>> stopLiveProbeRecording() async =>
      AppSuccess(Float64List(0));

  @override
  Future<AppResult<bool>> playAudioSignal(
    Float64List signal, {
    bool speakerphone = true,
  }) async => const AppSuccess(true);

  @override
  Future<void> stopAudioPlayback() async {}

  @override
  Future<NativeAecCapabilities> getHardwareCapabilities() async =>
      NativeAecCapabilities.fallback;

  @override
  Future<bool> setAudioRoute(AudioRouteType route) async => true;

  @override
  Future<AppResult<bool>> startHardwareLoopback({
    required bool enableAec,
    required bool enableNs,
    required AudioRouteType route,
  }) async => const AppSuccess(true);

  @override
  Future<void> stopHardwareLoopback() async {}
}

void main() {
  group('Pure Thin Client — HttpApiClient, DspApiClient & AecRepositoryImpl', () {
    test('buildEndpointUri & buildWebSocketUri hỗ trợ chuẩn Cloud subpath, HTTPS URL và IP:Port LAN', () {
      expect(
        HttpApiClient.buildEndpointUri(
          hostOrUrl: 'http://dsp.example.com/aec-dsp',
          port: 80,
          path: '/api/v1/health',
        ).toString(),
        'http://dsp.example.com/aec-dsp/api/v1/health',
      );
      expect(
        HttpApiClient.buildEndpointUri(
          hostOrUrl: 'https://aec-dsp.example.com/',
          port: 443,
          path: '/api/v1/aec/process',
        ).toString(),
        'https://aec-dsp.example.com/api/v1/aec/process',
      );
      expect(
        HttpApiClient.buildEndpointUri(
          hostOrUrl: '192.168.0.104',
          port: 8780,
          path: '/api/v1/health',
        ).toString(),
        'http://192.168.0.104:8780/api/v1/health',
      );
      expect(
        HttpApiClient.buildWebSocketUri(
          hostOrUrl: 'https://aec-dsp.example.com/aec-dsp',
          port: 443,
        ).toString(),
        'wss://aec-dsp.example.com/aec-dsp/api/v1/ws/stream-aec',
      );
    });

    test('PCM16 Base64 & Bit-packed DTD Mask codec khớp bit với Python backend', () {
      final original = Float64List.fromList(<double>[
        -0.95,
        -0.5,
        0.0,
        0.25,
        0.75,
        0.99,
      ]);
      final encoded = PcmAudioCodec.encodePcm16Base64(original);
      final restored = PcmAudioCodec.decodePcm16Base64(encoded);
      expect(restored.length, original.length);
      for (var i = 0; i < original.length; i++) {
        expect((restored[i] - original[i]).abs(), lessThan(1e-3));
      }

      // Byte 0b00101011 = 0x2B -> bits [1, 1, 0, 1, 0, 1, 0, 0] (LSB-first)
      final maskB64 = base64Encode(Uint8List.fromList(<int>[0x2B, 0x01]));
      final mask = PcmAudioCodec.decodeBoolMaskBase64(maskB64, 9);
      expect(mask, <bool>[true, true, false, true, false, true, false, false, true]);
    });

    test('AecRepositoryImpl gọi HTTP API đầy đủ (/health, /demo/generate, /aec/process)', () async {
      final prevOverrides = HttpOverrides.current;
      HttpOverrides.global = null;
      addTearDown(() => HttpOverrides.global = prevOverrides);

      final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      addTearDown(() => server.close(force: true));

      final demoSignal = Float64List.fromList(
        List<double>.generate(512, (i) => 0.4 * ((i % 16) / 16.0 - 0.5)),
      );
      final demoB64 = PcmAudioCodec.encodePcm16Base64(demoSignal);
      final cleanB64 = PcmAudioCodec.encodePcm16Base64(Float64List(512));
      final maskB64 = base64Encode(Uint8List(64));

      server.listen((req) async {
        final path = req.uri.path;
        req.response.headers.contentType = ContentType.json;
        if (path == '/aec-dsp/api/v1/health') {
          req.response.write(
            jsonEncode(<String, dynamic>{
              'status': 'ok',
              'service': 'dgt501_python_dsp_backend',
              'version': '1.0.0',
              'hostname': 'cloud-dsp-test',
              'lan_ips': <String>['127.0.0.1'],
              'http_port': server.port,
              'discovery_port': 8781,
              'engines': <String>['PBFDAF', 'NLMS'],
              'postfilter_modes': <String>['neural_tflite', 'wiener_stft', 'off'],
              'neural_ready': true,
              'neural_backend': 'Neural TFLite · LiteRT',
              'neural_model_bytes': 312560,
            }),
          );
        } else if (path == '/aec-dsp/api/v1/demo/generate') {
          req.response.write(
            jsonEncode(<String, dynamic>{
              'sample_rate': 16000,
              'num_samples': 512,
              'x_far_pcm16_b64': demoB64,
              'd_mic_pcm16_b64': demoB64,
              's_near_pcm16_b64': cleanB64,
            }),
          );
        } else if (path == '/aec-dsp/api/v1/aec/process') {
          req.response.write(
            jsonEncode(<String, dynamic>{
              'sample_rate': 16000,
              'num_samples': 512,
              'x_far_pcm16_b64': demoB64,
              'd_mic_pcm16_b64': demoB64,
              'e_out_pcm16_b64': cleanB64,
              'y_hat_pcm16_b64': demoB64,
              'dtd_mask_bits_b64': maskB64,
              'delay_samples': 406,
              'erle_db': 14.53,
              'dtd_ratio_pct': 27.8,
              'elapsed_ms': 336.7,
              'postfilter_backend': 'Neural TFLite · LiteRT',
              'postfilter_ms': 310.0,
              'execution_host': 'cloud-dsp-test',
              'erle_curve_db': <double>[4.5, 12.1, 14.53],
            }),
          );
        } else {
          req.response.statusCode = 404;
          req.response.write(jsonEncode(<String, dynamic>{'detail': 'Not found'}));
        }
        await req.response.close();
      });

      final baseUrl = 'http://127.0.0.1:${server.port}/aec-dsp';
      final cfg = AppConfig(
        defaultDspApiHost: baseUrl,
        defaultDspApiPort: server.port,
      );
      final repo = AecRepositoryImpl(
        apiClient: DspApiClient(httpClient: HttpApiClient(appConfig: cfg)),
        discoveryService: DspLanDiscoveryService(appConfig: cfg),
        nativeAudioService: NativeAudioChannelService(appConfig: cfg),
        appConfig: cfg,
      );

      final health = _unwrap(
        await repo.connectPythonBackend(host: baseUrl, port: server.port),
      );
      expect(health.connected, isTrue);
      expect(health.hostname, 'cloud-dsp-test');
      expect(health.neuralReady, isTrue);

      final signals = _unwrap(await repo.generateDemoSignals());
      expect(signals.xFar.length, 512);

      final proc = _unwrap(
        await repo.runDspPipeline(
          signals: signals,
          config: const AecConfig(),
        ),
      );
      expect(proc.erleDb, closeTo(14.53, 1e-6));
      expect(proc.delaySamples, 406);
      expect(proc.executionOrigin, contains('Python DSP'));
      expect(proc.postFilterBackend, 'Neural TFLite · LiteRT');
      expect(proc.erleCurveDb, <double>[4.5, 12.1, 14.53]);
    });

    test('Trả AppError minh bạch khi không kết nối được Python Backend', () async {
      const cfg = AppConfig(
        defaultDspApiHost: '127.0.0.1',
        defaultDspApiPort: 1,
      );
      final repo = AecRepositoryImpl(
        apiClient: DspApiClient(httpClient: HttpApiClient(appConfig: cfg)),
        discoveryService: DspLanDiscoveryService(appConfig: cfg),
        nativeAudioService: NativeAudioChannelService(appConfig: cfg),
        appConfig: cfg,
      );

      final res = await repo.generateDemoSignals();
      expect(res, isA<AppError<DemoAudioSignals>>());
    });

    test('WsAecFrameCodec & DspWsStreamingClient truyền khung nhị phân 16 ms qua WebSocket', () async {
      final prevOverrides = HttpOverrides.current;
      HttpOverrides.global = null;
      addTearDown(() => HttpOverrides.global = prevOverrides);

      final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      addTearDown(() => server.close(force: true));

      Map<String, dynamic>? receivedConfig;
      server.listen((HttpRequest req) async {
        if (req.uri.path == '/aec-dsp/api/v1/ws/stream-aec' &&
            WebSocketTransformer.isUpgradeRequest(req)) {
          final ws = await WebSocketTransformer.upgrade(req);
          ws.listen((dynamic message) {
            if (message is String) {
              receivedConfig = jsonDecode(message) as Map<String, dynamic>;
            } else if (message is List<int>) {
              final inBytes = Uint8List.fromList(message);
              final inView = ByteData.sublistView(inBytes);
              final seq = inView.getUint32(0, Endian.big);
              final nSamples = inView.getUint16(4, Endian.big);

              final outBytes = Uint8List(WsAecFrameCodec.outHeaderBytes + nSamples * 2);
              final outView = ByteData.sublistView(outBytes);
              outView.setUint32(0, seq, Endian.big);
              outView.setUint8(4, 1); // dtdActive = true
              outView.setFloat32(5, 19.25, Endian.big);
              for (var i = 0; i < nSamples; i++) {
                outView.setInt16(9 + i * 2, 8192, Endian.little);
              }
              ws.add(outBytes);
            }
          });
        } else {
          req.response.statusCode = 404;
          await req.response.close();
        }
      });

      final hostUrl = 'http://127.0.0.1:${server.port}/aec-dsp';
      final wsClient = DspWsStreamingClient(
        appConfig: AppConfig(
          defaultDspApiHost: hostUrl,
          defaultDspApiPort: server.port,
          dspApiKey: 'secret-token',
        ),
      );
      addTearDown(wsClient.dispose);

      final nextFrame = wsClient.onFrameReceived.first;
      final wsUri = await wsClient.connect(hostOrUrl: hostUrl, port: server.port);
      expect(wsUri.toString(), 'ws://127.0.0.1:${server.port}/aec-dsp/api/v1/ws/stream-aec');
      expect(wsClient.isConnected, isTrue);

      wsClient.updateParams(enableAec: true, enableDtd: true, stepSize: 0.45);
      final xFar = Float64List.fromList(List<double>.filled(256, 0.5));
      final dMic = Float64List.fromList(List<double>.filled(256, -0.25));
      wsClient.sendAudioBlock(xFar, dMic);

      final out = await nextFrame.timeout(const Duration(seconds: 3));
      expect(out.seqId, 1);
      expect(out.dtdActive, isTrue);
      expect(out.erleDb, closeTo(19.25, 1e-3));
      expect(out.eOut.length, 256);
      expect(out.eOut.first, closeTo(0.25, 1e-3));
      expect(receivedConfig?['type'], 'config');
      expect(receivedConfig?['step_size'], 0.45);
    });
  });

  group('Presentation & AppShell — Pure Thin Client Flutter UI', () {
    testWidgets('AppShell hiển thị Python Backend Card, chỉ số ERLE từ Cloud và chuyển tab mượt mà',
        (tester) async {
      final deps = await AppBootstrap.initialize(
        loadNativeCapabilities: false,
        autoConnectOnStart: true,
        customRepository: _StubThinClientRepository(),
      );

      await tester.pumpWidget(AecMobileApp(dependencies: deps));
      await tester.pump();

      expect(deps.studioController.state.status, ScreenStatus.ready);
      expect(deps.studioController.state.pythonBackendStatus.connected, isTrue);
      expect(deps.studioController.state.result, isNotNull);
      expect(deps.studioController.state.lastUpdatedAt, isNotNull);
      expect(deps.studioController.state.result!.erleDb, closeTo(18.75, 1e-6));
      expect(find.text('AEC Mobile Studio · DGT501'), findsOneWidget);
      expect(find.text('Python DSP Backend (Thin Client)'), findsOneWidget);
      expect(find.text('ERLE (giảm vang)'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.textContaining('Cập nhật biểu đồ:'),
        200,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.textContaining('Cập nhật biểu đồ:'), findsOneWidget);
      expect(find.textContaining('Thời lượng tín hiệu:'), findsOneWidget);

      await tester.tap(find.text('Live Hardware'));
      await tester.pump();

      expect(find.text('Thông số Phần cứng Âm thanh'), findsOneWidget);
      expect(find.text('Điều khiển Audio Routing & Hardware AEC'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.text('Cloud Binary WebSocket AEC (16 ms)'),
        200,
      );
      expect(find.text('Cloud Binary WebSocket AEC (16 ms)'), findsOneWidget);
    });
  });
}
