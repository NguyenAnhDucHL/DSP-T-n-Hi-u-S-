import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Dịch vụ quét tự động máy chủ `aec_dsp_backend` trên cùng mạng Wi-Fi LAN qua UDP broadcast (`8781`).
class DspLanDiscoveryService {
  const DspLanDiscoveryService({required AppConfig appConfig})
    : _appConfig = appConfig;

  final AppConfig _appConfig;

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
}
