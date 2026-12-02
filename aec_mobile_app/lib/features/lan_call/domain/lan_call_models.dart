import 'dart:math' as math;
import 'dart:typed_data';

/// Chế độ kết nối cuộc gọi: mạng LAN nội bộ hoặc Cloud Relay khác mạng.
enum CallTransportMode {
  lan('lan', 'Wi-Fi LAN'),
  cloudRelay('cloud_relay', 'Cloud (Khác mạng)');

  const CallTransportMode(this.code, this.label);

  final String code;
  final String label;
}

final RegExp _cloudRoomIdPattern = RegExp(r'^[A-Z0-9_-]{2,32}$');

/// Chuẩn hóa & kiểm tra mã phòng Cloud (`2..32` ký tự chữ không dấu, số, `-`, `_`).
String? normalizeCloudRoomId(String raw) {
  final cleaned = raw.trim().toUpperCase();
  if (!_cloudRoomIdPattern.hasMatch(cleaned)) {
    return null;
  }
  return cleaned;
}

/// Thiết bị Desktop AEC tìm thấy trong cùng mạng Wi-Fi LAN qua UDP Discovery.
class DiscoveredDesktop {
  const DiscoveredDesktop({
    required this.host,
    required this.port,
    required this.name,
  });

  final String host;
  final int port;
  final String name;

  String get displayLabel => '$name ($host:$port)';
}

/// Chế độ khử tiếng vang ở đầu Mobile trong cuộc gọi LAN.
enum MobileAecCallMode {
  hardware('hardware', 'Hardware AEC (Android/iOS)'),
  off('off', 'TẮT AEC (Nghe tiếng vọng)');

  const MobileAecCallMode(this.code, this.label);

  final String code;
  final String label;

  bool get isEnabled => this != MobileAecCallMode.off;
}

/// Chỉ số Telemetry nhận về từ Desktop Python qua gói tin điều khiển JSON.
class PeerTelemetry {
  const PeerTelemetry({
    this.platform = '',
    this.aecEnabled = true,
    this.aecMode = 'pbfdaf',
    this.erleDb = 0.0,
    this.micRmsDb = -60.0,
    this.outRmsDb = -60.0,
    this.dtdActive = false,
    this.videoEnabled = true,
  });

  final String platform;
  final bool aecEnabled;
  final String aecMode;
  final double erleDb;
  final double micRmsDb;
  final double outRmsDb;
  final bool dtdActive;
  final bool videoEnabled;

  factory PeerTelemetry.fromJson(Map<String, dynamic> json) {
    return PeerTelemetry(
      platform: json['platform']?.toString() ?? 'Desktop Python',
      aecEnabled: json['aec_enabled'] == true,
      aecMode: json['aec_mode']?.toString() ?? 'pbfdaf',
      erleDb: (json['erle_db'] as num?)?.toDouble() ?? 0.0,
      micRmsDb: (json['mic_rms_db'] as num?)?.toDouble() ?? -60.0,
      outRmsDb: (json['out_rms_db'] as num?)?.toDouble() ?? -60.0,
      dtdActive: json['dtd_active'] == true,
      videoEnabled: json.containsKey('video_enabled')
          ? json['video_enabled'] == true
          : true,
    );
  }
}

/// Một thành viên từ xa trong phòng họp Cloud/LAN nhiều người.
class RemotePeerParticipant {
  const RemotePeerParticipant({
    required this.peerId,
    this.role = 'peer',
    this.telemetry = const PeerTelemetry(),
    this.videoFrame,
  });

  final String peerId;
  final String role;
  final PeerTelemetry telemetry;
  final Uint8List? videoFrame;

  String get displayName {
    if (telemetry.platform.isNotEmpty) return telemetry.platform;
    final shortId = peerId.length > 6 ? peerId.substring(0, 6) : peerId;
    if (role == 'desktop') return 'Desktop ($shortId)';
    if (role == 'mobile') return 'Mobile ($shortId)';
    return 'Thiết bị ($shortId)';
  }

  RemotePeerParticipant copyWith({
    String? role,
    PeerTelemetry? telemetry,
    Uint8List? videoFrame,
    bool clearVideoFrame = false,
  }) {
    return RemotePeerParticipant(
      peerId: peerId,
      role: role ?? this.role,
      telemetry: telemetry ?? this.telemetry,
      videoFrame: clearVideoFrame ? null : (videoFrame ?? this.videoFrame),
    );
  }
}

/// Tính mức RMS (dBFS) từ mảng âm thanh Int16 Little-Endian PCM.
double computePcm16RmsDb(Uint8List pcmBytes, {double floorDb = -60.0}) {
  final sampleCount = pcmBytes.length ~/ 2;
  if (sampleCount == 0) return floorDb;

  final data = ByteData.sublistView(pcmBytes);
  var sumSq = 0.0;
  for (var i = 0; i < sampleCount; i++) {
    final s = data.getInt16(i * 2, Endian.little) / 32768.0;
    sumSq += s * s;
  }
  final rms = (sumSq / sampleCount);
  if (rms <= 1e-12) return floorDb;

  // 10 * log10(mean_sq) == 20 * log10(rms)
  final db = 10.0 * (math.log(rms) / math.ln10);
  return db < floorDb ? floorDb : db;
}
