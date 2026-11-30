import 'dart:typed_data';

import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';

/// Trạng thái kết nối của tính năng Gọi Video & Thoại LAN.
enum LanCallConnectionStatus {
  idle,
  discovering,
  connecting,
  connected,
}

/// Immutable State của màn hình Gọi Video & Thoại LAN (Feature 3).
class LanCallState {
  const LanCallState({
    this.connectionStatus = LanCallConnectionStatus.idle,
    this.host = '',
    this.port = 8765,
    this.discoveredDesktops = const [],
    this.aecMode = MobileAecCallMode.hardware,
    this.speakerphone = true,
    this.videoEnabled = true,
    this.micMuted = false,
    this.localVideoFrame,
    this.remoteVideoFrame,
    this.localMicDb = -60.0,
    this.remoteAudioDb = -60.0,
    this.peerTelemetry = const PeerTelemetry(),
    this.txAudioFrames = 0,
    this.rxAudioFrames = 0,
    this.txVideoFrames = 0,
    this.rxVideoFrames = 0,
    this.statusMessage =
        'Bấm "Tìm máy tính trong LAN" hoặc nhập IP từ Desktop App rồi bấm Kết nối.',
    this.errorMessage,
  });

  final LanCallConnectionStatus connectionStatus;
  final String host;
  final int port;
  final List<DiscoveredDesktop> discoveredDesktops;
  final MobileAecCallMode aecMode;
  final bool speakerphone;
  final bool videoEnabled;
  final bool micMuted;
  final Uint8List? localVideoFrame;
  final Uint8List? remoteVideoFrame;
  final double localMicDb;
  final double remoteAudioDb;
  final PeerTelemetry peerTelemetry;
  final int txAudioFrames;
  final int rxAudioFrames;
  final int txVideoFrames;
  final int rxVideoFrames;
  final String statusMessage;
  final String? errorMessage;

  bool get isConnected => connectionStatus == LanCallConnectionStatus.connected;
  bool get isBusy =>
      connectionStatus == LanCallConnectionStatus.discovering ||
      connectionStatus == LanCallConnectionStatus.connecting;

  LanCallState copyWith({
    LanCallConnectionStatus? connectionStatus,
    String? host,
    int? port,
    List<DiscoveredDesktop>? discoveredDesktops,
    MobileAecCallMode? aecMode,
    bool? speakerphone,
    bool? videoEnabled,
    bool? micMuted,
    Uint8List? localVideoFrame,
    bool clearLocalVideo = false,
    Uint8List? remoteVideoFrame,
    bool clearRemoteVideo = false,
    double? localMicDb,
    double? remoteAudioDb,
    PeerTelemetry? peerTelemetry,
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
      host: host ?? this.host,
      port: port ?? this.port,
      discoveredDesktops: discoveredDesktops ?? this.discoveredDesktops,
      aecMode: aecMode ?? this.aecMode,
      speakerphone: speakerphone ?? this.speakerphone,
      videoEnabled: videoEnabled ?? this.videoEnabled,
      micMuted: micMuted ?? this.micMuted,
      localVideoFrame: clearLocalVideo ? null : (localVideoFrame ?? this.localVideoFrame),
      remoteVideoFrame: clearRemoteVideo ? null : (remoteVideoFrame ?? this.remoteVideoFrame),
      localMicDb: localMicDb ?? this.localMicDb,
      remoteAudioDb: remoteAudioDb ?? this.remoteAudioDb,
      peerTelemetry: peerTelemetry ?? this.peerTelemetry,
      txAudioFrames: txAudioFrames ?? this.txAudioFrames,
      rxAudioFrames: rxAudioFrames ?? this.rxAudioFrames,
      txVideoFrames: txVideoFrames ?? this.txVideoFrames,
      rxVideoFrames: rxVideoFrames ?? this.rxVideoFrames,
      statusMessage: statusMessage ?? this.statusMessage,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}
