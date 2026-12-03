import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/foundation.dart' show debugPrint, visibleForTesting;

import 'package:aec_mobile_app/core/network/http_api_client.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';

/// Giao thức đóng gói nhị phân đồng nhất 100% với Desktop Python (`lan_call_service.py`):
/// `[1 byte msgType][4 bytes uint32 big-endian length][payload]`
class LanPacketCodec {
  const LanPacketCodec._();

  static const int msgAudioPcm = 0x01;
  static const int msgVideoJpeg = 0x02;
  static const int msgControlJson = 0x03;
  static const int msgPeerAudioPcm = 0x11;
  static const int msgPeerVideoJpeg = 0x12;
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

  static Uint8List encodePeerMedia(
    int msgType,
    String peerId,
    Uint8List mediaBytes,
  ) {
    final idBytes = utf8.encode(peerId);
    final idLen = idBytes.length > 255 ? 255 : idBytes.length;
    final body = Uint8List(1 + idLen + mediaBytes.length);
    body[0] = idLen;
    body.setRange(1, 1 + idLen, idBytes);
    body.setRange(1 + idLen, body.length, mediaBytes);
    return encode(msgType, body);
  }

  static ({String peerId, Uint8List data})? decodePeerMediaPayload(
    Uint8List body,
  ) {
    if (body.isEmpty) return null;
    final idLen = body[0];
    if (body.length < 1 + idLen) return null;
    final peerId = utf8.decode(
      body.sublist(1, 1 + idLen),
      allowMalformed: true,
    );
    final data = Uint8List.sublistView(body, 1 + idLen);
    return (peerId: peerId, data: data);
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
      final header = ByteData.sublistView(
        data,
        offset,
        offset + LanPacketCodec.headerSize,
      );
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

/// Dịch vụ kết nối 2 chế độ cho gọi Video/Thoại: TCP/UDP LAN nội bộ & WebSocket Cloud Relay khác mạng.
class LanCallSocketService {
  LanCallSocketService({
    this.cloudPingInterval = const Duration(seconds: 3),
    this.cloudLivenessTimeout = const Duration(seconds: 10),
  });

  final Duration cloudPingInterval;
  final Duration cloudLivenessTimeout;

  Socket? _socket;
  StreamSubscription<Uint8List>? _socketSub;
  WebSocket? _ws;
  StreamSubscription<dynamic>? _wsSub;
  Timer? _cloudHeartbeatTimer;
  DateTime _lastCloudRx = DateTime.fromMillisecondsSinceEpoch(0);
  final LanPacketDecoder _decoder = LanPacketDecoder();

  final _audioController = StreamController<Uint8List>.broadcast();
  final _videoController = StreamController<Uint8List>.broadcast();
  final _peerAudioController =
      StreamController<({String peerId, Uint8List pcm})>.broadcast();
  final _peerVideoController =
      StreamController<({String peerId, Uint8List jpeg})>.broadcast();
  final _controlController = StreamController<Map<String, dynamic>>.broadcast();
  final _disconnectController = StreamController<String>.broadcast();

  Stream<Uint8List> get onAudioReceived => _audioController.stream;
  Stream<Uint8List> get onVideoReceived => _videoController.stream;
  Stream<({String peerId, Uint8List pcm})> get onPeerAudioReceived =>
      _peerAudioController.stream;
  Stream<({String peerId, Uint8List jpeg})> get onPeerVideoReceived =>
      _peerVideoController.stream;
  Stream<Map<String, dynamic>> get onControlReceived =>
      _controlController.stream;
  Stream<String> get onDisconnected => _disconnectController.stream;

  String _lastDiscoveryDiagnostic = '';
  bool _lastDiscoveryPermissionBlocked = false;

  String get lastDiscoveryDiagnostic => _lastDiscoveryDiagnostic;
  bool get lastDiscoveryPermissionBlocked => _lastDiscoveryPermissionBlocked;

  bool get isConnected =>
      _socket != null || (_ws != null && _ws!.readyState == WebSocket.open);

  static const List<String> _excludedInterfacePrefixes = <String>[
    'pdp_ip',
    'rmnet',
    'ccmni',
    'wwan',
    'clat',
    'v4-rmnet',
    'utun',
    'tun',
    'tap',
    'ipsec',
    'ppp',
    'wg',
    'tailscale',
    'zt',
    'awdl',
    'llw',
    'anpi',
    'bridge',
  ];

  static const List<String> _cellularInterfacePrefixes = <String>[
    'pdp_ip',
    'rmnet',
    'ccmni',
    'wwan',
    'clat',
    'v4-rmnet',
  ];

  /// Lọc và ưu tiên interface Wi-Fi/LAN nội bộ (`en0`, `wlan0`, `192.168.x.x`),
  /// loại trừ di động (`pdp_ip*`) và VPN/tunnel (`utun*`, `ipsec*`, `awdl*`) để tránh quét nhầm dải mạng.
  @visibleForTesting
  static List<({String name, String ip, String prefix})>
  selectPrioritizedLanTargets(List<({String name, String ip})> candidates) {
    final preferred =
        <
          ({String name, String ip, String prefix, int ifaceRank, int netRank})
        >[];
    final fallback =
        <
          ({String name, String ip, String prefix, int ifaceRank, int netRank})
        >[];

    for (final item in candidates) {
      final parts = item.ip.split('.');
      if (parts.length != 4) continue;
      final a = int.tryParse(parts[0]) ?? -1;
      final b = int.tryParse(parts[1]) ?? -1;
      final c = int.tryParse(parts[2]) ?? -1;
      final d = int.tryParse(parts[3]) ?? -1;
      if (a < 0 || b < 0 || c < 0 || d < 0) continue;

      final int netRank;
      if (a == 192 && b == 168) {
        netRank = 0;
      } else if (a == 172 && b >= 16 && b <= 31) {
        netRank = 1;
      } else if (a == 10) {
        netRank = 2;
      } else {
        continue;
      }

      final lowerName = item.name.toLowerCase();
      final prefix = '$a.$b.$c';
      final isCellular = _cellularInterfacePrefixes.any(lowerName.startsWith);
      final isExcluded = _excludedInterfacePrefixes.any(lowerName.startsWith);

      final int ifaceRank;
      if (lowerName == 'en0' || lowerName == 'wlan0' || lowerName == 'wifi0') {
        ifaceRank = 0;
      } else if (lowerName.startsWith('en') ||
          lowerName.startsWith('wlan') ||
          lowerName.startsWith('eth')) {
        ifaceRank = 1;
      } else {
        ifaceRank = 2;
      }

      final entry = (
        name: item.name,
        ip: item.ip,
        prefix: prefix,
        ifaceRank: ifaceRank,
        netRank: netRank,
      );
      if (!isExcluded) {
        preferred.add(entry);
      } else if (!isCellular) {
        fallback.add(entry);
      }
    }

    int compareEntries(
      ({String name, String ip, String prefix, int ifaceRank, int netRank}) a,
      ({String name, String ip, String prefix, int ifaceRank, int netRank}) b,
    ) {
      final ifaceCmp = a.ifaceRank.compareTo(b.ifaceRank);
      if (ifaceCmp != 0) return ifaceCmp;
      final netCmp = a.netRank.compareTo(b.netRank);
      if (netCmp != 0) return netCmp;
      return a.name.compareTo(b.name);
    }

    preferred.sort(compareEntries);
    fallback.sort(compareEntries);

    final source = preferred.isNotEmpty ? preferred : fallback;
    final seenPrefixes = <String>{};
    final result = <({String name, String ip, String prefix})>[];
    for (final entry in source) {
      if (seenPrefixes.add(entry.prefix)) {
        result.add((name: entry.name, ip: entry.ip, prefix: entry.prefix));
      }
    }
    return result;
  }

  /// Quét tự động các máy tính đang mở phòng gọi Desktop AEC trong cùng mạng Wi-Fi LAN.
  ///
  /// Lưu ý quan trọng trên Dart SDK + iOS:
  /// Trong `dart:io` (`socket_patch.dart`), bất kỳ lỗi `sendto()` nào (như iOS chặn broadcast
  /// `255.255.255.255` khi không có entitlement multicast) sẽ kích hoạt `reportError` bất đồng bộ
  /// và **đóng vĩnh viễn** `RawDatagramSocket` đó. Vì vậy phải **tách riêng hoàn toàn** socket
  /// broadcast, socket loopback và socket unicast Wi-Fi để lỗi broadcast không bao giờ làm chết
  /// pha quét unicast `/24` (`192.168.x.1..254`).
  Future<List<DiscoveredDesktop>> discoverDesktops({
    int discoveryPort = 8766,
    Duration timeout = const Duration(milliseconds: 1400),
    bool enableSubnetSweep = true,
  }) async {
    final found = <String, DiscoveredDesktop>{};
    final firstFoundCompleter = Completer<void>();
    _lastDiscoveryDiagnostic = '';
    _lastDiscoveryPermissionBlocked = false;

    final openSockets = <RawDatagramSocket>[];
    final openSubs = <StreamSubscription<RawSocketEvent>>[];

    final rawIfaceLabels = <String>[];
    final rawCandidates = <({String name, String ip})>[];
    var broadcastSent = 0;
    var broadcastErrors = 0;
    var unicastSent = 0;
    var unicastErrors = 0;
    var permissionBlocked = false;
    var lastUnicastError = '';

    void handleIncoming(RawDatagramSocket sock, RawSocketEvent event) {
      if (event != RawSocketEvent.read) return;
      while (true) {
        Datagram? dg;
        try {
          dg = sock.receive();
        } catch (_) {
          break;
        }
        if (dg == null) break;
        try {
          final parsed = jsonDecode(utf8.decode(dg.data));
          if (parsed is Map<String, dynamic> &&
              parsed['app'] == 'DGT501_AEC_DESKTOP') {
            final host = (parsed['host']?.toString().isNotEmpty ?? false)
                ? parsed['host'].toString()
                : dg.address.address;
            final port = (parsed['port'] as num?)?.toInt() ?? 8765;
            final name = parsed['name']?.toString() ?? 'Desktop AEC';
            found['$host:$port'] = DiscoveredDesktop(
              host: host,
              port: port,
              name: name,
            );
            if (!firstFoundCompleter.isCompleted) {
              firstFoundCompleter.complete();
            }
          }
        } catch (_) {
          // Bỏ qua gói UDP không đúng chuẩn
        }
      }
    }

    void recordAsyncError(Object err, {required bool isBroadcast}) {
      if (isBroadcast) {
        broadcastErrors++;
        return;
      }
      unicastErrors++;
      if (err is SocketException) {
        final code = err.osError?.errorCode;
        lastUnicastError =
            'errno=${code ?? "?"} (${err.osError?.message ?? err.message})';
        // iOS/macOS: EHOSTUNREACH (65), EPERM (1), EACCES (13) thường do chưa cấp quyền Local Network
        if (code == 65 || code == 1 || code == 13) {
          permissionBlocked = true;
        }
      } else {
        lastUnicastError = '$err';
      }
    }

    Future<({RawDatagramSocket sock, bool Function() isDead})?> bindUdpSocket(
      InternetAddress bindAddr, {
      required bool enableBroadcast,
      required bool isBroadcastChannel,
    }) async {
      try {
        final sock = await RawDatagramSocket.bind(bindAddr, 0);
        if (enableBroadcast) {
          try {
            sock.broadcastEnabled = true;
          } catch (_) {}
        }
        var dead = false;
        final sub = sock.listen(
          (event) {
            if (event == RawSocketEvent.closed) {
              dead = true;
              return;
            }
            handleIncoming(sock, event);
          },
          onError: (Object err, StackTrace _) {
            dead = true;
            recordAsyncError(err, isBroadcast: isBroadcastChannel);
          },
          onDone: () {
            dead = true;
          },
          cancelOnError: false,
        );
        openSockets.add(sock);
        openSubs.add(sub);
        return (sock: sock, isDead: () => dead);
      } catch (e) {
        recordAsyncError(e, isBroadcast: isBroadcastChannel);
        return null;
      }
    }

    try {
      try {
        final ifaces = await NetworkInterface.list(
          type: InternetAddressType.IPv4,
          includeLoopback: false,
        );
        for (final iface in ifaces) {
          for (final addr in iface.addresses) {
            rawIfaceLabels.add('${iface.name}=${addr.address}');
            rawCandidates.add((name: iface.name, ip: addr.address));
          }
        }
      } catch (e) {
        rawIfaceLabels.add('iface_err=$e');
      }

      final lanTargets = selectPrioritizedLanTargets(rawCandidates);
      final probeBytes = utf8.encode(LanPacketCodec.discoveryProbe);

      bool sendProbeSafe(
        RawDatagramSocket? sock,
        String ip, {
        required bool isBroadcast,
        bool countMetric = true,
      }) {
        if (sock == null) return false;
        try {
          final bytes = sock.send(
            probeBytes,
            InternetAddress(ip),
            discoveryPort,
          );
          if (bytes > 0) {
            if (countMetric) {
              if (isBroadcast) {
                broadcastSent++;
              } else {
                unicastSent++;
              }
            }
            return true;
          }
        } catch (e) {
          recordAsyncError(e, isBroadcast: isBroadcast);
        }
        return false;
      }

      Future<void> waitOrFound(Duration duration) async {
        if (found.isNotEmpty) return;
        await Future.any<void>([
          firstFoundCompleter.future,
          Future<void>.delayed(duration),
        ]);
      }

      // 1. Socket loopback riêng biệt (phục vụ kiểm thử / desktop chạy cùng máy)
      final loopbackHandle = await bindUdpSocket(
        InternetAddress.loopbackIPv4,
        enableBroadcast: false,
        isBroadcastChannel: true,
      );
      if (loopbackHandle != null) {
        sendProbeSafe(
          loopbackHandle.sock,
          '127.0.0.1',
          isBroadcast: false,
          countMetric: false,
        );
      }

      // 2. Socket broadcast tách riêng hoàn toàn (nếu iOS đóng do lỗi broadcast cũng không ảnh hưởng unicast)
      final bcastAny = await bindUdpSocket(
        InternetAddress.anyIPv4,
        enableBroadcast: true,
        isBroadcastChannel: true,
      );
      final bcastWifi = lanTargets.isNotEmpty
          ? await bindUdpSocket(
              InternetAddress(lanTargets.first.ip),
              enableBroadcast: true,
              isBroadcastChannel: true,
            )
          : null;

      final broadcastTargets = <String>{
        for (final t in lanTargets) '${t.prefix}.255',
        '255.255.255.255',
      };
      for (final target in broadcastTargets) {
        if (bcastWifi != null && !bcastWifi.isDead()) {
          sendProbeSafe(bcastWifi.sock, target, isBroadcast: true);
        }
        if (bcastAny != null && !bcastAny.isDead()) {
          sendProbeSafe(bcastAny.sock, target, isBroadcast: true);
        }
      }

      await waitOrFound(const Duration(milliseconds: 180));

      // 3. Socket unicast Wi-Fi sạch 100% (KHÔNG bật broadcast, KHÔNG gửi .255/255.255.255.255)
      if (enableSubnetSweep && found.isEmpty && lanTargets.isNotEmpty) {
        var reopenBudget = 3;
        Future<({RawDatagramSocket sock, bool Function() isDead})?>
        openCleanUnicast(String bindIp) async {
          final bound = await bindUdpSocket(
            InternetAddress(bindIp),
            enableBroadcast: false,
            isBroadcastChannel: false,
          );
          if (bound != null) return bound;
          return bindUdpSocket(
            InternetAddress.anyIPv4,
            enableBroadcast: false,
            isBroadcastChannel: false,
          );
        }

        for (final target in lanTargets.take(2)) {
          var unicastHandle = await openCleanUnicast(target.ip);
          if (unicastHandle == null) continue;

          for (var pass = 0; pass < 2 && found.isEmpty; pass++) {
            for (var hostOctet = 1; hostOctet <= 254; hostOctet++) {
              final candidate = '${target.prefix}.$hostOctet';
              if (candidate == target.ip) continue;

              if (unicastHandle == null || unicastHandle.isDead()) {
                if (permissionBlocked && unicastSent == 0) break;
                if (reopenBudget <= 0) break;
                reopenBudget--;
                unicastHandle = await openCleanUnicast(target.ip);
                if (unicastHandle == null) break;
              }

              sendProbeSafe(unicastHandle.sock, candidate, isBroadcast: false);

              if (hostOctet % 12 == 0) {
                await Future<void>.delayed(const Duration(milliseconds: 14));
                if (found.isNotEmpty) break;
                if (permissionBlocked && unicastSent == 0) break;
              }
            }
            if (found.isNotEmpty) break;
            if (permissionBlocked && unicastSent == 0) break;
            if (pass == 0) {
              await waitOrFound(const Duration(milliseconds: 180));
            }
          }
          if (found.isNotEmpty) break;
        }
      }

      if (found.isEmpty) {
        await waitOrFound(timeout);
      } else {
        await Future<void>.delayed(const Duration(milliseconds: 120));
      }
    } catch (e) {
      lastUnicastError = '$e';
    } finally {
      for (final sub in openSubs) {
        await sub.cancel();
      }
      for (final sock in openSockets) {
        sock.close();
      }
    }

    _lastDiscoveryPermissionBlocked = permissionBlocked && unicastSent == 0;
    final wifiSummary = rawCandidates.isEmpty
        ? 'không có IPv4'
        : selectPrioritizedLanTargets(
            rawCandidates,
          ).map((t) => '${t.name}:${t.ip}').join(', ');
    _lastDiscoveryDiagnostic =
        'LAN=[${wifiSummary.isEmpty ? "none" : wifiSummary}] '
        'all=[${rawIfaceLabels.join(", ")}] '
        'bcast=$broadcastSent/$broadcastErrors ucast=$unicastSent err=$unicastErrors'
        '${lastUnicastError.isNotEmpty ? " ($lastUnicastError)" : ""}';
    debugPrint(
      '[LAN-DISCOVERY] found=${found.length} $_lastDiscoveryDiagnostic',
    );

    return found.values.toList();
  }

  void _dispatchDecodedPacket(LanDecodedPacket pkt) {
    if (pkt.msgType == LanPacketCodec.msgAudioPcm) {
      _audioController.add(pkt.payload);
      _peerAudioController.add((peerId: 'lan', pcm: pkt.payload));
    } else if (pkt.msgType == LanPacketCodec.msgVideoJpeg) {
      _videoController.add(pkt.payload);
      _peerVideoController.add((peerId: 'lan', jpeg: pkt.payload));
    } else if (pkt.msgType == LanPacketCodec.msgPeerAudioPcm) {
      final decoded = LanPacketCodec.decodePeerMediaPayload(pkt.payload);
      if (decoded != null && decoded.data.isNotEmpty) {
        _audioController.add(decoded.data);
        _peerAudioController.add((peerId: decoded.peerId, pcm: decoded.data));
      }
    } else if (pkt.msgType == LanPacketCodec.msgPeerVideoJpeg) {
      final decoded = LanPacketCodec.decodePeerMediaPayload(pkt.payload);
      if (decoded != null && decoded.data.isNotEmpty) {
        _videoController.add(decoded.data);
        _peerVideoController.add((peerId: decoded.peerId, jpeg: decoded.data));
      }
    } else if (pkt.msgType == LanPacketCodec.msgControlJson) {
      try {
        final decoded = jsonDecode(utf8.decode(pkt.payload));
        if (decoded is Map<String, dynamic>) {
          final msgType = decoded['type']?.toString() ?? '';
          if (msgType == 'pong' || msgType == 'ping') return;
          _controlController.add(decoded);
        }
      } catch (_) {}
    }
  }

  /// Kết nối WebSocket tới phòng gọi Cloud Relay (`/api/v1/ws/call/{room_id}?role=mobile&multi=1&action=...`).
  Future<Uri> connectCloudRelay({
    required String serverUrl,
    required int serverPort,
    required String roomId,
    String apiKey = '',
    String action = '',
    Duration timeout = const Duration(seconds: 6),
  }) async {
    await disconnect(notify: false);
    _decoder.clear();

    final cleanRoom = normalizeCloudRoomId(roomId);
    if (cleanRoom == null) {
      throw const FormatException(
        'Mã phòng không hợp lệ (dùng 2–32 ký tự chữ không dấu, số, "-" hoặc "_").',
      );
    }

    final baseUri = HttpApiClient.buildWebSocketUri(
      hostOrUrl: serverUrl,
      port: serverPort,
      path: '/api/v1/ws/call/$cleanRoom',
    );
    final queryParams = <String, String>{'role': 'mobile', 'multi': '1'};
    final cleanAction = action.trim().toLowerCase();
    if (cleanAction == 'create' || cleanAction == 'join') {
      queryParams['action'] = cleanAction;
    }
    final wsUri = baseUri.replace(queryParameters: queryParams);

    final headers = <String, dynamic>{};
    if (apiKey.trim().isNotEmpty) {
      headers['Token'] = apiKey.trim();
    }

    final ws = await WebSocket.connect(
      wsUri.toString(),
      headers: headers.isEmpty ? null : headers,
    ).timeout(timeout);
    ws.pingInterval = const Duration(seconds: 4);
    _ws = ws;
    _lastCloudRx = DateTime.now();

    _cloudHeartbeatTimer?.cancel();
    _cloudHeartbeatTimer = Timer.periodic(cloudPingInterval, (_) {
      final activeWs = _ws;
      if (activeWs == null || activeWs.readyState != WebSocket.open) {
        _handleRemoteClose('Mất kết nối mạng tới máy chủ Cloud Relay.');
        return;
      }
      if (DateTime.now().difference(_lastCloudRx) >= cloudLivenessTimeout) {
        _handleRemoteClose(
          'Mất kết nối mạng tới máy chủ Cloud (hết thời gian chờ phản hồi).',
        );
        return;
      }
      try {
        activeWs.add(
          LanPacketCodec.encodeControlJson(const <String, dynamic>{
            'type': 'ping',
          }),
        );
      } catch (_) {
        _handleRemoteClose('Mất kết nối mạng khi gửi nhịp tim Cloud Relay.');
      }
    });

    _wsSub = ws.listen(
      (dynamic event) {
        _lastCloudRx = DateTime.now();
        if (event is! List<int>) return;
        final bytes = event is Uint8List ? event : Uint8List.fromList(event);
        if (bytes.length < LanPacketCodec.headerSize) return;
        final header = ByteData.sublistView(
          bytes,
          0,
          LanPacketCodec.headerSize,
        );
        final msgType = header.getUint8(0);
        final payloadLen = header.getUint32(1, Endian.big);
        if (payloadLen > LanPacketCodec.maxPacketSize ||
            bytes.length < LanPacketCodec.headerSize + payloadLen) {
          return;
        }
        final payload = Uint8List.sublistView(
          bytes,
          LanPacketCodec.headerSize,
          LanPacketCodec.headerSize + payloadLen,
        );
        _dispatchDecodedPacket(
          LanDecodedPacket(msgType: msgType, payload: payload),
        );
      },
      onError: (Object error) {
        _handleRemoteClose('Mất kết nối Cloud Relay: $error');
      },
      onDone: () {
        _handleRemoteClose('Đã ngắt kết nối phòng gọi Cloud Relay.');
      },
      cancelOnError: true,
    );

    return wsUri;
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
    unawaited(
      sock.done.then<void>(
        (_) {},
        onError: (Object error) {
          if (_socket == sock) {
            _handleRemoteClose('Lỗi ghi TCP tới Desktop: $error');
          }
        },
      ),
    );

    _socketSub = sock.listen(
      (Uint8List chunk) {
        final packets = _decoder.addChunk(chunk);
        for (final pkt in packets) {
          _dispatchDecodedPacket(pkt);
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

  void _sendEncoded(Uint8List frame, {required bool reportError}) {
    final sock = _socket;
    if (sock != null) {
      try {
        sock.add(frame);
      } catch (_) {
        if (reportError) {
          _handleRemoteClose('Không gửi được gói âm thanh tới Desktop.');
        }
      }
      return;
    }
    final ws = _ws;
    if (ws != null && ws.readyState == WebSocket.open) {
      try {
        ws.add(frame);
      } catch (_) {
        if (reportError) {
          _handleRemoteClose('Không gửi được gói dữ liệu lên Cloud Relay.');
        }
      }
    }
  }

  void sendAudioPcm(Uint8List pcmBytes) {
    if (pcmBytes.isEmpty || !isConnected) return;
    _sendEncoded(
      LanPacketCodec.encode(LanPacketCodec.msgAudioPcm, pcmBytes),
      reportError: true,
    );
  }

  void sendVideoJpeg(Uint8List jpegBytes) {
    if (jpegBytes.isEmpty || !isConnected) return;
    _sendEncoded(
      LanPacketCodec.encode(LanPacketCodec.msgVideoJpeg, jpegBytes),
      reportError: false,
    );
  }

  void sendControlJson(Map<String, dynamic> map) {
    if (!isConnected) return;
    _sendEncoded(LanPacketCodec.encodeControlJson(map), reportError: false);
  }

  Future<void> disconnect({bool notify = false, bool sendBye = false}) async {
    _cloudHeartbeatTimer?.cancel();
    _cloudHeartbeatTimer = null;
    final sub = _socketSub;
    final sock = _socket;
    final wsSub = _wsSub;
    final ws = _ws;
    _socketSub = null;
    _socket = null;
    _wsSub = null;
    _ws = null;
    _decoder.clear();

    final byeFrame = sendBye
        ? LanPacketCodec.encodeControlJson(const <String, dynamic>{
            'type': 'bye',
            'reason': 'user_hangup',
          })
        : null;

    if (byeFrame != null && sock != null) {
      try {
        sock.add(byeFrame);
        await sock.flush().timeout(const Duration(milliseconds: 120));
      } catch (_) {}
    }
    if (byeFrame != null && ws != null && ws.readyState == WebSocket.open) {
      try {
        ws.add(byeFrame);
      } catch (_) {}
    }

    await sub?.cancel();
    await wsSub?.cancel();
    try {
      sock?.destroy();
    } catch (_) {}
    if (ws != null) {
      try {
        await ws.close().timeout(const Duration(milliseconds: 200));
      } catch (_) {}
    }

    if (notify) {
      _disconnectController.add('Đã ngắt cuộc gọi.');
    }
  }

  void _handleRemoteClose(String reason) {
    _cloudHeartbeatTimer?.cancel();
    _cloudHeartbeatTimer = null;
    if (_socket == null && _ws == null) return;
    final sock = _socket;
    final ws = _ws;
    _socket = null;
    _socketSub?.cancel();
    _socketSub = null;
    _ws = null;
    _wsSub?.cancel();
    _wsSub = null;
    _decoder.clear();
    try {
      sock?.destroy();
    } catch (_) {}
    if (ws != null) {
      unawaited(ws.close().catchError((Object _) {}));
    }
    _disconnectController.add(reason);
  }

  Future<void> dispose() async {
    await disconnect(notify: false);
    await _audioController.close();
    await _videoController.close();
    await _peerAudioController.close();
    await _peerVideoController.close();
    await _controlController.close();
    await _disconnectController.close();
  }
}
