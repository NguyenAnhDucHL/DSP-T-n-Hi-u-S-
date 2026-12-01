import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/network/http_api_client.dart';
import 'package:aec_mobile_app/core/network/ws_aec_frame_codec.dart';

/// Client Binary WebSocket thời gian thực kết nối `/api/v1/ws/stream-aec` (`lib/data/api/dsp_ws_streaming_client.dart`).
class DspWsStreamingClient {
  DspWsStreamingClient({required AppConfig appConfig}) : _appConfig = appConfig;

  final AppConfig _appConfig;
  WebSocket? _socket;
  StreamSubscription<dynamic>? _sub;
  int _seqId = 0;

  final StreamController<WsAecOutFrame> _frameController =
      StreamController<WsAecOutFrame>.broadcast();
  final StreamController<String> _disconnectController =
      StreamController<String>.broadcast();

  Stream<WsAecOutFrame> get onFrameReceived => _frameController.stream;
  Stream<String> get onDisconnected => _disconnectController.stream;
  bool get isConnected =>
      _socket != null && _socket!.readyState == WebSocket.open;

  Future<Uri> connect({
    required String hostOrUrl,
    required int port,
    Duration timeout = const Duration(seconds: 6),
  }) async {
    await close();
    final wsUri = HttpApiClient.buildWebSocketUri(
      hostOrUrl: hostOrUrl,
      port: port,
    );
    final headers = <String, dynamic>{};
    final apiKey = _appConfig.dspApiKey.trim();
    if (apiKey.isNotEmpty) {
      headers['Token'] = apiKey;
    }

    final ws = await WebSocket.connect(
      wsUri.toString(),
      headers: headers.isEmpty ? null : headers,
    ).timeout(timeout);
    _socket = ws;
    _seqId = 0;

    _sub = ws.listen(
      (dynamic event) {
        if (event is List<int>) {
          final bytes = event is Uint8List ? event : Uint8List.fromList(event);
          try {
            _frameController.add(WsAecFrameCodec.decodeBinaryOut(bytes));
          } catch (_) {}
        }
      },
      onError: (Object err) {
        _disconnectController.add('Lỗi luồng WebSocket DSP: $err');
        unawaited(close());
      },
      onDone: () {
        if (_socket != null) {
          _disconnectController.add('Phiên WebSocket DSP đã đóng.');
          unawaited(close());
        }
      },
      cancelOnError: true,
    );

    return wsUri;
  }

  void updateParams({
    bool? enableAec,
    bool? enableHighpass,
    bool? enableDtd,
    bool? enablePostfilter,
    double? stepSize,
    int? filterLength,
  }) {
    final ws = _socket;
    if (ws == null || ws.readyState != WebSocket.open) return;
    final payload = <String, dynamic>{
      'type': 'config',
      'enable_aec': ?enableAec,
      'enable_highpass': ?enableHighpass,
      'enable_dtd': ?enableDtd,
      'enable_postfilter': ?enablePostfilter,
      'step_size': ?stepSize,
      'filter_length': ?filterLength,
    };
    ws.add(jsonEncode(payload));
  }

  void resetFilter() {
    final ws = _socket;
    if (ws == null || ws.readyState != WebSocket.open) return;
    ws.add(jsonEncode(const <String, String>{'type': 'reset'}));
  }

  void sendAudioBlock(Float64List xFar, Float64List dMic) {
    final ws = _socket;
    if (ws == null || ws.readyState != WebSocket.open) return;
    _seqId = (_seqId + 1) & 0xFFFFFFFF;
    ws.add(WsAecFrameCodec.encodeBinaryIn(_seqId, xFar, dMic));
  }

  Future<void> close() async {
    final sub = _sub;
    _sub = null;
    final ws = _socket;
    _socket = null;
    await sub?.cancel();
    if (ws != null) {
      try {
        await ws.close();
      } catch (_) {}
    }
  }

  Future<void> dispose() async {
    await close();
    await _frameController.close();
    await _disconnectController.close();
  }
}
