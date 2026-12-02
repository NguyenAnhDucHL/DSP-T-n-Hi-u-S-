import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';

/// Dữ liệu hiển thị hợp nhất cho 1 ô thành viên (bản thân hoặc máy đối phương) trong lưới họp.
class ConferenceTileData {
  const ConferenceTileData({
    required this.id,
    required this.displayName,
    required this.role,
    required this.videoFrame,
    required this.videoEnabled,
    required this.aecEnabled,
    this.micMuted = false,
    this.isLocal = false,
    this.erleDb,
  });

  static const String localTileId = '__self__';

  final String id;
  final String displayName;
  final String role;
  final Uint8List? videoFrame;
  final bool videoEnabled;
  final bool aecEnabled;
  final bool micMuted;
  final bool isLocal;
  final double? erleDb;
}

/// Một ô thành viên theo phong cách Google Meet / Microsoft Teams (chạm để ghim lên Tiêu điểm).
class ConferencePeerTile extends StatelessWidget {
  const ConferencePeerTile({
    super.key,
    required this.tile,
    this.isPinned = false,
    this.compact = false,
    this.onTap,
  });

  final ConferenceTileData tile;
  final bool isPinned;
  final bool compact;
  final VoidCallback? onTap;

  IconData _avatarIcon() {
    if (tile.isLocal) return Icons.person;
    if (tile.role == 'desktop') return Icons.laptop_mac;
    return Icons.smartphone;
  }

  Color _avatarBgColor() {
    if (tile.isLocal) return const Color(0xFF0F766E);
    if (tile.role == 'desktop') return const Color(0xFF4338CA);
    return const Color(0xFF1D4ED8);
  }

  @override
  Widget build(BuildContext context) {
    final hasVideo = tile.videoFrame != null && tile.videoEnabled;
    final borderColor = isPinned
        ? const Color(0xFF38BDF8)
        : (tile.isLocal
              ? const Color(0xFF14B8A6).withValues(alpha: 0.75)
              : const Color(0xFF334155));

    return Material(
      color: const Color(0xFF1E293B),
      borderRadius: BorderRadius.circular(AppRadius.md),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        key: ValueKey<String>('conference_tile_${tile.id}'),
        onTap: onTap,
        child: Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(AppRadius.md),
            border: Border.all(
              color: borderColor,
              width: isPinned ? 2.0 : 1.0,
            ),
          ),
          clipBehavior: Clip.antiAlias,
          child: Stack(
            fit: StackFit.expand,
            children: [
              if (hasVideo)
                Image.memory(
                  tile.videoFrame!,
                  fit: BoxFit.cover,
                  gaplessPlayback: true,
                )
              else
                Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      CircleAvatar(
                        radius: compact ? 16 : 22,
                        backgroundColor: _avatarBgColor(),
                        child: Icon(
                          tile.videoEnabled
                              ? _avatarIcon()
                              : Icons.videocam_off_outlined,
                          color: Colors.white,
                          size: compact ? 16 : 22,
                        ),
                      ),
                      if (!compact) ...[
                        const SizedBox(height: 5),
                        Text(
                          tile.videoEnabled
                              ? 'Đang chờ video...'
                              : 'Cam đang TẮT',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: Color(0xFFCBD5E1),
                            fontSize: 10.5,
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              Positioned(
                top: 5,
                right: 5,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    if (isPinned)
                      Container(
                        margin: const EdgeInsets.only(right: 4),
                        padding: const EdgeInsets.all(3),
                        decoration: BoxDecoration(
                          color: const Color(0xFF0284C7).withValues(alpha: 0.90),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(
                          Icons.push_pin,
                          size: 11,
                          color: Colors.white,
                        ),
                      ),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 5,
                        vertical: 2,
                      ),
                      decoration: BoxDecoration(
                        color: (tile.aecEnabled
                                ? AppColors.stateSuccess
                                : AppColors.stateDanger)
                            .withValues(alpha: 0.85),
                        borderRadius: BorderRadius.circular(AppRadius.pill),
                      ),
                      child: Text(
                        compact
                            ? (tile.aecEnabled ? 'AEC' : 'ECHO')
                            : (tile.aecEnabled ? 'AEC BẬT' : 'AEC TẮT'),
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 8.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              Positioned(
                left: 5,
                right: 5,
                bottom: 5,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 6,
                    vertical: 3,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.68),
                    borderRadius: BorderRadius.circular(AppRadius.sm),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Expanded(
                        child: Text(
                          tile.displayName,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            color: Colors.white,
                            fontSize: compact ? 9.5 : 10.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                      if (tile.micMuted)
                        const Padding(
                          padding: EdgeInsets.only(left: 4),
                          child: Icon(
                            Icons.mic_off,
                            size: 11,
                            color: AppColors.stateDanger,
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
