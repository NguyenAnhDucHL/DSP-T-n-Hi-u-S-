import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Data Service giao tiếp HTTP/HTTPS & UDP với tầng Python DSP Backend (`aec_dsp_backend`).
///
/// Hỗ trợ cả 2 môi trường triển khai thực tế:
/// 1. **Cloud Server HTTPS:** nhập thẳng `https://aec-dsp.your-domain.com` (hoặc gắn qua `--dart-define=DSP_API_URL=...`).
/// 2. **Wi-Fi LAN nội bộ:** nhập `192.168.x.x` + cổng `8780` hoặc bấm Quét LAN UDP (`8781`).
///
/// Không thực hiện bất kỳ phép toán DSP nào trên Dart.
class PythonDspApiService {
  PythonDspApiService({required AppConfig appConfig}) : _appConfig = appConfig;

  final AppConfig _appConfig;

  /// Chuẩn hóa linh hoạt URL Cloud (`https://...`), URL đầy đủ (`http://...`) hoặc `IP` + `port`.
  static Uri buildEndpointUri({
    required String hostOrUrl,
    required int port,
    required String path,
  }) {
    final cleanPath = path.startsWith('/') ? path : '/$path';
    final raw = hostOrUrl.trim();
    if (raw.isEmpty) {
      throw const FormatException(
        'Địa chỉ máy chủ Python DSP không được để trống.',
      );
    }

    if (raw.startsWith('http://') || raw.startsWith('https://')) {
      final base = Uri.parse(raw);
      if (base.host.isEmpty) {
        throw FormatException('URL máy chủ không hợp lệ: $raw');
      }
      final basePath = base.path.endsWith('/')
          ? base.path.substring(0, base.path.length - 1)
          : base.path;
      return base.replace(
        path: '$basePath$cleanPath',
        query: null,
        fragment: null,
      );
    }

    if (raw.contains(':')) {
      final base = Uri.parse('http://$raw');
      if (base.host.isEmpty) {
        throw FormatException('Địa chỉ host:port không hợp lệ: $raw');
      }
      return base.replace(path: cleanPath, query: null, fragment: null);
    }

    return Uri.http('$raw:$port', cleanPath);
  }

  /// Tạo URI kết nối Binary WebSocket (`/api/v1/ws/stream-aec`) bảo toàn đường dẫn reverse-proxy (`/aec-dsp`).
  static Uri buildWebSocketUri({
    required String hostOrUrl,
    required int port,
    String path = '/api/v1/ws/stream-aec',
  }) {
    final httpUri = buildEndpointUri(hostOrUrl: hostOrUrl, port: port, path: path);
    final wsScheme = httpUri.scheme == 'https' ? 'wss' : 'ws';
    return httpUri.replace(scheme: wsScheme);
  }

  /// Tạo nhãn gọn hiển thị endpoint thực tế (không in dư `:443` với HTTPS).
  static String formatEndpointLabel(String hostOrUrl, int port) {
    final raw = hostOrUrl.trim();
    if (raw.startsWith('http://') || raw.startsWith('https://')) {
      return raw.endsWith('/') ? raw.substring(0, raw.length - 1) : raw;
    }
    return raw.contains(':') ? raw : '$raw:$port';
  }

  /// Mã hóa mảng âm thanh `Float64List` trong `[-1.0, 1.0]` thành Base64 của PCM16 little-endian.
  static String encodePcm16Base64(Float64List samples) {
    final n = samples.length;
    if (n == 0) return '';
    final bytes = Uint8List(n * 2);
    final view = ByteData.sublistView(bytes);
    for (var i = 0; i < n; i++) {
      final clamped = samples[i].clamp(-1.0, 1.0);
      final v = (clamped * 32767.0).round().clamp(-32768, 32767);
      view.setInt16(i * 2, v, Endian.little);
    }
    return base64Encode(bytes);
  }

  /// Giải mã chuỗi Base64 PCM16 little-endian thành `Float64List` trong `[-1.0, 1.0]`.
  static Float64List decodePcm16Base64(String encoded) {
    if (encoded.isEmpty) return Float64List(0);
    final raw = base64Decode(encoded);
    final n = raw.length ~/ 2;
    final out = Float64List(n);
    final view = ByteData.sublistView(raw);
    for (var i = 0; i < n; i++) {
      out[i] = view.getInt16(i * 2, Endian.little) / 32768.0;
    }
    return out;
  }

  /// Giải mã mặt nạ DTD đóng gói bit (LSB-first, khớp `np.packbits(..., bitorder='little')`).
  static List<bool> decodeBoolMaskBase64(String encoded, int length) {
    if (length <= 0) return const <bool>[];
    if (encoded.isEmpty) return List<bool>.filled(length, false);
    final raw = base64Decode(encoded);
    final out = List<bool>.filled(length, false);
    for (var i = 0; i < length; i++) {
      final byteIdx = i >> 3;
      if (byteIdx >= raw.length) break;
      out[i] = ((raw[byteIdx] >> (i & 7)) & 1) != 0;
    }
    return out;
  }

  /// Tự động quét tìm máy chủ Python DSP Backend đang chạy trên cùng mạng Wi-Fi LAN (UDP 8781).
  Future<List<DiscoveredDspServer>> discoverServers({
    Duration timeout = const Duration(milliseconds: 1100),
  }) async {
    final found = <String, DiscoveredDspServer>{};
    RawDatagramSocket? socket;
    try {
      socket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
      socket.broadcastEnabled = true;

      final sub = socket.listen((event) {
        if (event != RawSocketEvent.read) return;
        final dg = socket?.receive();
        if (dg == null) return;
        try {
          final map = jsonDecode(utf8.decode(dg.data)) as Map<String, dynamic>;
          if (map['service'] != 'dgt501_python_dsp_backend') return;
          final host = dg.address.address;
          final port =
              (map['port'] as num?)?.toInt() ?? _appConfig.defaultDspApiPort;
          final key = '$host:$port';
          found[key] = DiscoveredDspServer(
            host: host,
            port: port,
            hostname: (map['hostname'] as String?) ?? host,
            neuralReady: (map['neural_ready'] as bool?) ?? false,
            neuralBackend: (map['neural_backend'] as String?) ?? '',
            neuralModelBytes: (map['neural_model_bytes'] as num?)?.toInt() ?? 0,
          );
        } catch (_) {}
      });

      final probeBytes = utf8.encode(_appConfig.dspDiscoveryProbe);
      final targets = <InternetAddress>[
        InternetAddress('255.255.255.255'),
        InternetAddress('127.0.0.1'),
      ];
      try {
        final ifaces = await NetworkInterface.list(
          type: InternetAddressType.IPv4,
          includeLoopback: false,
        );
        for (final iface in ifaces) {
          for (final addr in iface.addresses) {
            final parts = addr.address.split('.');
            if (parts.length == 4) {
              targets.add(
                InternetAddress('${parts[0]}.${parts[1]}.${parts[2]}.255'),
              );
            }
          }
        }
      } catch (_) {}

      for (final target in targets) {
        try {
          socket.send(probeBytes, target, _appConfig.dspDiscoveryPort);
        } catch (_) {}
      }

      await Future<void>.delayed(timeout);
      await sub.cancel();
    } catch (_) {
    } finally {
      socket?.close();
    }
    return found.values.toList(growable: false);
  }

  /// Kiểm tra sức khỏe và năng lực thực tế của Python DSP Backend (`GET /api/v1/health`).
  Future<AppResult<PythonBackendStatus>> checkHealth({
    required String host,
    required int port,
    Duration timeout = const Duration(seconds: 6),
  }) async {
    final Uri uri;
    try {
      uri = buildEndpointUri(
        hostOrUrl: host,
        port: port,
        path: '/api/v1/health',
      );
    } on FormatException catch (exc) {
      return AppError(AppFailure(code: 'INVALID_HOST', message: exc.message));
    }

    final sw = Stopwatch()..start();
    final res = await _requestJson(method: 'GET', uri: uri, timeout: timeout);
    sw.stop();

    return switch (res) {
      AppSuccess(:final data) => AppSuccess(
        PythonBackendStatus(
          connected: data['status'] == 'ok',
          host: host.trim(),
          port: uri.hasPort ? uri.port : port,
          hostname: (data['hostname'] as String?) ?? uri.host,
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

  /// Gọi Python sinh bộ tín hiệu phòng vang & nói đè (`POST /api/v1/demo/generate`).
  Future<AppResult<DemoAudioSignals>> generateDemo({
    required String host,
    required int port,
    int sampleRate = 16000,
    double durationS = 3.5,
    double delayMs = 25.0,
    int seed = 42,
  }) async {
    final Uri uri;
    try {
      uri = buildEndpointUri(
        hostOrUrl: host,
        port: port,
        path: '/api/v1/demo/generate',
      );
    } on FormatException catch (exc) {
      return AppError(AppFailure(code: 'INVALID_HOST', message: exc.message));
    }

    final res = await _requestJson(
      method: 'POST',
      uri: uri,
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
          xFar: decodePcm16Base64((data['x_far_pcm16_b64'] as String?) ?? ''),
          dMic: decodePcm16Base64((data['d_mic_pcm16_b64'] as String?) ?? ''),
          sNear: decodePcm16Base64((data['s_near_pcm16_b64'] as String?) ?? ''),
        ),
      ),
      AppError(:final failure) => AppError(failure),
    };
  }

  /// Gửi tín hiệu Loa & Micro lên Python chạy toàn bộ pipeline DSP (`POST /api/v1/aec/process`).
  Future<AppResult<AecResult>> processAec({
    required String host,
    required int port,
    required DemoAudioSignals signals,
    required AecConfig config,
  }) async {
    final Uri uri;
    try {
      uri = buildEndpointUri(
        hostOrUrl: host,
        port: port,
        path: '/api/v1/aec/process',
      );
    } on FormatException catch (exc) {
      return AppError(AppFailure(code: 'INVALID_HOST', message: exc.message));
    }

    final endpointLabel = formatEndpointLabel(host, port);
    final res = await _requestJson(
      method: 'POST',
      uri: uri,
      body: <String, dynamic>{
        'x_far_pcm16_b64': encodePcm16Base64(signals.xFar),
        'd_mic_pcm16_b64': encodePcm16Base64(signals.dMic),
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
    final eOut = decodePcm16Base64((data['e_out_pcm16_b64'] as String?) ?? '');
    final numSamples = (data['num_samples'] as num?)?.toInt() ?? eOut.length;
    final execHost = (data['execution_host'] as String?) ?? endpoint;
    final curveRaw =
        (data['erle_curve_db'] as List<dynamic>?) ?? const <dynamic>[];
    final curve = curveRaw
        .map((v) => (v as num).toDouble())
        .toList(growable: false);
    return AecResult(
      xFar: decodePcm16Base64((data['x_far_pcm16_b64'] as String?) ?? ''),
      dMic: decodePcm16Base64((data['d_mic_pcm16_b64'] as String?) ?? ''),
      eOut: eOut,
      yHat: decodePcm16Base64((data['y_hat_pcm16_b64'] as String?) ?? ''),
      dtdMask: decodeBoolMaskBase64(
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

  Future<AppResult<Map<String, dynamic>>> _requestJson({
    required String method,
    required Uri uri,
    Map<String, dynamic>? body,
    required Duration timeout,
  }) async {
    final client = HttpClient()..connectionTimeout = timeout;
    try {
      final HttpClientRequest req;
      if (method == 'GET') {
        req = await client.getUrl(uri).timeout(timeout);
      } else {
        req = await client.postUrl(uri).timeout(timeout);
      }
      req.headers.set(HttpHeaders.acceptHeader, 'application/json');
      final apiKey = _appConfig.dspApiKey.trim();
      if (apiKey.isNotEmpty) {
        req.headers.set('Token', apiKey);
      }
      if (body != null) {
        final payload = utf8.encode(jsonEncode(body));
        req.headers.contentType = ContentType.json;
        req.contentLength = payload.length;
        req.add(payload);
      }

      final resp = await req.close().timeout(timeout);
      final rawText = await resp
          .transform(utf8.decoder)
          .join()
          .timeout(timeout);

      if (resp.statusCode < 200 || resp.statusCode >= 300) {
        var detail = 'HTTP ${resp.statusCode}';
        try {
          final errMap = jsonDecode(rawText) as Map<String, dynamic>;
          if (errMap['detail'] != null) {
            detail = errMap['detail'].toString();
          }
        } catch (_) {}
        return AppError(
          AppFailure(
            code: 'HTTP_${resp.statusCode}',
            message: 'Máy chủ Python DSP trả lỗi: $detail',
          ),
        );
      }

      final parsed = jsonDecode(rawText);
      if (parsed is! Map<String, dynamic>) {
        return const AppError(
          AppFailure(
            code: 'INVALID_JSON',
            message:
                'Phản hồi từ Python DSP Backend không đúng định dạng JSON.',
          ),
        );
      }
      return AppSuccess(parsed);
    } on TimeoutException {
      return AppError(
        AppFailure(
          code: 'TIMEOUT',
          message:
              'Hết thời gian kết nối tới Python DSP Backend (${uri.origin}). Kiểm tra Wi-Fi/Cloud URL hoặc chạy python3 -m aec_dsp_backend.main.',
        ),
      );
    } on SocketException catch (exc) {
      return AppError(
        AppFailure(
          code: 'NETWORK_ERROR',
          message:
              'Không kết nối được Python DSP Backend (${uri.origin}): ${exc.message}.',
        ),
      );
    } catch (exc) {
      return AppError(
        AppFailure(
          code: 'API_ERROR',
          message: 'Lỗi gọi Python DSP Backend: $exc',
        ),
      );
    } finally {
      client.close(force: true);
    }
  }
}
