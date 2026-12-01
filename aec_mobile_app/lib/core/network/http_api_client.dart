import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';

/// Class bọc tầng giao vận HTTP/HTTPS dùng chung (`lib/core/network/http_api_client.dart`).
///
/// Chịu trách nhiệm tập trung cho mọi lời gọi REST ra service ngoài:
/// - Chuẩn hóa URL Cloud (`https://...`), subpath reverse-proxy (`http://host/subpath`) và `IP:Port`.
/// - Tự động gắn header chung (`Accept: application/json`, `Token: <DSP_API_KEY>` khi cấu hình).
/// - Quản lý timeout và ánh xạ mọi lỗi mạng/HTTP/JSON về kiểu an toàn `AppResult<Map<String, dynamic>>`.
class HttpApiClient {
  const HttpApiClient({
    required AppConfig appConfig,
    this.defaultTimeout = const Duration(seconds: 20),
  }) : _appConfig = appConfig;

  final AppConfig _appConfig;
  final Duration defaultTimeout;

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

  /// Tạo URI kết nối WebSocket (`ws://` / `wss://`) bảo toàn subpath reverse-proxy.
  static Uri buildWebSocketUri({
    required String hostOrUrl,
    required int port,
    String path = '/api/v1/ws/stream-aec',
  }) {
    final httpUri = buildEndpointUri(
      hostOrUrl: hostOrUrl,
      port: port,
      path: path,
    );
    final wsScheme = httpUri.scheme == 'https' ? 'wss' : 'ws';
    return httpUri.replace(scheme: wsScheme);
  }

  /// Tạo nhãn gọn hiển thị endpoint (không in dư `:443` với HTTPS).
  static String formatEndpointLabel(String hostOrUrl, int port) {
    final raw = hostOrUrl.trim();
    if (raw.startsWith('http://') || raw.startsWith('https://')) {
      return raw.endsWith('/') ? raw.substring(0, raw.length - 1) : raw;
    }
    return raw.contains(':') ? raw : '$raw:$port';
  }

  /// Gửi yêu cầu `GET` trả về đối tượng JSON đã kiểm tra hợp lệ.
  Future<AppResult<Map<String, dynamic>>> getJson({
    required String hostOrUrl,
    required int port,
    required String path,
    Duration? timeout,
  }) {
    return _sendJson(
      method: 'GET',
      hostOrUrl: hostOrUrl,
      port: port,
      path: path,
      timeout: timeout ?? defaultTimeout,
    );
  }

  /// Gửi yêu cầu `POST` kèm payload JSON và nhận về đối tượng JSON đã kiểm tra hợp lệ.
  Future<AppResult<Map<String, dynamic>>> postJson({
    required String hostOrUrl,
    required int port,
    required String path,
    required Map<String, dynamic> body,
    Duration? timeout,
  }) {
    return _sendJson(
      method: 'POST',
      hostOrUrl: hostOrUrl,
      port: port,
      path: path,
      body: body,
      timeout: timeout ?? defaultTimeout,
    );
  }

  Future<AppResult<Map<String, dynamic>>> _sendJson({
    required String method,
    required String hostOrUrl,
    required int port,
    required String path,
    Map<String, dynamic>? body,
    required Duration timeout,
  }) async {
    final Uri uri;
    try {
      uri = buildEndpointUri(hostOrUrl: hostOrUrl, port: port, path: path);
    } on FormatException catch (exc) {
      return AppError(AppFailure(code: 'INVALID_HOST', message: exc.message));
    }

    final client = HttpClient()..connectionTimeout = timeout;
    try {
      final HttpClientRequest req;
      if (method == 'GET') {
        req = await client.getUrl(uri).timeout(timeout);
      } else {
        req = await client.postUrl(uri).timeout(timeout);
      }

      _applyDefaultHeaders(req);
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

  void _applyDefaultHeaders(HttpClientRequest req) {
    req.headers.set(HttpHeaders.acceptHeader, 'application/json');
    final apiKey = _appConfig.dspApiKey.trim();
    if (apiKey.isNotEmpty) {
      req.headers.set('Token', apiKey);
    }
  }
}
