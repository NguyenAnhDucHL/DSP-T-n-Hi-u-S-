import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/core/network/http_api_client.dart';
import 'package:aec_mobile_app/core/network/pcm_audio_codec.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Typed API Client cho dịch vụ `aec_dsp_backend` (`lib/data/api/dsp_api_client.dart`).
///
/// Chỉ chịu trách nhiệm khai báo các endpoint REST và ánh xạ JSON sang Domain Model;
/// toàn bộ phần giao vận HTTP, gắn header xác thực và bắt lỗi mạng nằm ở `HttpApiClient`.
class DspApiClient {
  const DspApiClient({required HttpApiClient httpClient})
    : _httpClient = httpClient;

  final HttpApiClient _httpClient;

  /// `GET /api/v1/health` — Kiểm tra trạng thái & năng lực phần cứng/LiteRT của Python DSP Backend.
  Future<AppResult<PythonBackendStatus>> getHealth({
    required String host,
    required int port,
    Duration timeout = const Duration(seconds: 6),
  }) async {
    final sw = Stopwatch()..start();
    final res = await _httpClient.getJson(
      hostOrUrl: host,
      port: port,
      path: '/api/v1/health',
      timeout: timeout,
    );
    sw.stop();

    final Uri? parsedUri = _tryBuildUri(host, port, '/api/v1/health');
    return switch (res) {
      AppSuccess(:final data) => AppSuccess(
        PythonBackendStatus(
          connected: data['status'] == 'ok',
          host: host.trim(),
          port: (parsedUri != null && parsedUri.hasPort)
              ? parsedUri.port
              : port,
          hostname:
              (data['hostname'] as String?) ?? (parsedUri?.host ?? host.trim()),
          neuralReady: (data['neural_ready'] as bool?) ?? false,
          neuralBackend:
              (data['neural_backend'] as String?) ?? 'Wiener STFT (Cổ điển)',
          neuralModelBytes: (data['neural_model_bytes'] as num?)?.toInt() ?? 0,
          engines: ((data['engines'] as List<dynamic>?) ?? const <dynamic>[])
              .map((e) => e.toString())
              .toList(growable: false),
          roundTripMs: sw.elapsedMicroseconds / 1000.0,
        ),
      ),
      AppError(:final failure) => AppError(failure),
    };
  }

  /// `POST /api/v1/demo/generate` — Gọi Python sinh bộ tín hiệu phòng vang & nói đè.
  Future<AppResult<DemoAudioSignals>> generateDemo({
    required String host,
    required int port,
    int sampleRate = 16000,
    double durationS = 3.5,
    double delayMs = 25.0,
    int seed = 42,
  }) async {
    final res = await _httpClient.postJson(
      hostOrUrl: host,
      port: port,
      path: '/api/v1/demo/generate',
      body: <String, dynamic>{
        'sample_rate': sampleRate,
        'duration_s': durationS,
        'delay_ms': delayMs,
        'seed': seed,
      },
      timeout: const Duration(seconds: 20),
    );

    return switch (res) {
      AppSuccess(:final data) => AppSuccess(
        DemoAudioSignals(
          xFar: PcmAudioCodec.decodePcm16Base64(
            (data['x_far_pcm16_b64'] as String?) ?? '',
          ),
          dMic: PcmAudioCodec.decodePcm16Base64(
            (data['d_mic_pcm16_b64'] as String?) ?? '',
          ),
          sNear: PcmAudioCodec.decodePcm16Base64(
            (data['s_near_pcm16_b64'] as String?) ?? '',
          ),
        ),
      ),
      AppError(:final failure) => AppError(failure),
    };
  }

  /// `POST /api/v1/aec/process` — Gửi cặp tín hiệu Loa & Micro lên Python chạy chuỗi Neural-Hybrid AEC.
  Future<AppResult<AecResult>> processAec({
    required String host,
    required int port,
    required DemoAudioSignals signals,
    required AecConfig config,
  }) async {
    final endpointLabel = HttpApiClient.formatEndpointLabel(host, port);
    final res = await _httpClient.postJson(
      hostOrUrl: host,
      port: port,
      path: '/api/v1/aec/process',
      body: <String, dynamic>{
        'x_far_pcm16_b64': PcmAudioCodec.encodePcm16Base64(signals.xFar),
        'd_mic_pcm16_b64': PcmAudioCodec.encodePcm16Base64(signals.dMic),
        'config': config.toApiJson(),
      },
      timeout: const Duration(seconds: 35),
    );

    return switch (res) {
      AppSuccess(:final data) => AppSuccess(
        _parseAecResult(data, endpoint: endpointLabel),
      ),
      AppError(:final failure) => AppError(failure),
    };
  }

  AecResult _parseAecResult(
    Map<String, dynamic> data, {
    required String endpoint,
  }) {
    final eOut = PcmAudioCodec.decodePcm16Base64(
      (data['e_out_pcm16_b64'] as String?) ?? '',
    );
    final numSamples = (data['num_samples'] as num?)?.toInt() ?? eOut.length;
    final execHost = (data['execution_host'] as String?) ?? endpoint;
    final curveRaw =
        (data['erle_curve_db'] as List<dynamic>?) ?? const <dynamic>[];
    final curve = curveRaw
        .map((v) => (v as num).toDouble())
        .toList(growable: false);

    return AecResult(
      xFar: PcmAudioCodec.decodePcm16Base64(
        (data['x_far_pcm16_b64'] as String?) ?? '',
      ),
      dMic: PcmAudioCodec.decodePcm16Base64(
        (data['d_mic_pcm16_b64'] as String?) ?? '',
      ),
      eOut: eOut,
      yHat: PcmAudioCodec.decodePcm16Base64(
        (data['y_hat_pcm16_b64'] as String?) ?? '',
      ),
      dtdMask: PcmAudioCodec.decodeBoolMaskBase64(
        (data['dtd_mask_bits_b64'] as String?) ?? '',
        numSamples,
      ),
      delaySamples: (data['delay_samples'] as num?)?.toInt() ?? 0,
      erleDb: (data['erle_db'] as num?)?.toDouble() ?? 0.0,
      dtdRatioPct: (data['dtd_ratio_pct'] as num?)?.toDouble() ?? 0.0,
      elapsedMs: (data['elapsed_ms'] as num?)?.toDouble() ?? 0.0,
      postFilterBackend:
          (data['postfilter_backend'] as String?) ?? 'Tắt hậu lọc',
      postFilterMs: (data['postfilter_ms'] as num?)?.toDouble() ?? 0.0,
      executionOrigin: 'Python DSP ($execHost · $endpoint)',
      erleCurveDb: curve,
    );
  }

  Uri? _tryBuildUri(String host, int port, String path) {
    try {
      return HttpApiClient.buildEndpointUri(
        hostOrUrl: host,
        port: port,
        path: path,
      );
    } catch (_) {
      return null;
    }
  }
}
