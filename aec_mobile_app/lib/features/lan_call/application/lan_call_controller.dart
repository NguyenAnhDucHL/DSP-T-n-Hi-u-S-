import 'dart:async';
import 'dart:io';
import 'package:flutter/foundation.dart';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/core/errors/app_error.dart';
import 'package:aec_mobile_app/data/services/lan_call_socket_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/features/lan_call/application/peer_audio_mixer.dart';
import 'package:aec_mobile_app/features/lan_call/application/return_echo_guard.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';

/// Controller quản lý phiên Gọi Video & Thoại LAN 2 chiều (Desktop <-> Mobile).
class LanCallController extends ChangeNotifier {
  LanCallController({
    required NativeAudioChannelService nativeAudioService,
    required LanCallSocketService socketService,
    required AppConfig appConfig,
    bool enableNativeMedia = true,
  }) : _nativeAudio = nativeAudioService,
       _socket = socketService,
       _config = appConfig,
       _enableNativeMedia = enableNativeMedia,
       _state = LanCallState(
         port: appConfig.defaultLanPort,
         cloudServerUrl: appConfig.initialDspEndpoint,
       ) {
    _audioMixer = PeerAudioMixer(onMixedFrame: _handleMixedRemoteAudio);
    _bindSocketStreams();
  }

  final NativeAudioChannelService _nativeAudio;
  final LanCallSocketService _socket;
  final AppConfig _config;
  final bool _enableNativeMedia;
  late final PeerAudioMixer _audioMixer;
  final MobileReturnEchoGuard _returnEchoGuard = MobileReturnEchoGuard();

  LanCallState _state;
  LanCallState get state => _state;

  StreamSubscription<({String peerId, Uint8List pcm})>? _remoteAudioSub;
  StreamSubscription<({String peerId, Uint8List jpeg})>? _remoteVideoSub;
  StreamSubscription<Map<String, dynamic>>? _controlSub;
  StreamSubscription<String>? _disconnectSub;
  StreamSubscription<Uint8List>? _localMicSub;
  StreamSubscription<Uint8List>? _localCamSub;
  Timer? _telemetryTimer;

  int _txAudioCount = 0;
  int _rxAudioCount = 0;
  int _txVideoCount = 0;
  int _rxVideoCount = 0;
  double _lastLocalMicDb = -60.0;
  double _lastRemoteAudioDb = -60.0;
  bool _awaitingCloudHandshake = false;
  bool _isCloudRoomHost = false;

  void _handleMixedRemoteAudio(Uint8List mixedPcm) {
    _lastRemoteAudioDb = computePcm16RmsDb(mixedPcm);
    if (_enableNativeMedia && _state.isConnected) {
      _nativeAudio.writeRemoteAudio(mixedPcm);
    }
  }

  Map<String, RemotePeerParticipant> _mergePeerRoster(
    Map<String, RemotePeerParticipant> current,
    Map<String, dynamic> msg, {
    bool replaceAll = false,
  }) {
    final rawList = msg['peer_list'];
    if (rawList is List) {
      final next = <String, RemotePeerParticipant>{};
      for (final item in rawList) {
        if (item is Map) {
          final pid = item['peer_id']?.toString().trim() ?? '';
          if (pid.isEmpty) continue;
          final role = item['role']?.toString() ?? 'peer';
          final existing = current[pid];
          next[pid] = existing != null
              ? existing.copyWith(role: role)
              : RemotePeerParticipant(peerId: pid, role: role);
        }
      }
      return next;
    }
    final next = Map<String, RemotePeerParticipant>.of(current);
    final pid = msg['peer_id']?.toString().trim() ?? '';
    final role = msg['peer_role']?.toString() ?? 'desktop';
    if (!replaceAll && pid.isNotEmpty) {
      next.putIfAbsent(
        pid,
        () => RemotePeerParticipant(peerId: pid, role: role),
      );
    }
    return next;
  }

  void _bindSocketStreams() {
    _remoteAudioSub = _socket.onPeerAudioReceived.listen((frame) {
      _rxAudioCount++;
      final cleaned = _returnEchoGuard.filterRemoteRx(
        frame.peerId,
        frame.pcm,
        enabled: _state.aecMode.isEnabled,
      );
      _audioMixer.pushPcm16(frame.peerId, cleaned);
    });

    _remoteVideoSub = _socket.onPeerVideoReceived.listen((frame) {
      final pid = frame.peerId.isEmpty ? 'lan' : frame.peerId;
      final peers = Map<String, RemotePeerParticipant>.of(_state.remotePeers);
      final existing = peers[pid] ?? RemotePeerParticipant(peerId: pid);
      if (!existing.telemetry.videoEnabled) return;
      if (peers.length <= 1 && !_state.peerTelemetry.videoEnabled) return;

      _rxVideoCount++;
      peers[pid] = existing.copyWith(videoFrame: frame.jpeg);
      final isPrimary = peers.keys.first == pid;
      _state = _state.copyWith(
        remotePeers: peers,
        remoteVideoFrame: isPrimary ? frame.jpeg : null,
        rxVideoFrames: _rxVideoCount,
      );
      notifyListeners();
    });

    _controlSub = _socket.onControlReceived.listen((jsonMap) {
      if (_awaitingCloudHandshake) return;
      final msgType = jsonMap['type']?.toString() ?? '';
      if (msgType == 'bye') {
        if (jsonMap.containsKey('peer_id') && _state.isCloudRelayMode) {
          return;
        }
        _stopLocalMediaAndTimers();
        unawaited(_socket.disconnect(notify: false));
        _state = _state.copyWith(
          connectionStatus: LanCallConnectionStatus.idle,
          statusMessage: _state.isCloudRelayMode
              ? 'Desktop đã kết thúc cuộc gọi Cloud.'
              : 'Desktop đã kết thúc cuộc gọi LAN.',
          peerTelemetry: const PeerTelemetry(),
          remotePeers: const <String, RemotePeerParticipant>{},
          clearRemoteVideo: true,
          clearLocalVideo: true,
        );
        notifyListeners();
        return;
      }
      if (msgType == 'relay_peer_left') {
        final leftId = jsonMap['peer_id']?.toString().trim() ?? '';
        final leaveReason = jsonMap['reason']?.toString() ?? '';
        final isNetworkLost = leaveReason == 'peer_network_lost';
        final leftName =
            _state.remotePeers[leftId]?.displayName ?? 'Một thành viên';
        if (leftId.isNotEmpty) {
          _audioMixer.removePeer(leftId);
          _returnEchoGuard.removePeer(leftId);
        }
        final nextPeers = jsonMap.containsKey('peer_list')
            ? _mergePeerRoster(_state.remotePeers, jsonMap, replaceAll: true)
            : (Map<String, RemotePeerParticipant>.of(_state.remotePeers)
                ..remove(leftId));
        if (nextPeers.isEmpty) {
          if (_isCloudRoomHost && _state.isCloudRelayMode) {
            _audioMixer.clear();
            _state = _state.copyWith(
              peerTelemetry: const PeerTelemetry(),
              remotePeers: const <String, RemotePeerParticipant>{},
              clearRemoteVideo: true,
              statusMessage: isNetworkLost
                  ? '$leftName bị mất kết nối mạng — phòng Cloud #${_state.roomId} vẫn mở để chờ kết nối lại.'
                  : 'Tất cả thành viên khác đã rời phòng Cloud #${_state.roomId} — phòng vẫn mở để chờ người mới.',
            );
            notifyListeners();
            return;
          }
          _stopLocalMediaAndTimers();
          unawaited(_socket.disconnect(notify: false));
          final msg = isNetworkLost
              ? '$leftName bị mất kết nối mạng — cuộc gọi Cloud đã kết thúc.'
              : 'Tất cả thành viên khác đã rời phòng gọi Cloud.';
          _state = _state.copyWith(
            connectionStatus: LanCallConnectionStatus.idle,
            statusMessage: msg,
            errorMessage: isNetworkLost ? msg : null,
            peerTelemetry: const PeerTelemetry(),
            remotePeers: const <String, RemotePeerParticipant>{},
            clearRemoteVideo: true,
            clearLocalVideo: true,
          );
          notifyListeners();
          return;
        }
        final primary = nextPeers.values.first;
        _state = _state.copyWith(
          remotePeers: nextPeers,
          peerTelemetry: primary.telemetry,
          remoteVideoFrame: primary.videoFrame,
          clearRemoteVideo: primary.videoFrame == null,
          statusMessage: isNetworkLost
              ? '$leftName bị mất kết nối mạng — còn ${nextPeers.length + 1} thiết bị đang gọi.'
              : '$leftName đã rời phòng — còn ${nextPeers.length + 1} thiết bị đang gọi.',
        );
        notifyListeners();
        return;
      }
      if (msgType == 'room_full' ||
          msgType == 'room_not_found' ||
          msgType == 'room_already_exists') {
        _stopLocalMediaAndTimers();
        unawaited(_socket.disconnect(notify: false));
        final fallback = switch (msgType) {
          'room_not_found' =>
            'Phòng gọi Cloud #${_state.roomId} chưa được tạo. Hãy bấm "Tạo phòng Cloud" trước.',
          'room_already_exists' =>
            'Phòng gọi Cloud #${_state.roomId} đã có người mở. Hãy bấm "Vào phòng Cloud".',
          _ => 'Phòng gọi Cloud đã đầy.',
        };
        final rawDetail = jsonMap['detail']?.toString().trim() ?? '';
        final detail = rawDetail.isNotEmpty ? rawDetail : fallback;
        _state = _state.copyWith(
          connectionStatus: LanCallConnectionStatus.idle,
          statusMessage: detail,
          errorMessage: detail,
          peerTelemetry: const PeerTelemetry(),
          remotePeers: const <String, RemotePeerParticipant>{},
          clearRemoteVideo: true,
          clearLocalVideo: true,
        );
        notifyListeners();
        return;
      }
      if (msgType == 'relay_status') {
        if (!_isCloudRoomHost && jsonMap['peer_connected'] != true) {
          _stopLocalMediaAndTimers();
          unawaited(_socket.disconnect(notify: false));
          final room = jsonMap['room_id']?.toString() ?? _state.roomId;
          final detail =
              'Phòng gọi Cloud #$room chưa được tạo. '
              'Hãy bấm "Tạo phòng Cloud" trên một thiết bị trước rồi thử lại.';
          _state = _state.copyWith(
            connectionStatus: LanCallConnectionStatus.idle,
            statusMessage: detail,
            errorMessage: detail,
            peerTelemetry: const PeerTelemetry(),
            remotePeers: const <String, RemotePeerParticipant>{},
            clearRemoteVideo: true,
            clearLocalVideo: true,
          );
          notifyListeners();
        }
        return;
      }
      if (msgType == 'relay_peer_joined') {
        final room = jsonMap['room_id']?.toString() ?? _state.roomId;
        final nextPeers = _mergePeerRoster(_state.remotePeers, jsonMap);
        _sendTelemetryNow();
        _state = _state.copyWith(
          remotePeers: nextPeers,
          statusMessage: nextPeers.length >= 2
              ? 'Phòng Cloud #$room hiện có ${nextPeers.length + 1} thiết bị đang gọi!'
              : 'Đã ghép cặp Video & Thoại trong phòng Cloud #$room (${nextPeers.length + 1} thiết bị)!',
        );
        notifyListeners();
        return;
      }
      final telemetry = PeerTelemetry.fromJson(jsonMap);
      final pid =
          jsonMap['peer_id']?.toString().trim() ??
          (_state.remotePeers.isNotEmpty
              ? _state.remotePeers.keys.first
              : 'lan');
      final role = jsonMap['peer_role']?.toString() ?? 'desktop';
      final peers = Map<String, RemotePeerParticipant>.of(_state.remotePeers);
      final existing =
          peers[pid] ?? RemotePeerParticipant(peerId: pid, role: role);
      peers[pid] = existing.copyWith(
        role: existing.role == 'peer' ? role : existing.role,
        telemetry: telemetry,
        clearVideoFrame: !telemetry.videoEnabled,
      );
      final isPrimary = peers.keys.first == pid;
      _state = _state.copyWith(
        remotePeers: peers,
        peerTelemetry: isPrimary ? telemetry : null,
        clearRemoteVideo: isPrimary && !telemetry.videoEnabled,
      );
      notifyListeners();
    });

    _disconnectSub = _socket.onDisconnected.listen((reason) {
      if (_awaitingCloudHandshake) return;
      _isCloudRoomHost = false;
      _stopLocalMediaAndTimers();
      _state = _state.copyWith(
        connectionStatus: LanCallConnectionStatus.idle,
        statusMessage: reason,
        errorMessage: reason,
        peerTelemetry: const PeerTelemetry(),
        remotePeers: const <String, RemotePeerParticipant>{},
        clearRemoteVideo: true,
        clearLocalVideo: true,
      );
      notifyListeners();
    });
  }

  void setTransportMode(CallTransportMode mode) {
    if (_state.isConnected || _state.isBusy) return;
    _state = _state.copyWith(
      transportMode: mode,
      statusMessage: mode == CallTransportMode.cloudRelay
          ? 'Nhập cùng Mã phòng với Desktop (VD: ${_state.roomId}) rồi bấm Kết nối — gọi được cả 4G/5G ↔ Wi-Fi.'
          : 'Bấm "Tìm máy tính LAN" hoặc nhập IP máy tính cùng Wi-Fi rồi bấm Kết nối.',
      clearError: true,
    );
    notifyListeners();
  }

  void setRoomId(String roomId) {
    _state = _state.copyWith(
      roomId: roomId.trim().toUpperCase(),
      clearError: true,
    );
    notifyListeners();
  }

  void setCloudServerUrl(String url) {
    _state = _state.copyWith(cloudServerUrl: url.trim(), clearError: true);
    notifyListeners();
  }

  void setHost(String host) {
    _state = _state.copyWith(host: host.trim(), clearError: true);
    notifyListeners();
  }

  void setPort(int port) {
    _state = _state.copyWith(port: port, clearError: true);
    notifyListeners();
  }

  void selectDiscoveredDesktop(DiscoveredDesktop desktop) {
    _state = _state.copyWith(
      host: desktop.host,
      port: desktop.port,
      statusMessage:
          'Đã chọn máy tính ${desktop.displayLabel}. Bấm "Kết nối & Gọi" để bắt đầu.',
      clearError: true,
    );
    notifyListeners();
  }

  Future<void> discoverDesktops() async {
    if (_state.isConnected) return;
    _state = _state.copyWith(
      connectionStatus: LanCallConnectionStatus.discovering,
      statusMessage: 'Đang quét tìm Desktop App trong cùng mạng Wi-Fi LAN...',
      clearError: true,
    );
    notifyListeners();

    final desktops = await _socket.discoverDesktops(
      discoveryPort: _config.lanDiscoveryPort,
    );

    if (desktops.isEmpty) {
      final diag = _socket.lastDiscoveryDiagnostic;
      final blocked = _socket.lastDiscoveryPermissionBlocked;
      final detailSuffix = diag.isNotEmpty ? '\nChi tiết: $diag' : '';
      _state = _state.copyWith(
        connectionStatus: LanCallConnectionStatus.idle,
        discoveredDesktops: const [],
        statusMessage: blocked
            ? 'iPhone đang chặn quyền Mạng cục bộ (Local Network) — hãy vào Cài đặt → Ứng dụng → AEC Mobile Studio → bật Mạng cục bộ rồi quét lại.$detailSuffix'
            : 'Không thấy phòng LAN — trên Desktop hãy vào Tab 2 bấm "Mở Phòng Gọi LAN" (cùng Wi-Fi) rồi quét lại, hoặc nhập IP trực tiếp.$detailSuffix',
      );
    } else {
      final first = desktops.first;
      _state = _state.copyWith(
        connectionStatus: LanCallConnectionStatus.idle,
        discoveredDesktops: desktops,
        host: first.host,
        port: first.port,
        statusMessage:
            'Tìm thấy ${desktops.length} máy tính LAN: ${first.displayLabel}.',
      );
    }
    notifyListeners();
  }

  Future<void> createCloudRoom({String? roomIdOverride}) {
    return connectAndStartCall(
      roomIdOverride: roomIdOverride,
      createRoom: true,
    );
  }

  Future<void> connectAndStartCall({
    String? hostOverride,
    int? portOverride,
    String? roomIdOverride,
    bool createRoom = false,
  }) async {
    final isCloud = _state.isCloudRelayMode;
    _isCloudRoomHost = isCloud && createRoom;
    var connectedTargetLabel = '';
    var initialPeers = <String, RemotePeerParticipant>{};

    if (isCloud) {
      final cleanRoom = normalizeCloudRoomId(roomIdOverride ?? _state.roomId);
      if (cleanRoom == null) {
        _state = _state.copyWith(
          errorMessage:
              'Mã phòng không hợp lệ (dùng 2–32 ký tự chữ không dấu, số, "-" hoặc "_").',
        );
        notifyListeners();
        return;
      }
      final serverUrl = _state.cloudServerUrl.trim().isNotEmpty
          ? _state.cloudServerUrl.trim()
          : _config.initialDspEndpoint.trim();
      if (serverUrl.isEmpty) {
        _state = _state.copyWith(
          errorMessage: 'Chưa cấu hình địa chỉ máy chủ Cloud DSP Backend.',
        );
        notifyListeners();
        return;
      }

      _state = _state.copyWith(
        roomId: cleanRoom,
        cloudServerUrl: serverUrl,
        connectionStatus: LanCallConnectionStatus.connecting,
        statusMessage: createRoom
            ? 'Đang tạo phòng gọi Cloud #$cleanRoom...'
            : 'Đang kiểm tra và vào phòng gọi Cloud #$cleanRoom...',
        clearError: true,
      );
      notifyListeners();

      final handshake = Completer<Map<String, dynamic>>();
      StreamSubscription<Map<String, dynamic>>? hsCtrlSub;
      StreamSubscription<String>? hsDiscSub;
      _awaitingCloudHandshake = true;
      try {
        hsCtrlSub = _socket.onControlReceived.listen((map) {
          final msgType = map['type']?.toString() ?? '';
          if (msgType == 'relay_peer_joined' ||
              msgType == 'room_not_found' ||
              msgType == 'room_already_exists' ||
              msgType == 'room_full' ||
              msgType == 'relay_status') {
            if (!handshake.isCompleted) {
              handshake.complete(map);
            }
          }
        });
        hsDiscSub = _socket.onDisconnected.listen((reason) {
          if (!handshake.isCompleted) {
            handshake.complete(<String, dynamic>{
              'type': 'disconnected',
              'detail': reason,
            });
          }
        });

        await _socket.connectCloudRelay(
          serverUrl: serverUrl,
          serverPort: _config.defaultDspApiPort,
          roomId: cleanRoom,
          apiKey: _config.dspApiKey,
          action: createRoom ? 'create' : 'join',
        );

        final firstMsg = await handshake.future.timeout(
          const Duration(seconds: 4),
          onTimeout: () => <String, dynamic>{
            'type': 'timeout',
            'detail':
                'Không nhận được xác nhận phòng Cloud #$cleanRoom từ máy chủ.',
          },
        );
        final msgType = firstMsg['type']?.toString() ?? '';
        final peerConnected = firstMsg['peer_connected'] == true;
        final joinedOk = createRoom
            ? (msgType == 'relay_status' || msgType == 'relay_peer_joined')
            : (msgType == 'relay_peer_joined' ||
                  (msgType == 'relay_status' && peerConnected));

        if (!joinedOk) {
          _isCloudRoomHost = false;
          await _socket.disconnect(notify: false);
          final rawDetail = firstMsg['detail']?.toString().trim() ?? '';
          final String rejectDetail;
          if (msgType == 'room_not_found' ||
              (!createRoom && msgType == 'relay_status' && !peerConnected)) {
            rejectDetail = rawDetail.isNotEmpty
                ? rawDetail
                : 'Phòng gọi Cloud #$cleanRoom chưa được tạo. '
                      'Hãy bấm "Tạo phòng Cloud" trên một thiết bị trước rồi thử lại.';
          } else if (msgType == 'room_already_exists') {
            rejectDetail = rawDetail.isNotEmpty
                ? rawDetail
                : 'Phòng gọi Cloud #$cleanRoom đã có người mở. '
                      'Hãy bấm "Vào phòng Cloud" để tham gia hoặc nhập mã phòng khác.';
          } else if (msgType == 'room_full') {
            rejectDetail = rawDetail.isNotEmpty
                ? rawDetail
                : 'Phòng gọi Cloud #$cleanRoom đã đầy.';
          } else {
            rejectDetail = rawDetail.isNotEmpty
                ? rawDetail
                : 'Không thể kết nối phòng gọi Cloud #$cleanRoom.';
          }
          _state = _state.copyWith(
            connectionStatus: LanCallConnectionStatus.idle,
            statusMessage: rejectDetail,
            errorMessage: rejectDetail,
            peerTelemetry: const PeerTelemetry(),
            remotePeers: const <String, RemotePeerParticipant>{},
            clearLocalVideo: true,
            clearRemoteVideo: true,
          );
          notifyListeners();
          return;
        }
        initialPeers = msgType == 'relay_peer_joined'
            ? _mergePeerRoster(
                const <String, RemotePeerParticipant>{},
                firstMsg,
              )
            : const <String, RemotePeerParticipant>{};
        connectedTargetLabel = 'phòng Cloud #$cleanRoom';
      } catch (exc) {
        _isCloudRoomHost = false;
        await _socket.disconnect(notify: false);
        _state = _state.copyWith(
          connectionStatus: LanCallConnectionStatus.idle,
          statusMessage: 'Không kết nối được phòng gọi Cloud #$cleanRoom.',
          errorMessage:
              'Lỗi kết nối Cloud Relay ($exc). Kiểm tra mạng 4G/Wi-Fi và máy chủ aec_dsp_backend.',
        );
        notifyListeners();
        return;
      } finally {
        _awaitingCloudHandshake = false;
        await hsCtrlSub?.cancel();
        await hsDiscSub?.cancel();
      }
    } else {
      final targetHost = (hostOverride ?? _state.host).trim();
      final targetPort = portOverride ?? _state.port;

      if (targetHost.isEmpty) {
        _state = _state.copyWith(
          errorMessage:
              'Vui lòng nhập địa chỉ IP của máy tính hoặc bấm "Tìm máy tính LAN".',
        );
        notifyListeners();
        return;
      }

      _state = _state.copyWith(
        host: targetHost,
        port: targetPort,
        connectionStatus: LanCallConnectionStatus.connecting,
        statusMessage:
            'Đang kết nối tới Desktop tại $targetHost:$targetPort...',
        clearError: true,
      );
      notifyListeners();

      try {
        await _socket.connect(targetHost, targetPort);
        connectedTargetLabel = '$targetHost:$targetPort';
      } catch (exc) {
        _state = _state.copyWith(
          connectionStatus: LanCallConnectionStatus.idle,
          statusMessage: 'Kết nối thất bại tới $targetHost:$targetPort.',
          errorMessage:
              'Không kết nối được ($exc). Kiểm tra: Desktop đã bấm "Mở Phòng Gọi LAN" chưa và 2 máy có chung Wi-Fi không.',
        );
        notifyListeners();
        return;
      }
    }

    _txAudioCount = 0;
    _rxAudioCount = 0;
    _txVideoCount = 0;
    _rxVideoCount = 0;

    String? mediaWarning;
    if (_enableNativeMedia) {
      final audioRes = await _nativeAudio.startLanAudio(
        enableAec: _state.aecMode.isEnabled,
        enableNs: _state.aecMode.isEnabled,
        speakerphone: _state.speakerphone,
      );
      if (audioRes is AppError<bool>) {
        mediaWarning = audioRes.failure.message;
      } else {
        _localMicSub?.cancel();
        _localMicSub = _nativeAudio.micPcmStream.listen(_handleLocalMicPcm);
      }

      if (_state.videoEnabled) {
        await _localCamSub?.cancel();
        _localCamSub = _nativeAudio.cameraJpegStream.listen(
          _handleLocalCameraJpeg,
        );
        final camRes = await _nativeAudio.startLanCamera(
          frontCamera: _state.useFrontCamera,
        );
        if (camRes is AppError<bool>) {
          await _localCamSub?.cancel();
          _localCamSub = null;
          mediaWarning = mediaWarning == null
              ? 'Camera: ${camRes.failure.message} (vẫn gọi thoại bình thường)'
              : '$mediaWarning | Camera: ${camRes.failure.message}';
        }
      }
    }

    if (!_socket.isConnected) {
      _stopLocalMediaAndTimers();
      return;
    }

    _startTelemetryTimer();
    _sendTelemetryNow();

    _state = _state.copyWith(
      connectionStatus: LanCallConnectionStatus.connected,
      remotePeers: isCloud
          ? initialPeers
          : (initialPeers.isNotEmpty
                ? initialPeers
                : const <String, RemotePeerParticipant>{
                    'lan': RemotePeerParticipant(
                      peerId: 'lan',
                      role: 'desktop',
                    ),
                  }),
      statusMessage: isCloud
          ? (initialPeers.isEmpty
                ? 'Đã tạo $connectedTargetLabel (1/8 máy) — chờ Windows, Mac hoặc điện thoại khác vào phòng...'
                : (initialPeers.length >= 2
                      ? 'Đã vào $connectedTargetLabel (${initialPeers.length + 1} thiết bị đang gọi)!'
                      : 'Đã ghép cặp Video & Thoại trong $connectedTargetLabel!'))
          : 'Đã kết nối Video & Thoại với $connectedTargetLabel!',
      errorMessage: mediaWarning,
      clearError: mediaWarning == null,
    );
    notifyListeners();
  }

  Future<void> disconnectCall() async {
    _isCloudRoomHost = false;
    _stopLocalMediaAndTimers();
    await _socket.disconnect(notify: false, sendBye: !_state.isCloudRelayMode);
    _state = _state.copyWith(
      connectionStatus: LanCallConnectionStatus.idle,
      statusMessage: _state.isCloudRelayMode
          ? 'Đã rời phòng gọi Cloud.'
          : 'Đã kết thúc cuộc gọi LAN.',
      peerTelemetry: const PeerTelemetry(),
      remotePeers: const <String, RemotePeerParticipant>{},
      clearLocalVideo: true,
      clearRemoteVideo: true,
      clearError: true,
    );
    notifyListeners();
  }

  /// Bật / tắt AEC nóng ngay trong cuộc gọi để giảng viên nghe trực tiếp sự khác biệt.
  Future<void> setAecEnabled(bool enabled) async {
    final nextMode = enabled
        ? MobileAecCallMode.hardware
        : MobileAecCallMode.off;
    _state = _state.copyWith(aecMode: nextMode, clearError: true);
    notifyListeners();

    if (_state.isConnected && _enableNativeMedia) {
      final res = await _nativeAudio.setLanAec(
        enableAec: enabled,
        enableNs: enabled,
        speakerphone: _state.speakerphone,
      );
      if (res is AppError<bool>) {
        _state = _state.copyWith(errorMessage: res.failure.message);
        notifyListeners();
      }
    }
    _sendTelemetryNow();
  }

  Future<void> setSpeakerphone(bool speakerphone) async {
    _state = _state.copyWith(speakerphone: speakerphone);
    notifyListeners();
    if (_enableNativeMedia) {
      await _nativeAudio.setAudioRoute(
        speakerphone ? AudioRouteType.speakerphone : AudioRouteType.earpiece,
      );
      if (_state.isConnected) {
        await _nativeAudio.setLanAec(
          enableAec: _state.aecMode.isEnabled,
          enableNs: _state.aecMode.isEnabled,
          speakerphone: speakerphone,
        );
      }
    }
  }

  Future<void> setVideoEnabled(bool enabled) async {
    _state = _state.copyWith(
      videoEnabled: enabled,
      clearLocalVideo: !enabled,
      clearError: true,
    );
    notifyListeners();

    if (!_state.isConnected) return;
    _sendTelemetryNow();

    if (!_enableNativeMedia) return;
    if (enabled) {
      await _localCamSub?.cancel();
      _localCamSub = _nativeAudio.cameraJpegStream.listen(
        _handleLocalCameraJpeg,
      );
      final res = await _nativeAudio.startLanCamera(
        frontCamera: _state.useFrontCamera,
      );
      if (res is AppError<bool>) {
        await _localCamSub?.cancel();
        _localCamSub = null;
        _state = _state.copyWith(errorMessage: res.failure.message);
        notifyListeners();
      }
    } else {
      await _localCamSub?.cancel();
      _localCamSub = null;
      await _nativeAudio.stopLanCamera();
    }
  }

  /// Đảo nhanh giữa Camera trước (selfie) và Camera sau ngay trong cuộc gọi.
  Future<void> toggleCameraFacing() async {
    final nextFront = !_state.useFrontCamera;
    _state = _state.copyWith(useFrontCamera: nextFront, clearError: true);
    notifyListeners();

    if (!_state.isConnected || !_state.videoEnabled || !_enableNativeMedia) {
      return;
    }
    await _localCamSub?.cancel();
    _localCamSub = _nativeAudio.cameraJpegStream.listen(_handleLocalCameraJpeg);
    final res = await _nativeAudio.startLanCamera(frontCamera: nextFront);
    if (res is AppError<bool>) {
      await _localCamSub?.cancel();
      _localCamSub = null;
      _state = _state.copyWith(errorMessage: res.failure.message);
      notifyListeners();
    }
  }

  void setMicMuted(bool muted) {
    _state = _state.copyWith(micMuted: muted);
    notifyListeners();
  }

  void _handleLocalMicPcm(Uint8List pcmBytes) {
    if (!_state.isConnected) return;
    _lastLocalMicDb = _state.micMuted ? -60.0 : computePcm16RmsDb(pcmBytes);
    final payload = _state.micMuted ? Uint8List(pcmBytes.length) : pcmBytes;
    _returnEchoGuard.recordLocalTx(payload);
    _socket.sendAudioPcm(payload);
    _txAudioCount++;
  }

  void _handleLocalCameraJpeg(Uint8List jpegBytes) {
    if (!_state.isConnected || !_state.videoEnabled) return;
    _socket.sendVideoJpeg(jpegBytes);
    _txVideoCount++;
    _state = _state.copyWith(
      localVideoFrame: jpegBytes,
      txVideoFrames: _txVideoCount,
    );
    notifyListeners();
  }

  void _startTelemetryTimer() {
    _telemetryTimer?.cancel();
    _telemetryTimer = Timer.periodic(const Duration(milliseconds: 300), (_) {
      if (!_state.isConnected) return;
      _sendTelemetryNow();
      _state = _state.copyWith(
        localMicDb: _lastLocalMicDb,
        remoteAudioDb: _lastRemoteAudioDb,
        txAudioFrames: _txAudioCount,
        rxAudioFrames: _rxAudioCount,
        txVideoFrames: _txVideoCount,
        rxVideoFrames: _rxVideoCount,
      );
      notifyListeners();
    });
  }

  void _sendTelemetryNow() {
    if (!_socket.isConnected) return;
    final platformName = kIsWeb
        ? 'Web'
        : (Platform.isIOS
              ? 'iOS (VoiceProcessingIO)'
              : 'Android (AcousticEchoCanceler)');
    _socket.sendControlJson({
      'type': 'telemetry',
      'platform': platformName,
      'aec_enabled': _state.aecMode.isEnabled,
      'aec_mode': _state.aecMode.code,
      'erle_db': 0.0,
      'speakerphone': _state.speakerphone,
      'video_enabled': _state.videoEnabled,
    });
  }

  void _stopLocalMediaAndTimers() {
    _telemetryTimer?.cancel();
    _telemetryTimer = null;
    _localMicSub?.cancel();
    _localMicSub = null;
    _localCamSub?.cancel();
    _localCamSub = null;
    _audioMixer.clear();
    _returnEchoGuard.clear();
    if (_enableNativeMedia) {
      _nativeAudio.stopLanAudio();
      _nativeAudio.stopLanCamera();
    }
  }

  @override
  void dispose() {
    _stopLocalMediaAndTimers();
    _remoteAudioSub?.cancel();
    _remoteVideoSub?.cancel();
    _controlSub?.cancel();
    _disconnectSub?.cancel();
    _socket.dispose();
    super.dispose();
  }
}
