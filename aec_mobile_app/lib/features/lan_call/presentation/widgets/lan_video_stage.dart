import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/conference_peer_tile.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/draggable_self_pip.dart';

/// Chế độ bố cục phòng họp nhiều người (giống Google Meet / Microsoft Teams).
enum ConferenceLayoutMode {
  /// Hiển thị tất cả thành viên (tối đa 8 ô gồm cả "Bạn") dạng lưới đều 2 cột.
  grid,

  /// Ghim 1 người lên khung lớn chính + dải phim cuộn ngang các thành viên còn lại bên dưới.
  spotlight,
}

/// Khung hiển thị Video 2 chiều & Phòng họp nhiều người (tối đa 8 máy):
/// - Idle / 1–1: Toàn khung đối phương + khung camera bản thân (`DraggableSelfPip`) kéo thả hít 4 góc.
/// - 3–8 máy: Lưới Google Meet / Teams (`Lưới`) hoặc Ghim người nói (`Tiêu điểm` + dải cuộn ngang),
///   chạm vào bất kỳ ô nào để ghim/chuyển người trình bày, kèm nút Toàn màn hình.
class LanVideoStage extends StatefulWidget {
  const LanVideoStage({
    super.key,
    required this.state,
    this.isFullscreen = false,
    this.onToggleFullscreen,
    this.initialLayoutMode = ConferenceLayoutMode.grid,
  });

  final LanCallState state;
  final bool isFullscreen;
  final VoidCallback? onToggleFullscreen;
  final ConferenceLayoutMode initialLayoutMode;

  @override
  State<LanVideoStage> createState() => _LanVideoStageState();
}

class _LanVideoStageState extends State<LanVideoStage> {
  late ConferenceLayoutMode _layoutMode;
  String? _pinnedTileId;

  @override
  void initState() {
    super.initState();
    _layoutMode = widget.initialLayoutMode;
  }

  List<ConferenceTileData> _buildConferenceTiles(LanCallState s) {
    final tiles = <ConferenceTileData>[
      for (final peer in s.remotePeers.values)
        ConferenceTileData(
          id: peer.peerId,
          displayName: peer.displayName,
          role: peer.role,
          videoFrame: peer.videoFrame,
          videoEnabled: peer.telemetry.videoEnabled,
          aecEnabled: peer.telemetry.aecEnabled,
          erleDb: peer.telemetry.erleDb,
        ),
      ConferenceTileData(
        id: ConferenceTileData.localTileId,
        displayName: 'Bạn (Mobile)',
        role: 'self',
        videoFrame: s.localVideoFrame,
        videoEnabled: s.videoEnabled,
        aecEnabled: s.aecMode.isEnabled,
        micMuted: s.micMuted,
        isLocal: true,
      ),
    ];
    return tiles;
  }

  double _computeInlineHeight(bool isMultiParty, int tileCount) {
    if (!isMultiParty) return 276.0;
    if (_layoutMode == ConferenceLayoutMode.spotlight) return 388.0;
    final rows = (tileCount / 2).ceil();
    if (rows <= 2) return 340.0;
    if (rows == 3) return 410.0;
    return 468.0; // 7–8 người: 4 hàng × 2 cột gọn rõ từng ô
  }

  void _pinTile(String tileId) {
    setState(() {
      if (_layoutMode == ConferenceLayoutMode.spotlight &&
          _pinnedTileId == tileId) {
        _layoutMode = ConferenceLayoutMode.grid;
        _pinnedTileId = null;
      } else {
        _pinnedTileId = tileId;
        _layoutMode = ConferenceLayoutMode.spotlight;
      }
    });
  }

  void _toggleLayoutMode() {
    setState(() {
      if (_layoutMode == ConferenceLayoutMode.grid) {
        _layoutMode = ConferenceLayoutMode.spotlight;
      } else {
        _layoutMode = ConferenceLayoutMode.grid;
        _pinnedTileId = null;
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.state;
    final peers = s.remotePeers.values.toList(growable: false);
    final isMultiParty = s.isConnected && peers.length >= 2;
    final allTiles = isMultiParty ? _buildConferenceTiles(s) : const <ConferenceTileData>[];
    final stageHeight = widget.isFullscreen
        ? null
        : _computeInlineHeight(isMultiParty, allTiles.length);

    final stageBody = Container(
      height: stageHeight,
      color: const Color(0xFF0F172A),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final stageSize = Size(constraints.maxWidth, constraints.maxHeight);
          return Stack(
            fit: StackFit.expand,
            children: [
              if (isMultiParty)
                _layoutMode == ConferenceLayoutMode.grid
                    ? _buildMeetGrid(allTiles)
                    : _buildSpotlightLayout(allTiles)
              else
                _buildSingleOrIdleStage(s),
              _buildTopOverlayBar(s, isMultiParty),
              if (s.isConnected && !isMultiParty && !s.isWaitingForPeers)
                _buildSinglePeerTelemetryPill(s),
              if (!isMultiParty)
                DraggableSelfPip(
                  stageSize: stageSize,
                  localVideoFrame: s.localVideoFrame,
                  videoEnabled: s.videoEnabled,
                  micMuted: s.micMuted,
                  topSafeInset: 46.0,
                ),
            ],
          );
        },
      ),
    );

    if (widget.isFullscreen) {
      return stageBody;
    }
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.lg),
      child: stageBody,
    );
  }

  Widget _buildSingleOrIdleStage(LanCallState s) {
    if (s.remoteVideoFrame != null &&
        s.peerTelemetry.videoEnabled &&
        !s.isWaitingForPeers) {
      return Image.memory(
        s.remoteVideoFrame!,
        fit: BoxFit.cover,
        gaplessPlayback: true,
      );
    }

    // Dành khoảng trống an toàn phía trên/dưới để ô PiP góc dưới phải không đè lên chữ
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 48, 104, 24),
      child: Align(
        alignment: Alignment.centerLeft,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              s.isWaitingForPeers
                  ? Icons.meeting_room_outlined
                  : (s.isConnected
                        ? (s.peerTelemetry.videoEnabled
                              ? Icons.videocam_outlined
                              : Icons.videocam_off_outlined)
                        : (s.isCloudRelayMode
                              ? Icons.cloud_outlined
                              : Icons.wifi_tethering)),
              color: const Color(0xFF94A3B8),
              size: 38,
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              s.isWaitingForPeers
                  ? 'Phòng Cloud #${s.roomId} đã tạo (1/8 máy)\nĐang chờ Windows, Mac hoặc điện thoại khác bấm "Vào phòng Cloud"...'
                  : (s.isConnected
                        ? (s.peerTelemetry.videoEnabled
                              ? 'Đã kết nối âm thanh 2 chiều\nĐang chờ khung hình từ đối phương'
                              : 'Camera đối phương đang TẮT\nÂm thanh 2 chiều và AEC vẫn đang hoạt động')
                        : (s.isCloudRelayMode
                              ? 'Phòng họp Cloud Relay (Khác mạng) · tối đa 8 máy\n4G/5G ↔ Wi-Fi · Mã phòng #${s.roomId.isEmpty ? "DGT501" : s.roomId}'
                              : 'Gọi Video & Thoại qua Wi-Fi LAN nội bộ\nDesktop Python ↔ Mobile Android/iOS')),
              style: const TextStyle(
                color: Color(0xFFCBD5E1),
                fontSize: 13,
                height: 1.35,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              'Kéo khung "Bạn" để di chuyển 4 góc · Nhấn đúp để thu gọn',
              style: TextStyle(
                color: const Color(0xFF94A3B8).withValues(alpha: 0.85),
                fontSize: 10.5,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildTopOverlayBar(LanCallState s, bool isMultiParty) {
    final aecOn = s.aecMode.isEnabled;
    final aecLabel = isMultiParty
        ? (aecOn ? 'AEC: BẬT' : 'AEC: TẮT')
        : (aecOn ? 'Mobile AEC: BẬT' : 'Mobile AEC: TẮT (Echo)');
    return Positioned(
      top: 8,
      left: 8,
      right: 8,
      child: Row(
        children: [
          Expanded(
            child: Align(
              alignment: Alignment.centerLeft,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
                decoration: BoxDecoration(
                  color: (aecOn ? AppColors.stateSuccess : AppColors.stateDanger)
                      .withValues(alpha: 0.90),
                  borderRadius: BorderRadius.circular(AppRadius.pill),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      aecOn ? Icons.verified_user : Icons.warning_amber_rounded,
                      color: Colors.white,
                      size: 13,
                    ),
                    const SizedBox(width: 4),
                    Flexible(
                      child: Text(
                        aecLabel,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          const SizedBox(width: 6),
          if (isMultiParty || s.isWaitingForPeers)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 5),
              decoration: BoxDecoration(
                color: Colors.black.withValues(alpha: 0.72),
                borderRadius: BorderRadius.circular(AppRadius.pill),
              ),
              child: Text(
                s.isWaitingForPeers
                    ? '1/8 máy · Đang chờ'
                    : '${s.totalParticipants} máy trong phòng',
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 10,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          if (isMultiParty) ...[
            const SizedBox(width: 4),
            Semantics(
              button: true,
              label: _layoutMode == ConferenceLayoutMode.grid
                  ? 'Chuyển sang chế độ Tiêu điểm'
                  : 'Chuyển sang chế độ Lưới',
              child: GestureDetector(
                key: const ValueKey<String>('conference_layout_toggle'),
                onTap: _toggleLayoutMode,
                child: Container(
                  padding: const EdgeInsets.all(5),
                  decoration: BoxDecoration(
                    color: const Color(0xFF1E293B).withValues(alpha: 0.92),
                    shape: BoxShape.circle,
                    border: Border.all(
                      color: Colors.white.withValues(alpha: 0.30),
                    ),
                  ),
                  child: Icon(
                    _layoutMode == ConferenceLayoutMode.grid
                        ? Icons.view_carousel_rounded
                        : Icons.grid_view_rounded,
                    color: Colors.white,
                    size: 15,
                  ),
                ),
              ),
            ),
          ],
          if (widget.onToggleFullscreen != null) ...[
            const SizedBox(width: 4),
            Semantics(
              button: true,
              label: widget.isFullscreen ? 'Thu nhỏ' : 'Toàn màn hình',
              child: GestureDetector(
                key: const ValueKey<String>('conference_fullscreen_toggle'),
                onTap: widget.onToggleFullscreen,
                child: Container(
                  padding: const EdgeInsets.all(5),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.72),
                    shape: BoxShape.circle,
                    border: Border.all(
                      color: Colors.white.withValues(alpha: 0.25),
                    ),
                  ),
                  child: Icon(
                    widget.isFullscreen
                        ? Icons.fullscreen_exit
                        : Icons.fullscreen,
                    color: Colors.white,
                    size: 15,
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildSinglePeerTelemetryPill(LanCallState s) {
    return Positioned(
      bottom: 10,
      left: 10,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(
          color: Colors.black.withValues(alpha: 0.65),
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        child: Text(
          'Đối phương AEC: ${s.peerTelemetry.aecEnabled ? "BẬT" : "TẮT"} · '
          'ERLE ${s.peerTelemetry.erleDb >= 0 ? "+" : ""}${s.peerTelemetry.erleDb.toStringAsFixed(1)} dB',
          style: const TextStyle(
            color: Colors.white,
            fontSize: 11,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
    );
  }

  /// Lưới Google Meet / Microsoft Teams: tối đa 8 ô (2×2 cho 3–4, 2×3 cho 5–6, 2×4 cho 7–8).
  Widget _buildMeetGrid(List<ConferenceTileData> tiles) {
    final rowCount = (tiles.length / 2).ceil();
    final isDense = tiles.length >= 7 && !widget.isFullscreen;
    return Padding(
      padding: const EdgeInsets.fromLTRB(6, 42, 6, 6),
      child: Column(
        children: List<Widget>.generate(rowCount, (rowIdx) {
          final start = rowIdx * 2;
          final end = (start + 2 > tiles.length) ? tiles.length : start + 2;
          final rowTiles = tiles.sublist(start, end);
          return Expanded(
            child: Padding(
              padding: EdgeInsets.only(top: rowIdx == 0 ? 0 : 6),
              child: Row(
                children: [
                  for (var i = 0; i < rowTiles.length; i++) ...[
                    if (i > 0) const SizedBox(width: 6),
                    Expanded(
                      child: ConferencePeerTile(
                        tile: rowTiles[i],
                        compact: isDense,
                        onTap: () => _pinTile(rowTiles[i].id),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          );
        }),
      ),
    );
  }

  /// Chế độ Tiêu điểm (Teams / Meet Speaker View): 1 người ghim lớn + dải cuộn ngang ở dưới.
  Widget _buildSpotlightLayout(List<ConferenceTileData> tiles) {
    final pinned = tiles.firstWhere(
      (t) => t.id == _pinnedTileId,
      orElse: () => tiles.first,
    );
    final strip = tiles.where((t) => t.id != pinned.id).toList(growable: false);

    return Padding(
      padding: const EdgeInsets.fromLTRB(6, 42, 6, 6),
      child: Column(
        children: [
          Expanded(
            child: ConferencePeerTile(
              tile: pinned,
              isPinned: true,
              onTap: () => _pinTile(pinned.id),
            ),
          ),
          if (strip.isNotEmpty) ...[
            const SizedBox(height: 6),
            SizedBox(
              key: const ValueKey<String>('conference_spotlight_filmstrip'),
              height: widget.isFullscreen ? 112 : 92,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: strip.length,
                separatorBuilder: (_, _) => const SizedBox(width: 6),
                itemBuilder: (_, idx) {
                  final peerTile = strip[idx];
                  return SizedBox(
                    width: widget.isFullscreen ? 118 : 108,
                    child: ConferencePeerTile(
                      tile: peerTile,
                      compact: true,
                      onTap: () => _pinTile(peerTile.id),
                    ),
                  );
                },
              ),
            ),
          ],
        ],
      ),
    );
  }
}
