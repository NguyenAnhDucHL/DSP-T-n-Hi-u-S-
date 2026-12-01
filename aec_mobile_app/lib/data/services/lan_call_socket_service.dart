import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';

/// Giao thức đóng gói nhị phân đồng nhất 100% với Desktop Python (`lan_call_service.py`):
/// `[1 byte msgType][4 bytes uint32 big-endian length][payload]`
class LanPacketCodec {
  const LanPacketCodec._();

  static const int msgAudioPcm = 0x01;
  static const int msgVideoJpeg = 0x02;
  static const int msgControlJson = 0x03;
  static const int headerSize = 5;
  static const int maxPacketSize = 2 * 1024 * 1024;
  static const String discoveryProbe = 'DGT501_AEC_DISCOVER';

  static Uint8List encode(int msgType, Uint8List payload) {
    final out = Uint8List(headerSize + payload.length);
    final header = ByteData.sublistView(out, 0, headerSize);
    header.setUint8(0, msgType & 0xFF);
    header.setUint32(1, payload.length, Endian.big);
    out.setRange(headerSize, out.length, payload);
    return out;
  }

  static Uint8List encodeControlJson(Map<String, dynamic> map) {
    final bytes = Uint8List.fromList(utf8.encode(jsonEncode(map)));
    return encode(msgControlJson, bytes);
  }
}

/// Một gói tin đã giải mã hoàn chỉnh từ luồng TCP.
class LanDecodedPacket {
  const LanDecodedPacket({required this.msgType, required this.payload});

  final int msgType;
  final Uint8List payload;
}

/// Bộ tách gói tin tăng dần (streaming framing parser) xử lý mọi trường hợp TCP phân mảnh/gộp gói.
class LanPacketDecoder {
  final BytesBuilder _buffer = BytesBuilder(copy: false);

  List<LanDecodedPacket> addChunk(Uint8List chunk) {
    if (chunk.isNotEmpty) {
      _buffer.add(chunk);
    }

    final packets = <LanDecodedPacket>[];
    final data = _buffer.takeBytes();
    var offset = 0;

    while (data.length - offset >= LanPacketCodec.headerSize) {
      final header = ByteData.sublistView(data, offset, offset + LanPacketCodec.headerSize);
      final msgType = header.getUint8(0);
      final payloadLen = header.getUint32(1, Endian.big);

      if (payloadLen > LanPacketCodec.maxPacketSize) {
        // Gói lỗi định dạng: xóa bộ đệm để tự phục hồi
        offset = data.length;
        break;
      }

      final frameTotal = LanPacketCodec.headerSize + payloadLen;
      if (data.length - offset < frameTotal) {
        break;
      }

      final payload = Uint8List.fromList(
        data.sublist(offset + LanPacketCodec.headerSize, offset + frameTotal),
      );
      packets.add(LanDecodedPacket(msgType: msgType, payload: payload));
      offset += frameTotal;
    }

    if (offset < data.length) {
      _buffer.add(data.sublist(offset));
    }

    return packets;
  }

  void clear() {
    _buffer.clear();
  }
}

/// Dịch vụ kết nối TCP + UDP Discovery để gọi Video/Thoại LAN với Desktop Python.
class LanCallSocketService {
  Socket? _socket;
  StreamSubscription<Uint8List>? _socketSub;
  final LanPacketDecoder _decoder = LanPacketDecoder();

  final _audioController = StreamController<Uint8List>.broadcast();
  final _videoController = StreamController<Uint8List>.broadcast();
  final _controlController = StreamController<Map<String, dynamic>>.broadcast();
  final _disconnectController = StreamController<String>.broadcast();

  Stream<Uint8List> get onAudioReceived => _audioController.stream;
  Stream<Uint8List> get onVideoReceived => _videoController.stream;
  Stream<Map<String, dynamic>> get onControlReceived => _controlController.stream;
  Stream<String> get onDisconnected => _disconnectController.stream;

  bool get isConnected => _socket != null;

  /// Quét tự động các máy tính đang mở phòng gọi Desktop AEC trong cùng mạng Wi-Fi LAN.
  Future<List<DiscoveredDesktop>> discoverDesktops({
    int discoveryPort = 8766,
    Duration timeout = const Duration(milliseconds: 1400),
  }) async {
    final found = <String, DiscoveredDesktop>{};
    RawDatagramSocket? udp;
    try {
      udp = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
      udp.broadcastEnabled = true;

      final sub = udp.listen((event) {
        if (event != RawSocketEvent.read) return;
        final dg = udp?.receive();
        if (dg == null) return;
        try {
          final parsed = jsonDecode(utf8.decode(dg.data));
          if (parsed is Map<String, dynamic> && parsed['app'] == 'DGT501_AEC_DESKTOP') {
            final host = (parsed['host']?.toString().isNotEmpty ?? false)
                ? parsed['host'].toString()
                : dg.address.address;
            final port = (parsed['port'] as num?)?.toInt() ?? 8765;
            final name = parsed['name']?.toString() ?? 'Desktop AEC';
            found['$host:$port'] = DiscoveredDesktop(host: host, port: port, name: name);
          }
        } catch (_) {
          // Bỏ qua gói UDP không đúng chuẩn
        }
      });

      final probeBytes = utf8.encode(LanPacketCodec.discoveryProbe);
      udp.send(probeBytes, InternetAddress('255.255.255.255'), discoveryPort);
      await Future<void>.delayed(const Duration(milliseconds: 350));
      udp.send(probeBytes, InternetAddress('255.255.255.255'), discoveryPort);

      await Future<void>.delayed(timeout);
      await sub.cancel();
    } catch (_) {
      // Mạng có thể chặn broadcast — người dùng vẫn nhập IP thủ công được
    } finally {
      udp?.close();
    }
    return found.values.toList();
  }

  /// Kết nối TCP tới máy chủ Desktop App (`host:port`) với `TCP_NODELAY`.
  Future<void> connect(
    String host,
    int port, {
    Duration timeout = const Duration(seconds: 4),
  }) async {
    await disconnect(notify: false);
    _decoder.clear();

    final sock = await Socket.connect(host, port, timeout: timeout);
    try {
      sock.setOption(SocketOption.tcpNoDelay, true);
    } catch (_) {
      // Một số nền tảng không cần set option này
    }
    _socket = sock;

    _socketSub = sock.listen(
      (Uint8List chunk) {
        final packets = _decoder.addChunk(chunk);
        for (final pkt in packets) {
          if (pkt.msgType == LanPacketCodec.msgAudioPcm) {
            _audioController.add(pkt.payload);
          } else if (pkt.msgType == LanPacketCodec.msgVideoJpeg) {
            _videoController.add(pkt.payload);
          } else if (pkt.msgType == LanPacketCodec.msgControlJson) {
            try {
              final decoded = jsonDecode(utf8.decode(pkt.payload));
              if (decoded is Map<String, dynamic>) {
                _controlController.add(decoded);
              }
            } catch (_) {}
          }
        }
      },
      onError: (Object error) {
        _handleRemoteClose('Mất kết nối mạng LAN: $error');
      },
      onDone: () {
        _handleRemoteClose('Desktop đã đóng phòng gọi LAN.');
      },
      cancelOnError: true,
    );
  }

  void sendAudioPcm(Uint8List pcmBytes) {
    final sock = _socket;
    if (sock == null || pcmBytes.isEmpty) return;
    try {
      sock.add(LanPacketCodec.encode(LanPacketCodec.msgAudioPcm, pcmBytes));
    } catch (_) {
      _handleRemoteClose('Không gửi được gói âm thanh tới Desktop.');
    }
  }

  void sendVideoJpeg(Uint8List jpegBytes) {
    final sock = _socket;
    if (sock == null || jpegBytes.isEmpty) return;
    try {
      sock.add(LanPacketCodec.encode(LanPacketCodec.msgVideoJpeg, jpegBytes));
    } catch (_) {
      // Bỏ qua frame video lỗi
    }
  }

  void sendControlJson(Map<String, dynamic> map) {
    final sock = _socket;
    if (sock == null) return;
    try {
      sock.add(LanPacketCodec.encodeControlJson(map));
    } catch (_) {}
  }

  Future<void> disconnect({bool notify = false, bool sendBye = false}) async {
    final sub = _socketSub;
    final sock = _socket;
    _socketSub = null;
    _socket = null;
    _decoder.clear();

    if (sendBye && sock != null) {
      try {
        sock.add(
          LanPacketCodec.encodeControlJson(const <String, dynamic>{
            'type': 'bye',
            'reason': 'user_hangup',
          }),
        );
        await sock.flush().timeout(const Duration(milliseconds: 120));
      } catch (_) {}
    }

    await sub?.cancel();
    try {
      sock?.destroy();
    } catch (_) {}

    if (notify) {
      _disconnectController.add('Đã ngắt cuộc gọi LAN.');
    }
  }

  void _handleRemoteClose(String reason) {
    if (_socket == null) return;
    final sock = _socket;
    _socket = null;
    _socketSub?.cancel();
    _socketSub = null;
    _decoder.clear();
    try {
      sock?.destroy();
    } catch (_) {}
    _disconnectController.add(reason);
  }

  Future<void> dispose() async {
    await disconnect(notify: false);
    await _audioController.close();
    await _videoController.close();
    await _controlController.close();
    await _disconnectController.close();
  }
}
