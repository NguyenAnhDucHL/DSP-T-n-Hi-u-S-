import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aec_mobile_app/app/app.dart';
import 'package:aec_mobile_app/app/bootstrap.dart';
import 'package:aec_mobile_app/core/config/app_config.dart';
import 'package:aec_mobile_app/data/services/lan_call_socket_service.dart';
import 'package:aec_mobile_app/data/services/native_audio_channel_service.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/features/lan_call/application/peer_audio_mixer.dart';
import 'package:aec_mobile_app/features/lan_call/application/return_echo_guard.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/lan_call_screen.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/lan_video_stage.dart';

void main() {
  group('LAN Call Binary Framing & TCP Socket Service', () {
    test(
      'LanPacketDecoder tách chuẩn gói tin khi bị phân mảnh và gộp chung nhiều gói',
      () {
        final audioPayload = Uint8List.fromList([1, 2, 3, 4, 5, 6]);
        final videoPayload = Uint8List.fromList([
          0xFF,
          0xD8,
          0x11,
          0x22,
          0xFF,
          0xD9,
        ]);
        final ctrlPkt = LanPacketCodec.encodeControlJson({
          'aec_enabled': true,
          'erle_db': 16.5,
        });

        final combined = BytesBuilder()
          ..add(LanPacketCodec.encode(LanPacketCodec.msgAudioPcm, audioPayload))
          ..add(
            LanPacketCodec.encode(LanPacketCodec.msgVideoJpeg, videoPayload),
          )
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
        final ctrlMap =
            jsonDecode(utf8.decode(decoded[2].payload)) as Map<String, dynamic>;
        expect(ctrlMap['aec_enabled'], isTrue);
        expect(ctrlMap['erle_db'], 16.5);
      },
    );

    test(
      'LanCallSocketService truyền nhận Audio + Video + Telemetry TCP 2 chiều thực tế',
      () async {
        final server = await ServerSocket.bind(InternetAddress.loopbackIPv4, 0);
        final serverReceivedTypes = <int>[];
        final serverGotAll = Completer<void>();

        server.listen((client) {
          final decoder = LanPacketDecoder();
          client.listen((chunk) {
            for (final pkt in decoder.addChunk(chunk)) {
              serverReceivedTypes.add(pkt.msgType);
              if (serverReceivedTypes.length == 3 &&
                  !serverGotAll.isCompleted) {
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
          socketService.sendVideoJpeg(
            Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xD9]),
          );
          socketService.sendControlJson({
            'platform': 'Flutter Test',
            'aec_enabled': false,
          });

          await serverGotAll.future.timeout(const Duration(seconds: 3));
          expect(serverReceivedTypes, [
            LanPacketCodec.msgAudioPcm,
            LanPacketCodec.msgVideoJpeg,
            LanPacketCodec.msgControlJson,
          ]);

          final rxVideo = await gotVideo.future.timeout(
            const Duration(seconds: 3),
          );
          final rxCtrl = await gotControl.future.timeout(
            const Duration(seconds: 3),
          );
          expect(rxVideo.length, 6);
          final telemetry = PeerTelemetry.fromJson(rxCtrl);
          expect(telemetry.aecEnabled, isTrue);
          expect(telemetry.erleDb, closeTo(19.2, 0.01));
        } finally {
          await socketService.dispose();
          await server.close();
        }
      },
    );

    test(
      'LanCallSocketService kết nối Cloud Relay WebSocket truyền nhận nhị phân + Token',
      () async {
        final httpServer = await HttpServer.bind(
          InternetAddress.loopbackIPv4,
          0,
        );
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

          final joined = await gotJoined.future.timeout(
            const Duration(seconds: 3),
          );
          expect(joined['type'], 'relay_peer_joined');
          expect(capturedPath, '/api/v1/ws/call/DGT501');
          expect(capturedRole, 'mobile');
          expect(capturedToken, 'secret-relay');

          socketService.sendAudioPcm(Uint8List.fromList([10, 20, 30, 40]));
          final rawAudio = await serverGotAudio.future.timeout(
            const Duration(seconds: 3),
          );
          expect(rawAudio[0], LanPacketCodec.msgAudioPcm);
        } finally {
          await socketService.dispose();
          await httpServer.close(force: true);
        }
      },
    );

    test(
      'LanCallController xóa khung Desktop khi nhận video_enabled=false và gửi ngay khi Mobile tắt cam',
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
                final ctrl =
                    jsonDecode(utf8.decode(pkt.payload))
                        as Map<String, dynamic>;
                if (ctrl['video_enabled'] == false &&
                    !mobileCamOffSent.isCompleted) {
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
          await controller.connectAndStartCall(
            hostOverride: '127.0.0.1',
            portOverride: server.port,
          );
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
      },
    );

    test(
      'LanCallController từ chối vào phòng Cloud khi Desktop chưa mở và chỉ kết nối khi nhận relay_peer_joined',
      () async {
        var mode = 'room_not_found';
        final httpServer = await HttpServer.bind(
          InternetAddress.loopbackIPv4,
          0,
        );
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
          expect(controller.state.errorMessage, contains('chưa được'));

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
      },
    );
  });

  group('LAN Call UI — AppShell Tab 3 & Nút Bật/Tắt AEC nóng', () {
    testWidgets(
      'Chuyển sang tab Gọi Online, đảo công tắc AEC nóng, đổi Cam trước/sau và chuyển sang Cloud Relay',
      (tester) async {
        final deps = await AppBootstrap.initialize(
          loadNativeCapabilities: false,
          autoConnectOnStart: false,
        );

        await tester.pumpWidget(AecMobileApp(dependencies: deps));
        await tester.pump();

        // Chuyển sang tab 3: Gọi Online
        await tester.tap(find.text('Gọi Online'));
        await tester.pump();

        expect(find.text('Điều khiển AEC nóng trong cuộc gọi'), findsOneWidget);
        expect(find.text('Mobile AEC: BẬT'), findsOneWidget);
        expect(deps.lanCallController.state.useFrontCamera, isTrue);

        // Bấm công tắc tắt AEC nóng để nghe tiếng vọng
        await tester.tap(find.textContaining('AEC MOBILE ĐANG BẬT'));
        await tester.pump();

        expect(deps.lanCallController.state.aecMode, MobileAecCallMode.off);
        expect(find.text('Mobile AEC: TẮT (Echo)'), findsOneWidget);

        // Bấm bật lại AEC
        await tester.tap(find.textContaining('AEC MOBILE ĐANG TẮT'));
        await tester.pump();

        expect(
          deps.lanCallController.state.aecMode,
          MobileAecCallMode.hardware,
        );
        expect(find.text('Mobile AEC: BẬT'), findsOneWidget);

        // Đổi sang Cam sau rồi quay lại Cam trước
        final lanScrollable = find
            .descendant(
              of: find.byType(LanCallScreen),
              matching: find.byType(Scrollable),
            )
            .first;
        final camSwitchFinder = find.byKey(
          const ValueKey<String>('call_camera_facing_toggle'),
        );
        await tester.scrollUntilVisible(
          camSwitchFinder,
          120,
          scrollable: lanScrollable,
        );
        await tester.ensureVisible(camSwitchFinder);
        await tester.pump();
        expect(find.text('Cam trước'), findsOneWidget);

        await tester.tap(camSwitchFinder);
        await tester.pump();
        expect(deps.lanCallController.state.useFrontCamera, isFalse);
        expect(find.text('Cam sau'), findsOneWidget);

        await tester.tap(camSwitchFinder);
        await tester.pump();
        expect(deps.lanCallController.state.useFrontCamera, isTrue);
        expect(find.text('Cam trước'), findsOneWidget);

        // Chuyển sang chế độ Cloud (Khác mạng) -> hiện ô Mã phòng Cloud
        await tester.scrollUntilVisible(
          find.text('Cloud (Khác mạng)'),
          250,
          scrollable: lanScrollable,
        );
        await tester.ensureVisible(find.text('Cloud (Khác mạng)'));
        await tester.pump();
        await tester.tap(find.text('Cloud (Khác mạng)'));
        await tester.pump();

        expect(
          deps.lanCallController.state.transportMode,
          CallTransportMode.cloudRelay,
        );
        expect(find.text('Tạo phòng Cloud'), findsOneWidget);
        expect(find.text('Vào phòng Cloud'), findsOneWidget);

        await tester.scrollUntilVisible(
          find.textContaining('Cloud Relay (Khác mạng)'),
          -250,
          scrollable: lanScrollable.first,
        );
        expect(find.textContaining('Cloud Relay (Khác mạng)'), findsOneWidget);
      },
    );
  });

  group('Multi-Peer Cloud Room — Audio Mixer, 3-Device Relay & Grid UI', () {
    test(
      'PeerAudioMixer truyền thẳng 1 nguồn và trộn cộng dồn + bão hòa khi có 2 nguồn',
      () async {
        final emitted = <Uint8List>[];
        final mixer = PeerAudioMixer(onMixedFrame: emitted.add);

        Uint8List makePcm(int value, int samples) {
          final data = ByteData(samples * 2);
          for (var i = 0; i < samples; i++) {
            data.setInt16(i * 2, value, Endian.little);
          }
          return data.buffer.asUint8List();
        }

        // 1 peer -> đi thẳng ngay lập tức không qua timer
        final single = makePcm(4000, 320);
        mixer.pushPcm16('p1', single);
        expect(emitted.length, 1);
        expect(emitted.first, single);

        // 2 peers -> bật chế độ trộn 20 ms và cộng dồn biên độ (20000 + 20000 -> clamp 32767)
        emitted.clear();
        mixer.pushPcm16('p2', makePcm(20000, 320));
        mixer.pushPcm16('p1', makePcm(20000, 320));
        await Future<void>.delayed(const Duration(milliseconds: 70));

        expect(emitted, isNotEmpty);
        final mixedView = ByteData.sublistView(emitted.first);
        expect(mixedView.getInt16(0, Endian.little), 32767);

        mixer.removePeer('p2');
        mixer.clear();
      },
    );

    test(
      'LanCallController xử lý phòng Cloud 3 máy (0x11/0x12/0x03) và giữ kết nối khi 1 máy rời đi',
      () async {
        final httpServer = await HttpServer.bind(
          InternetAddress.loopbackIPv4,
          0,
        );
        WebSocket? serverWs;
        final wsReady = Completer<void>();

        httpServer.listen((HttpRequest req) async {
          expect(req.uri.queryParameters['multi'], '1');
          serverWs = await WebSocketTransformer.upgrade(req);
          if (!wsReady.isCompleted) wsReady.complete();
          serverWs!.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_joined',
              'room_id': 'NHOM8',
              'self_peer_id': 'm1',
              'peer_id': 'm1',
              'peer_role': 'mobile',
              'peers': 3,
              'has_desktop_host': true,
              'peer_list': [
                {'peer_id': 'd1', 'role': 'desktop'},
                {'peer_id': 'm2', 'role': 'mobile'},
              ],
            }),
          );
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
          await controller.connectAndStartCall(roomIdOverride: 'NHOM8');
          await wsReady.future.timeout(const Duration(seconds: 3));
          expect(controller.state.isConnected, isTrue);
          expect(controller.state.remotePeers.length, 2);
          expect(controller.state.totalParticipants, 3);

          // Nhận video 0x12 và telemetry 0x03 của từng peer_id
          serverWs!.add(
            LanPacketCodec.encodeControlJson({
              'type': 'telemetry',
              'peer_id': 'd1',
              'peer_role': 'desktop',
              'platform': 'Windows Host',
              'aec_enabled': true,
              'erle_db': 18.4,
              'video_enabled': true,
            }),
          );
          serverWs!.add(
            LanPacketCodec.encodePeerMedia(
              LanPacketCodec.msgPeerVideoJpeg,
              'd1',
              Uint8List.fromList([0xFF, 0xD8, 0x10, 0x20, 0xFF, 0xD9]),
            ),
          );
          serverWs!.add(
            LanPacketCodec.encodePeerMedia(
              LanPacketCodec.msgPeerVideoJpeg,
              'm2',
              Uint8List.fromList([0xFF, 0xD8, 0x30, 0x40, 0xFF, 0xD9]),
            ),
          );
          serverWs!.add(
            LanPacketCodec.encodePeerMedia(
              LanPacketCodec.msgPeerAudioPcm,
              'd1',
              Uint8List(640),
            ),
          );
          await Future<void>.delayed(const Duration(milliseconds: 550));

          expect(
            controller.state.remotePeers['d1']?.telemetry.platform,
            'Windows Host',
          );
          expect(controller.state.remotePeers['d1']?.videoFrame, isNotNull);
          expect(controller.state.remotePeers['m2']?.videoFrame, isNotNull);
          expect(controller.state.rxAudioFrames, greaterThanOrEqualTo(1));

          // Mobile thứ 2 (m2) rời phòng nhưng Desktop host (d1) vẫn còn -> giữ kết nối!
          serverWs!.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_left',
              'room_id': 'NHOM8',
              'peer_id': 'm2',
              'peer_role': 'mobile',
              'peers': 2,
              'has_desktop_host': true,
              'peer_list': [
                {'peer_id': 'd1', 'role': 'desktop'},
              ],
            }),
          );
          await Future<void>.delayed(const Duration(milliseconds: 80));
          expect(controller.state.isConnected, isTrue);
          expect(controller.state.remotePeers.length, 1);
          expect(controller.state.remotePeers.containsKey('d1'), isTrue);

          // Desktop host (d1) đóng phòng -> Mobile tự ngắt sạch sẽ
          serverWs!.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_left',
              'room_id': 'NHOM8',
              'peer_id': 'd1',
              'peer_role': 'desktop',
              'peers': 1,
              'has_desktop_host': false,
              'peer_list': <Map<String, dynamic>>[],
            }),
          );
          await Future<void>.delayed(const Duration(milliseconds: 100));
          expect(controller.state.isConnected, isFalse);
        } finally {
          controller.dispose();
          await serverWs?.close();
          await httpServer.close(force: true);
        }
      },
    );

    testWidgets(
      'LanVideoStage hiển thị lưới nhiều ô khi có từ 2 máy đối phương',
      (tester) async {
        const multiState = LanCallState(
          connectionStatus: LanCallConnectionStatus.connected,
          transportMode: CallTransportMode.cloudRelay,
          roomId: 'NHOM8',
          remotePeers: {
            'd1': RemotePeerParticipant(
              peerId: 'd1',
              role: 'desktop',
              telemetry: PeerTelemetry(
                platform: 'Windows Host',
                aecEnabled: true,
                videoEnabled: false,
              ),
            ),
            'm2': RemotePeerParticipant(
              peerId: 'm2',
              role: 'mobile',
              telemetry: PeerTelemetry(
                platform: 'iPhone 15',
                aecEnabled: true,
                videoEnabled: false,
              ),
            ),
          },
        );

        await tester.pumpWidget(
          Directionality(
            textDirection: TextDirection.ltr,
            child: LanVideoStage(state: multiState),
          ),
        );
        await tester.pump();

        expect(find.text('3 máy trong phòng'), findsOneWidget);
        expect(find.textContaining('Windows Host'), findsOneWidget);
        expect(find.textContaining('iPhone 15'), findsOneWidget);
      },
    );

    test(
      'LanCallController chặn và báo cảnh báo đầy phòng khi nhận room_full (người thứ 9)',
      () async {
        final httpServer = await HttpServer.bind(
          InternetAddress.loopbackIPv4,
          0,
        );
        httpServer.listen((HttpRequest req) async {
          final ws = await WebSocketTransformer.upgrade(req);
          ws.add(
            LanPacketCodec.encodeControlJson({
              'type': 'room_full',
              'room_id': 'DGT501',
              'max_peers': 8,
              'detail': 'Phòng gọi Cloud #DGT501 đã đủ 8 thiết bị.',
            }),
          );
          await ws.close();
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
          await controller.connectAndStartCall(roomIdOverride: 'DGT501');
          expect(controller.state.isConnected, isFalse);
          expect(controller.state.errorMessage, contains('đã đủ 8 thiết bị'));
        } finally {
          controller.dispose();
          await httpServer.close(force: true);
        }
      },
    );

    test(
      'LanCallController hỗ trợ Mobile tạo phòng Cloud (action=create), chờ thành viên, giữ phòng mở & báo trùng mã',
      () async {
        var mode = 'create_ok';
        String? capturedAction;
        WebSocket? activeWs;
        final httpServer = await HttpServer.bind(
          InternetAddress.loopbackIPv4,
          0,
        );
        httpServer.listen((HttpRequest req) async {
          capturedAction = req.uri.queryParameters['action'];
          final ws = await WebSocketTransformer.upgrade(req);
          activeWs = ws;
          if (mode == 'already_exists') {
            ws.add(
              LanPacketCodec.encodeControlJson({
                'type': 'room_already_exists',
                'room_id': 'MOB99',
                'detail': 'Phòng gọi Cloud #MOB99 đã có người mở.',
              }),
            );
            await ws.close();
          } else {
            ws.add(
              LanPacketCodec.encodeControlJson({
                'type': 'relay_status',
                'room_id': 'MOB99',
                'self_peer_id': 'm_host',
                'peers': 1,
                'max_peers': 8,
                'room_created': true,
                'peer_connected': false,
                'peer_list': <Map<String, dynamic>>[],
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
          // 1. Tạo phòng trùng mã -> chặn & báo lỗi rõ ràng
          mode = 'already_exists';
          await controller.createCloudRoom(roomIdOverride: 'MOB99');
          expect(capturedAction, 'create');
          expect(controller.state.isConnected, isFalse);
          expect(controller.state.errorMessage, contains('đã có người mở'));

          // 2. Tạo phòng mới trên Mobile -> ở trạng thái phòng mở (1/8 máy đang chờ)
          mode = 'create_ok';
          await controller.createCloudRoom(roomIdOverride: 'MOB99');
          expect(capturedAction, 'create');
          expect(controller.state.isConnected, isTrue);
          expect(controller.state.isWaitingForPeers, isTrue);
          expect(controller.state.totalParticipants, 1);

          // 3. Một điện thoại khác vào phòng -> ghép cặp 2 máy
          activeWs!.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_joined',
              'room_id': 'MOB99',
              'peer_id': 'm_guest',
              'peer_role': 'mobile',
              'peers': 2,
              'peer_list': [
                {'peer_id': 'm_guest', 'role': 'mobile'},
              ],
            }),
          );
          await Future<void>.delayed(const Duration(milliseconds: 80));
          expect(controller.state.isWaitingForPeers, isFalse);
          expect(controller.state.totalParticipants, 2);

          // 4. Khách rời phòng -> chủ phòng Mobile vẫn giữ phòng mở để chờ người mới giống Windows
          activeWs!.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_left',
              'room_id': 'MOB99',
              'peer_id': 'm_guest',
              'peer_role': 'mobile',
              'peers': 1,
              'has_desktop_host': false,
              'peer_list': <Map<String, dynamic>>[],
            }),
          );
          await Future<void>.delayed(const Duration(milliseconds: 80));
          expect(controller.state.isConnected, isTrue);
          expect(controller.state.isWaitingForPeers, isTrue);
          expect(controller.state.totalParticipants, 1);

          await controller.disconnectCall();
          expect(controller.state.isConnected, isFalse);
        } finally {
          controller.dispose();
          await activeWs?.close();
          await httpServer.close(force: true);
        }
      },
    );

    testWidgets(
      'Khung PiP camera bản thân kéo thả tự do và tự hít về góc gần nhất',
      (tester) async {
        await tester.pumpWidget(
          const MaterialApp(
            home: Scaffold(
              body: SizedBox(
                width: 390,
                child: LanVideoStage(state: LanCallState()),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        final pipFinder = find.byKey(
          const ValueKey<String>('draggable_self_pip'),
        );
        expect(pipFinder, findsOneWidget);
        final initialTopLeft = tester.getTopLeft(pipFinder);
        // Mặc định nằm ở góc dưới phải
        expect(initialTopLeft.dx, greaterThan(200));
        expect(initialTopLeft.dy, greaterThan(120));

        // Kéo sang góc trên trái rồi thả -> tự hít gọn về góc trên trái
        await tester.drag(pipFinder, const Offset(-260, -140));
        await tester.pumpAndSettle();

        final snappedTopLeft = tester.getTopLeft(pipFinder);
        expect(snappedTopLeft.dx, lessThan(40));
        expect(snappedTopLeft.dy, lessThan(80));
      },
    );

    testWidgets(
      'Phòng 8 người hiển thị lưới 2×4 kiểu Meet/Teams, chạm để ghim Tiêu điểm và mở Toàn màn hình',
      (tester) async {
        final sevenPeers = <String, RemotePeerParticipant>{
          for (var i = 1; i <= 7; i++)
            'p$i': RemotePeerParticipant(
              peerId: 'p$i',
              role: i <= 2 ? 'desktop' : 'mobile',
              telemetry: PeerTelemetry(
                platform: i <= 2 ? 'Windows PC $i' : 'Mobile $i',
                aecEnabled: i.isOdd,
                videoEnabled: false,
              ),
            ),
        };
        final eightPersonState = LanCallState(
          connectionStatus: LanCallConnectionStatus.connected,
          transportMode: CallTransportMode.cloudRelay,
          roomId: 'MEET8',
          remotePeers: sevenPeers,
        );

        var fullscreenTapped = false;
        await tester.pumpWidget(
          MaterialApp(
            home: Scaffold(
              body: SingleChildScrollView(
                child: SizedBox(
                  width: 390,
                  child: LanVideoStage(
                    state: eightPersonState,
                    onToggleFullscreen: () => fullscreenTapped = true,
                  ),
                ),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        // 8 người trong phòng: 7 đối phương + ô "Bạn (Mobile)"
        expect(find.text('8 máy trong phòng'), findsOneWidget);
        expect(
          find.byKey(const ValueKey<String>('conference_tile_p1')),
          findsOneWidget,
        );
        expect(
          find.byKey(const ValueKey<String>('conference_tile_p7')),
          findsOneWidget,
        );
        expect(
          find.byKey(const ValueKey<String>('conference_tile___self__')),
          findsOneWidget,
        );
        expect(
          find.byKey(const ValueKey<String>('conference_spotlight_filmstrip')),
          findsNothing,
        );

        // Chạm vào ô p3 -> chuyển ngay sang chế độ Tiêu điểm (Spotlight) kèm dải phim cuộn ngang
        await tester.tap(
          find.byKey(const ValueKey<String>('conference_tile_p3')),
        );
        await tester.pumpAndSettle();

        expect(
          find.byKey(const ValueKey<String>('conference_spotlight_filmstrip')),
          findsOneWidget,
        );
        expect(find.byIcon(Icons.grid_view_rounded), findsOneWidget);

        // Bấm nút chuyển bố cục -> quay về chế độ Lưới 8 ô
        await tester.tap(
          find.byKey(const ValueKey<String>('conference_layout_toggle')),
        );
        await tester.pumpAndSettle();

        expect(
          find.byKey(const ValueKey<String>('conference_spotlight_filmstrip')),
          findsNothing,
        );
        expect(find.byIcon(Icons.view_carousel_rounded), findsOneWidget);

        // Bấm nút Toàn màn hình -> kích hoạt callback
        await tester.tap(
          find.byKey(const ValueKey<String>('conference_fullscreen_toggle')),
        );
        await tester.pump();
        expect(fullscreenTapped, isTrue);
      },
    );

    test(
      'LanCallController xử lý cả khi máy đối phương mất mạng và khi chính Mobile mất mạng (treo im lặng)',
      () async {
        var replyPong = true;
        WebSocket? serverWs;
        final wsReady = Completer<void>();
        final httpServer = await HttpServer.bind(
          InternetAddress.loopbackIPv4,
          0,
        );
        httpServer.listen((HttpRequest req) async {
          final ws = await WebSocketTransformer.upgrade(req);
          serverWs = ws;
          if (!wsReady.isCompleted) wsReady.complete();
          ws.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_joined',
              'room_id': 'NET8',
              'self_peer_id': 'm1',
              'peer_id': 'd1',
              'peer_role': 'desktop',
              'peers': 3,
              'peer_list': [
                {'peer_id': 'd1', 'role': 'desktop'},
                {'peer_id': 'm2', 'role': 'mobile'},
              ],
            }),
          );
          ws.listen((dynamic event) {
            if (replyPong &&
                event is List<int> &&
                event.isNotEmpty &&
                event[0] == LanPacketCodec.msgControlJson) {
              ws.add(LanPacketCodec.encodeControlJson(const {'type': 'pong'}));
            }
          });
        });

        final cfg = AppConfig.defaults();
        final controller = LanCallController(
          nativeAudioService: NativeAudioChannelService(appConfig: cfg),
          socketService: LanCallSocketService(
            cloudPingInterval: const Duration(milliseconds: 60),
            cloudLivenessTimeout: const Duration(milliseconds: 220),
          ),
          appConfig: cfg,
          enableNativeMedia: false,
        );
        controller.setTransportMode(CallTransportMode.cloudRelay);
        controller.setCloudServerUrl('http://127.0.0.1:${httpServer.port}');

        try {
          await controller.connectAndStartCall(roomIdOverride: 'NET8');
          await wsReady.future.timeout(const Duration(seconds: 3));
          expect(controller.state.isConnected, isTrue);
          expect(controller.state.remotePeers.length, 2);

          // 1. Khi mạng vẫn ổn định (server trả pong) -> giữ kết nối suốt > 300 ms
          await Future<void>.delayed(const Duration(milliseconds: 300));
          expect(controller.state.isConnected, isTrue);

          // 2. Máy đối phương (m2) mất mạng -> xóa riêng m2, báo rõ lý do, vẫn giữ cuộc gọi với d1
          serverWs!.add(
            LanPacketCodec.encodeControlJson({
              'type': 'relay_peer_left',
              'room_id': 'NET8',
              'peer_id': 'm2',
              'peer_role': 'mobile',
              'peers': 2,
              'reason': 'peer_network_lost',
              'peer_list': [
                {'peer_id': 'd1', 'role': 'desktop'},
              ],
            }),
          );
          await Future<void>.delayed(const Duration(milliseconds: 80));
          expect(controller.state.isConnected, isTrue);
          expect(controller.state.remotePeers.length, 1);
          expect(controller.state.statusMessage, contains('mất kết nối mạng'));

          // 3. Chính Mobile bị treo mạng im lặng (server ngừng phản hồi pong) -> tự ngắt & hiện errorMessage cảnh báo đỏ
          replyPong = false;
          await Future<void>.delayed(const Duration(milliseconds: 420));
          expect(controller.state.isConnected, isFalse);
          expect(controller.state.errorMessage, isNotNull);
          expect(controller.state.errorMessage, contains('Mất kết nối mạng'));
        } finally {
          controller.dispose();
          await serverWs?.close();
          await httpServer.close(force: true);
        }
      },
    );

    test(
      'LanCallSocketService.discoverDesktops tìm thấy Desktop đang mở UDP discovery',
      () async {
        final responder = await RawDatagramSocket.bind(
          InternetAddress.loopbackIPv4,
          0,
        );
        final sub = responder.listen((event) {
          if (event != RawSocketEvent.read) return;
          final dg = responder.receive();
          if (dg == null) return;
          final text = utf8.decode(dg.data);
          if (text.contains(LanPacketCodec.discoveryProbe)) {
            final reply = utf8.encode(
              jsonEncode(<String, dynamic>{
                'app': 'DGT501_AEC_DESKTOP',
                'host': '192.168.1.32',
                'port': 8765,
                'name': 'MacBook-Pro-AEC',
              }),
            );
            responder.send(reply, dg.address, dg.port);
          }
        });

        final svc = LanCallSocketService();
        try {
          final found = await svc.discoverDesktops(
            discoveryPort: responder.port,
            timeout: const Duration(milliseconds: 300),
            enableSubnetSweep: false,
          );
          expect(found.length, 1);
          expect(found.first.host, '192.168.1.32');
          expect(found.first.port, 8765);
          expect(found.first.name, 'MacBook-Pro-AEC');
        } finally {
          await sub.cancel();
          responder.close();
          svc.dispose();
        }
      },
    );

    test(
      'selectPrioritizedLanTargets ưu tiên Wi-Fi en0/wlan0 và loại trừ 4G/VPN (pdp_ip0, utun0)',
      () {
        final targets = LanCallSocketService.selectPrioritizedLanTargets(const [
          (name: 'pdp_ip0', ip: '10.12.34.56'),
          (name: 'utun0', ip: '10.88.0.2'),
          (name: 'utun3', ip: '172.16.4.9'),
          (name: 'awdl0', ip: '10.200.1.5'),
          (name: 'en0', ip: '192.168.1.22'),
          (name: 'en2', ip: '169.254.156.145'),
        ]);

        expect(targets.length, 1);
        expect(targets.first.name, 'en0');
        expect(targets.first.ip, '192.168.1.22');
        expect(targets.first.prefix, '192.168.1');
      },
    );

    test(
      'MobileReturnEchoGuard triệt tiếng vọng dội ngược từ Desktop nhưng giữ nguyên giọng đối phương khác',
      () {
        const sr = 16000;
        const frameSamples = 256;
        const totalFrames = 320; // 5.12 s
        const totalSamples = totalFrames * frameSamples;

        Float64List makeSpeech(double f0, int seed) {
          final rng = math.Random(seed);
          final out = Float64List(totalSamples);
          var pos = (0.05 * sr).round();
          while (pos < totalSamples) {
            final dur = ((0.08 + rng.nextDouble() * 0.14) * sr).round();
            final gap = ((0.06 + rng.nextDouble() * 0.22) * sr).round();
            final amp = 0.4 + rng.nextDouble() * 0.6;
            final end = math.min(totalSamples, pos + dur);
            for (var i = pos; i < end; i++) {
              final t = i / sr;
              final tone =
                  0.5 * math.sin(2 * math.pi * f0 * t) +
                  0.35 * math.sin(2 * math.pi * (2.1 * f0) * t) +
                  0.25 * (rng.nextDouble() * 2 - 1);
              out[i] = 0.22 * amp * tone;
            }
            pos = end + gap;
          }
          return out;
        }

        Uint8List slicePcm16(Float64List src, int frameIdx) {
          final bytes = Uint8List(frameSamples * 2);
          final bd = ByteData.sublistView(bytes);
          final start = frameIdx * frameSamples;
          for (var j = 0; j < frameSamples; j++) {
            final v = (src[start + j] * 32767.0).round().clamp(-32767, 32767);
            bd.setInt16(j * 2, v, Endian.little);
          }
          return bytes;
        }

        double energyOf(Uint8List pcm) {
          final bd = ByteData.sublistView(pcm);
          var sum = 0.0;
          final n = pcm.length ~/ 2;
          for (var j = 0; j < n; j++) {
            final s = bd.getInt16(j * 2, Endian.little) / 32768.0;
            sum += s * s;
          }
          return sum / math.max(1, n);
        }

        final tx = makeSpeech(180.0, 1);
        final other = makeSpeech(135.0, 99);
        const delaySamples = 20 * frameSamples; // 320 ms
        final echo = Float64List(totalSamples);
        for (var i = delaySamples; i < totalSamples; i++) {
          final s = tx[i - delaySamples];
          echo[i] = 0.45 * (s / (1.0 + 0.5 * s.abs()));
        }

        final guardEcho = MobileReturnEchoGuard();
        final guardOther = MobileReturnEchoGuard();
        final guardBypass = MobileReturnEchoGuard();

        var echoInPow = 0.0;
        var echoOutPow = 0.0;
        var otherInPow = 0.0;
        var otherOutPow = 0.0;
        var bypassOutPow = 0.0;

        for (var k = 0; k < totalFrames; k++) {
          final txBytes = slicePcm16(tx, k);
          final echoBytes = slicePcm16(echo, k);
          final otherBytes = slicePcm16(other, k);

          guardEcho.recordLocalTx(txBytes);
          guardOther.recordLocalTx(txBytes);
          guardBypass.recordLocalTx(txBytes);

          final outEcho = guardEcho.filterRemoteRx(
            'desk1',
            echoBytes,
            enabled: true,
          );
          final outOther = guardOther.filterRemoteRx(
            'desk2',
            otherBytes,
            enabled: true,
          );
          final outBypass = guardBypass.filterRemoteRx(
            'desk1',
            echoBytes,
            enabled: false,
          );

          if (k >= 120) {
            echoInPow += energyOf(echoBytes);
            echoOutPow += energyOf(outEcho);
            otherInPow += energyOf(otherBytes);
            otherOutPow += energyOf(outOther);
            bypassOutPow += energyOf(outBypass);
          }
        }

        final echoAttDb =
            10.0 *
            math.log((echoInPow + 1e-12) / (echoOutPow + 1e-12)) /
            math.ln10;
        final otherAttDb =
            10.0 *
            math.log((otherInPow + 1e-12) / (otherOutPow + 1e-12)) /
            math.ln10;

        expect(echoAttDb, greaterThan(12.0));
        expect(otherAttDb, lessThan(1.0));
        expect(bypassOutPow, closeTo(echoInPow, 1e-6));
      },
    );

    test(
      'MobileReturnEchoGuard triệt tiếng vọng dội ngược từ Desktop nhưng giữ nguyên giọng đối phương khác',
      () {
        const sr = 16000;
        const frameSamples = 256;
        const totalFrames = 320; // 5.12 s
        const totalSamples = totalFrames * frameSamples;

        Float64List makeSpeech(double f0, int seed) {
          final rng = math.Random(seed);
          final out = Float64List(totalSamples);
          var pos = (0.05 * sr).round();
          while (pos < totalSamples) {
            final dur = ((0.08 + rng.nextDouble() * 0.14) * sr).round();
            final gap = ((0.06 + rng.nextDouble() * 0.22) * sr).round();
            final amp = 0.4 + rng.nextDouble() * 0.6;
            final end = math.min(totalSamples, pos + dur);
            for (var i = pos; i < end; i++) {
              final t = i / sr;
              final tone =
                  0.5 * math.sin(2 * math.pi * f0 * t) +
                  0.35 * math.sin(2 * math.pi * (2.1 * f0) * t) +
                  0.25 * (rng.nextDouble() * 2 - 1);
              out[i] = 0.22 * amp * tone;
            }
            pos = end + gap;
          }
          return out;
        }

        Uint8List slicePcm16(Float64List src, int frameIdx) {
          final bytes = Uint8List(frameSamples * 2);
          final bd = ByteData.sublistView(bytes);
          final start = frameIdx * frameSamples;
          for (var j = 0; j < frameSamples; j++) {
            final v = (src[start + j] * 32767.0).round().clamp(-32767, 32767);
            bd.setInt16(j * 2, v, Endian.little);
          }
          return bytes;
        }

        double energyOf(Uint8List pcm) {
          final bd = ByteData.sublistView(pcm);
          var sum = 0.0;
          final n = pcm.length ~/ 2;
          for (var j = 0; j < n; j++) {
            final s = bd.getInt16(j * 2, Endian.little) / 32768.0;
            sum += s * s;
          }
          return sum / math.max(1, n);
        }

        final tx = makeSpeech(180.0, 1);
        final other = makeSpeech(135.0, 99);
        const delaySamples = 20 * frameSamples; // 320 ms
        final echo = Float64List(totalSamples);
        for (var i = delaySamples; i < totalSamples; i++) {
          final s = tx[i - delaySamples];
          echo[i] = 0.45 * (s / (1.0 + 0.5 * s.abs()));
        }

        final guardEcho = MobileReturnEchoGuard();
        final guardOther = MobileReturnEchoGuard();
        final guardBypass = MobileReturnEchoGuard();

        var echoInPow = 0.0;
        var echoOutPow = 0.0;
        var otherInPow = 0.0;
        var otherOutPow = 0.0;
        var bypassOutPow = 0.0;

        for (var k = 0; k < totalFrames; k++) {
          final txBytes = slicePcm16(tx, k);
          final echoBytes = slicePcm16(echo, k);
          final otherBytes = slicePcm16(other, k);

          guardEcho.recordLocalTx(txBytes);
          guardOther.recordLocalTx(txBytes);
          guardBypass.recordLocalTx(txBytes);

          final outEcho = guardEcho.filterRemoteRx(
            'desk1',
            echoBytes,
            enabled: true,
          );
          final outOther = guardOther.filterRemoteRx(
            'desk2',
            otherBytes,
            enabled: true,
          );
          final outBypass = guardBypass.filterRemoteRx(
            'desk1',
            echoBytes,
            enabled: false,
          );

          if (k >= 120) {
            echoInPow += energyOf(echoBytes);
            echoOutPow += energyOf(outEcho);
            otherInPow += energyOf(otherBytes);
            otherOutPow += energyOf(outOther);
            bypassOutPow += energyOf(outBypass);
          }
        }

        final echoAttDb =
            10.0 * math.log((echoInPow + 1e-12) / (echoOutPow + 1e-12)) / math.ln10;
        final otherAttDb =
            10.0 * math.log((otherInPow + 1e-12) / (otherOutPow + 1e-12)) / math.ln10;

        expect(echoAttDb, greaterThan(12.0));
        expect(otherAttDb, lessThan(1.0));
        expect(bypassOutPow, closeTo(echoInPow, 1e-6));
      },
    );
  });
}
