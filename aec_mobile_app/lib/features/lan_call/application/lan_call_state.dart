import 'dart:typed_data';

import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';

/// Trạng thái kết nối của tính năng Gọi Video & Thoại LAN.
enum LanCallConnectionStatus { idle, discovering, connecting, connected }

/// Immutable State của màn hình Gọi Video & Thoại LAN (Feature 3).
class LanCallState {
  const LanCallState({
    this.connectionStatus = LanCallConnectionStatus.idle,
    this.transportMode = CallTransportMode.lan,
    this.host = '',
    this.port = 8765,
    this.roomId = 'DGT501',
    this.cloudServerUrl = '',
    this.discoveredDesktops = const [],
    this.aecMode = MobileAecCallMode.hardware,
    this.speakerphone = true,
    this.videoEnabled = true,
    this.useFrontCamera = true,
    this.micMuted = false,
    this.localVideoFrame,
    this.remoteVideoFrame,
    this.localMicDb = -60.0,
    this.remoteAudioDb = -60.0,
    this.peerTelemetry = const PeerTelemetry(),
    this.remotePeers = const <String, RemotePeerParticipant>{},
    this.txAudioFrames = 0,
    this.rxAudioFrames = 0,
    this.txVideoFrames = 0,
    this.rxVideoFrames = 0,
    this.statusMessage =
        'Chọn Wi-Fi LAN (cùng mạng) hoặc Cloud (khác mạng 4G/5G ↔ Wi-Fi) rồi bấm Kết nối.',
    this.errorMessage,
  });

  final LanCallConnectionStatus connectionStatus;
  final CallTransportMode transportMode;
  final String host;
  final int port;
  final String roomId;
  final String cloudServerUrl;
  final List<DiscoveredDesktop> discoveredDesktops;
  final MobileAecCallMode aecMode;
  final bool speakerphone;
  final bool videoEnabled;
  final bool useFrontCamera;
  final bool micMuted;
  final Uint8List? localVideoFrame;
  final Uint8List? remoteVideoFrame;
  final double localMicDb;
  final double remoteAudioDb;
  final PeerTelemetry peerTelemetry;
  final Map<String, RemotePeerParticipant> remotePeers;
  final int txAudioFrames;
  final int rxAudioFrames;
  final int txVideoFrames;
  final int rxVideoFrames;
  final String statusMessage;
  final String? errorMessage;

  bool get isConnected => connectionStatus == LanCallConnectionStatus.connected;
  bool get isCloudRelayMode => transportMode == CallTransportMode.cloudRelay;
  bool get isWaitingForPeers =>
      isConnected && isCloudRelayMode && remotePeers.isEmpty;
  int get totalParticipants => isConnected
      ? (isCloudRelayMode
            ? remotePeers.length + 1
            : (remotePeers.isEmpty ? 2 : remotePeers.length + 1))
      : 0;
  bool get isBusy =>
      connectionStatus == LanCallConnectionStatus.discovering ||
      connectionStatus == LanCallConnectionStatus.connecting;

  LanCallState copyWith({
    LanCallConnectionStatus? connectionStatus,
    CallTransportMode? transportMode,
    String? host,
    int? port,
    String? roomId,
    String? cloudServerUrl,
    List<DiscoveredDesktop>? discoveredDesktops,
    MobileAecCallMode? aecMode,
    bool? speakerphone,
    bool? videoEnabled,
    bool? useFrontCamera,
    bool? micMuted,
    Uint8List? localVideoFrame,
    bool clearLocalVideo = false,
    Uint8List? remoteVideoFrame,
    bool clearRemoteVideo = false,
    double? localMicDb,
    double? remoteAudioDb,
    PeerTelemetry? peerTelemetry,
    Map<String, RemotePeerParticipant>? remotePeers,
    int? txAudioFrames,
    int? rxAudioFrames,
    int? txVideoFrames,
    int? rxVideoFrames,
    String? statusMessage,
    String? errorMessage,
    bool clearError = false,
  }) {
    return LanCallState(
      connectionStatus: connectionStatus ?? this.connectionStatus,
      transportMode: transportMode ?? this.transportMode,
      host: host ?? this.host,
      port: port ?? this.port,
      roomId: roomId ?? this.roomId,
      cloudServerUrl: cloudServerUrl ?? this.cloudServerUrl,
      discoveredDesktops: discoveredDesktops ?? this.discoveredDesktops,
      aecMode: aecMode ?? this.aecMode,
      speakerphone: speakerphone ?? this.speakerphone,
      videoEnabled: videoEnabled ?? this.videoEnabled,
      useFrontCamera: useFrontCamera ?? this.useFrontCamera,
      micMuted: micMuted ?? this.micMuted,
      localVideoFrame: clearLocalVideo
          ? null
          : (localVideoFrame ?? this.localVideoFrame),
      remoteVideoFrame: clearRemoteVideo
          ? null
          : (remoteVideoFrame ?? this.remoteVideoFrame),
      localMicDb: localMicDb ?? this.localMicDb,
      remoteAudioDb: remoteAudioDb ?? this.remoteAudioDb,
      peerTelemetry: peerTelemetry ?? this.peerTelemetry,
      remotePeers: remotePeers ?? this.remotePeers,
      txAudioFrames: txAudioFrames ?? this.txAudioFrames,
      rxAudioFrames: rxAudioFrames ?? this.rxAudioFrames,
      txVideoFrames: txVideoFrames ?? this.txVideoFrames,
      rxVideoFrames: rxVideoFrames ?? this.rxVideoFrames,
      statusMessage: statusMessage ?? this.statusMessage,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}
