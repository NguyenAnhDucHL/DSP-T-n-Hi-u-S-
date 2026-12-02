import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aec_mobile_app/app/app.dart';
import 'package:aec_mobile_app/app/bootstrap.dart';
import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/data/services/lan_call_socket_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/lan_call_screen.dart';

void main() {
  group('LAN Call Binary Framing & TCP Socket Service', () {
    test('LanPacketDecoder tách chuẩn gói tin khi bị phân mảnh và gộp chung nhiều gói', () {
      final audioPayload = Uint8List.fromList([1, 2, 3, 4, 5, 6]);
      final videoPayload = Uint8List.fromList([0xFF, 0xD8, 0x11, 0x22, 0xFF, 0xD9]);
      final ctrlPkt = LanPacketCodec.encodeControlJson({'aec_enabled': true, 'erle_db': 16.5});

      final combined = BytesBuilder()
        ..add(LanPacketCodec.encode(LanPacketCodec.msgAudioPcm, audioPayload))
        ..add(LanPacketCodec.encode(LanPacketCodec.msgVideoJpeg, videoPayload))
        ..add(ctrlPkt);
      final raw = combined.toBytes();

      // Chia nhỏ thành nhiều mảnh lẻ 3 byte để mô phỏng TCP fragmentation
      final decoder = LanPacketDecoder();
      final decoded = <LanDecodedPacket>[];
      for (var i = 0; i < raw.length; i += 3) {
        final end = (i + 3 > raw.length) ? raw.length : i + 3;
        decoded.addAll(decoder.addChunk(Uint8List.sublistView(raw, i, end)));
      }

      expect(decoded.length, 3);
      expect(decoded[0].msgType, LanPacketCodec.msgAudioPcm);
      expect(decoded[0].payload, audioPayload);
      expect(decoded[1].msgType, LanPacketCodec.msgVideoJpeg);
      expect(decoded[1].payload, videoPayload);
      expect(decoded[2].msgType, LanPacketCodec.msgControlJson);
      final ctrlMap = jsonDecode(utf8.decode(decoded[2].payload)) as Map<String, dynamic>;
      expect(ctrlMap['aec_enabled'], isTrue);
      expect(ctrlMap['erle_db'], 16.5);
    });

    test('LanCallSocketService truyền nhận Audio + Video + Telemetry TCP 2 chiều thực tế',
        () async {
      final server = await ServerSocket.bind(InternetAddress.loopbackIPv4, 0);
      final serverReceivedTypes = <int>[];
      final serverGotAll = Completer<void>();

      server.listen((client) {
        final decoder = LanPacketDecoder();
        client.listen((chunk) {
          for (final pkt in decoder.addChunk(chunk)) {
            serverReceivedTypes.add(pkt.msgType);
            if (serverReceivedTypes.length == 3 && !serverGotAll.isCompleted) {
              serverGotAll.complete();
            }
          }
        });
        // Server gửi ngược lại 1 gói Video JPEG và 1 gói Control JSON cho Mobile
        client.add(
          LanPacketCodec.encode(
            LanPacketCodec.msgVideoJpeg,
            Uint8List.fromList([0xFF, 0xD8, 0xAA, 0xBB, 0xFF, 0xD9]),
          ),
        );
        client.add(
          LanPacketCodec.encodeControlJson({
            'platform': 'Desktop Python (PBFDAF)',
            'aec_enabled': true,
            'erle_db': 19.2,
          }),
        );
      });

      final socketService = LanCallSocketService();
      final gotVideo = Completer<Uint8List>();
      final gotControl = Completer<Map<String, dynamic>>();

      socketService.onVideoReceived.listen((bytes) {
        if (!gotVideo.isCompleted) gotVideo.complete(bytes);
      });
      socketService.onControlReceived.listen((map) {
        if (!gotControl.isCompleted) gotControl.complete(map);
      });

      try {
        await socketService.connect('127.0.0.1', server.port);
        expect(socketService.isConnected, isTrue);

        socketService.sendAudioPcm(Uint8List(640));
        socketService.sendVideoJpeg(Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xD9]));
        socketService.sendControlJson({'platform': 'Flutter Test', 'aec_enabled': false});

        await serverGotAll.future.timeout(const Duration(seconds: 3));
        expect(serverReceivedTypes, [
          LanPacketCodec.msgAudioPcm,
          LanPacketCodec.msgVideoJpeg,
          LanPacketCodec.msgControlJson,
        ]);

        final rxVideo = await gotVideo.future.timeout(const Duration(seconds: 3));
        final rxCtrl = await gotControl.future.timeout(const Duration(seconds: 3));
        expect(rxVideo.length, 6);
        final telemetry = PeerTelemetry.fromJson(rxCtrl);
        expect(telemetry.aecEnabled, isTrue);
        expect(telemetry.erleDb, closeTo(19.2, 0.01));
      } finally {
        await socketService.dispose();
        await server.close();
      }
    });

    test('LanCallSocketService kết nối Cloud Relay WebSocket truyền nhận nhị phân + Token',
        () async {
      final httpServer = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      String? capturedPath;
      String? capturedRole;
      String? capturedToken;
      final serverGotAudio = Completer<Uint8List>();

      httpServer.listen((HttpRequest req) async {
        capturedPath = req.uri.path;
        capturedRole = req.uri.queryParameters['role'];
        capturedToken = req.headers.value('token');
        final ws = await WebSocketTransformer.upgrade(req);
        ws.add(
          LanPacketCodec.encodeControlJson({
            'type': 'relay_peer_joined',
            'room_id': 'DGT501',
            'peer_role': 'desktop',
            'peers': 2,
          }),
        );
        ws.listen((dynamic event) {
          if (event is List<int> && !serverGotAudio.isCompleted) {
            serverGotAudio.complete(Uint8List.fromList(event));
          }
        });
      });

      final socketService = LanCallSocketService();
      final gotJoined = Completer<Map<String, dynamic>>();
      socketService.onControlReceived.listen((map) {
        if (!gotJoined.isCompleted) gotJoined.complete(map);
      });

      try {
        await socketService.connectCloudRelay(
          serverUrl: 'http://127.0.0.1:${httpServer.port}',
          serverPort: httpServer.port,
          roomId: 'dgt501',
          apiKey: 'secret-relay',
        );
        expect(socketService.isConnected, isTrue);

        final joined = await gotJoined.future.timeout(const Duration(seconds: 3));
        expect(joined['type'], 'relay_peer_joined');
        expect(capturedPath, '/api/v1/ws/call/DGT501');
        expect(capturedRole, 'mobile');
        expect(capturedToken, 'secret-relay');

        socketService.sendAudioPcm(Uint8List.fromList([10, 20, 30, 40]));
        final rawAudio = await serverGotAudio.future.timeout(const Duration(seconds: 3));
        expect(rawAudio[0], LanPacketCodec.msgAudioPcm);
      } finally {
        await socketService.dispose();
        await httpServer.close(force: true);
      }
    });

    test('LanCallController xóa khung Desktop khi nhận video_enabled=false và gửi ngay khi Mobile tắt cam',
        () async {
      final server = await ServerSocket.bind(InternetAddress.loopbackIPv4, 0);
      Socket? serverPeer;
      final peerConnected = Completer<void>();
      final mobileCamOffSent = Completer<void>();

      server.listen((client) {
        serverPeer = client;
        if (!peerConnected.isCompleted) peerConnected.complete();
        final decoder = LanPacketDecoder();
        client.listen((chunk) {
          for (final pkt in decoder.addChunk(chunk)) {
            if (pkt.msgType == LanPacketCodec.msgControlJson) {
              final ctrl = jsonDecode(utf8.decode(pkt.payload)) as Map<String, dynamic>;
              if (ctrl['video_enabled'] == false && !mobileCamOffSent.isCompleted) {
                mobileCamOffSent.complete();
              }
            }
          }
        });
      });

      final cfg = AppConfig.defaults();
      final controller = LanCallController(
        nativeAudioService: NativeAudioChannelService(appConfig: cfg),
        socketService: LanCallSocketService(),
        appConfig: cfg,
        enableNativeMedia: false,
      );

      try {
        await controller.connectAndStartCall(hostOverride: '127.0.0.1', portOverride: server.port);
        await peerConnected.future.timeout(const Duration(seconds: 3));
        expect(controller.state.isConnected, isTrue);

        // 1. Desktop gửi khung JPEG -> Mobile hiển thị
        serverPeer!.add(
          LanPacketCodec.encode(
            LanPacketCodec.msgVideoJpeg,
            Uint8List.fromList([0xFF, 0xD8, 0x11, 0x22, 0xFF, 0xD9]),
          ),
        );
        await Future<void>.delayed(const Duration(milliseconds: 80));
        expect(controller.state.remoteVideoFrame, isNotNull);

        // 2. Desktop tắt camera -> Mobile xóa khung cũ và bỏ qua khung đến muộn
        serverPeer!.add(
          LanPacketCodec.encodeControlJson({
            'platform': 'Desktop Python (PBFDAF)',
            'aec_enabled': true,
            'video_enabled': false,
          }),
        );
        await Future<void>.delayed(const Duration(milliseconds: 80));
        expect(controller.state.peerTelemetry.videoEnabled, isFalse);
        expect(controller.state.remoteVideoFrame, isNull);

        serverPeer!.add(
          LanPacketCodec.encode(
            LanPacketCodec.msgVideoJpeg,
            Uint8List.fromList([0xFF, 0xD8, 0x99, 0x88, 0xFF, 0xD9]),
          ),
        );
        await Future<void>.delayed(const Duration(milliseconds: 60));
        expect(controller.state.remoteVideoFrame, isNull);

        // 3. Mobile bấm tắt camera -> gửi ngay gói video_enabled=false sang Desktop
        await controller.setVideoEnabled(false);
        await mobileCamOffSent.future.timeout(const Duration(seconds: 2));
      } finally {
        controller.dispose();
        await serverPeer?.close();
        await server.close();
      }
    });

    test('LanCallController từ chối vào phòng Cloud khi Desktop chưa mở và chỉ kết nối khi nhận relay_peer_joined',
        () async {
      var mode = 'room_not_found';
      final httpServer = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      httpServer.listen((HttpRequest req) async {
        final ws = await WebSocketTransformer.upgrade(req);
        if (mode == 'room_not_found') {
          ws.add(
            LanPacketCodec.encodeControlJson({
              'type': 'room_not_found',
              'room_id': 'DGT501',
              'detail': 'Phòng gọi Cloud #DGT501 chưa được mở trên Desktop.',
            }),
          );
          await ws.close();
        } else if (mode == 'waiting_only') {
          ws.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_status',
              'room_id': 'DGT501',
              'peers': 1,
              'peer_connected': false,
            }),
          );
        } else {
          ws.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_joined',
              'room_id': 'DGT501',
              'peer_role': 'desktop',
              'peers': 2,
            }),
          );
        }
      });

      final cfg = AppConfig.defaults();
      final controller = LanCallController(
        nativeAudioService: NativeAudioChannelService(appConfig: cfg),
        socketService: LanCallSocketService(),
        appConfig: cfg,
        enableNativeMedia: false,
      );
      controller.setTransportMode(CallTransportMode.cloudRelay);
      controller.setCloudServerUrl('http://127.0.0.1:${httpServer.port}');

      try {
        // 1. Server trả room_not_found -> Mobile ở nguyên idle và báo lỗi rõ ràng
        mode = 'room_not_found';
        await controller.connectAndStartCall(roomIdOverride: 'DGT501');
        expect(controller.state.isConnected, isFalse);
        expect(controller.state.errorMessage, contains('chưa được mở'));

        // 2. Server cũ trả relay_status(peer_connected: false) -> Mobile vẫn từ chối, không vào phòng rỗng
        mode = 'waiting_only';
        await controller.connectAndStartCall(roomIdOverride: 'DGT501');
        expect(controller.state.isConnected, isFalse);
        expect(controller.state.errorMessage, contains('chưa được mở'));

        // 3. Desktop đã mở phòng -> Server trả relay_peer_joined -> Mobile kết nối thành công
        mode = 'joined';
        await controller.connectAndStartCall(roomIdOverride: 'DGT501');
        expect(controller.state.isConnected, isTrue);
        expect(controller.state.errorMessage, isNull);
        await controller.disconnectCall();
      } finally {
        controller.dispose();
        await httpServer.close(force: true);
      }
    });
  });

  group('LAN Call UI — AppShell Tab 3 & Nút Bật/Tắt AEC nóng', () {
    testWidgets('Chuyển sang tab Gọi LAN, đảo công tắc AEC nóng và chuyển sang Cloud Relay',
        (tester) async {
      final deps = await AppBootstrap.initialize(
        loadNativeCapabilities: false,
        autoConnectOnStart: false,
      );

      await tester.pumpWidget(AecMobileApp(dependencies: deps));
      await tester.pump();

      // Chuyển sang tab 3: Gọi LAN
      await tester.tap(find.text('Gọi LAN'));
      await tester.pump();

      expect(find.text('Điều khiển AEC nóng trong cuộc gọi'), findsOneWidget);
      expect(find.text('Mobile AEC: BẬT'), findsOneWidget);

      // Bấm công tắc tắt AEC nóng để nghe tiếng vọng
      await tester.tap(find.textContaining('AEC MOBILE ĐANG BẬT'));
      await tester.pump();

      expect(deps.lanCallController.state.aecMode, MobileAecCallMode.off);
      expect(find.text('Mobile AEC: TẮT (Echo)'), findsOneWidget);

      // Bấm bật lại AEC
      await tester.tap(find.textContaining('AEC MOBILE ĐANG TẮT'));
      await tester.pump();

      expect(deps.lanCallController.state.aecMode, MobileAecCallMode.hardware);
      expect(find.text('Mobile AEC: BẬT'), findsOneWidget);

      // Chuyển sang chế độ Cloud (Khác mạng) -> hiện ô Mã phòng Cloud
      final lanScrollable = find.descendant(
        of: find.byType(LanCallScreen),
        matching: find.byType(Scrollable),
      );
      await tester.scrollUntilVisible(
        find.text('Cloud (Khác mạng)'),
        250,
        scrollable: lanScrollable,
      );
      await tester.ensureVisible(find.text('Cloud (Khác mạng)'));
      await tester.pump();
      await tester.tap(find.text('Cloud (Khác mạng)'));
      await tester.pump();

      expect(deps.lanCallController.state.transportMode, CallTransportMode.cloudRelay);
      expect(find.text('Vào phòng & Gọi qua Cloud'), findsOneWidget);

      await tester.scrollUntilVisible(
        find.textContaining('Cloud Relay (Khác mạng)'),
        -250,
        scrollable: lanScrollable.first,
      );
      expect(find.textContaining('Cloud Relay (Khác mạng)'), findsOneWidget);
    });
  });
}
