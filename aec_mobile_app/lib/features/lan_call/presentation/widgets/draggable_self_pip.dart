import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';

/// 4 góc neo tự động cho khung Camera bản thân (PiP) giống Google Meet / Messenger.
enum PipCorner { topLeft, topRight, bottomLeft, bottomRight }

/// Khung Camera bản thân (PiP) kéo thả tự do trong khung video và tự hít mượt về 4 góc.
class DraggableSelfPip extends StatefulWidget {
  const DraggableSelfPip({
    super.key,
    required this.stageSize,
    required this.localVideoFrame,
    required this.videoEnabled,
    required this.micMuted,
    this.topSafeInset = 46.0,
    this.bottomSafeInset = 10.0,
    this.initialCorner = PipCorner.bottomRight,
  });

  final Size stageSize;
  final Uint8List? localVideoFrame;
  final bool videoEnabled;
  final bool micMuted;
  final double topSafeInset;
  final double bottomSafeInset;
  final PipCorner initialCorner;

  @override
  State<DraggableSelfPip> createState() => _DraggableSelfPipState();
}

class _DraggableSelfPipState extends State<DraggableSelfPip> {
  static const double _margin = 10.0;
  static const double _normalWidth = 86.0;
  static const double _normalHeight = 114.0;
  static const double _compactWidth = 66.0;
  static const double _compactHeight = 88.0;

  late PipCorner _corner;
  Offset? _dragOffset;
  bool _compact = false;

  @override
  void initState() {
    super.initState();
    _corner = widget.initialCorner;
  }

  double get _pipWidth => _compact ? _compactWidth : _normalWidth;
  double get _pipHeight => _compact ? _compactHeight : _normalHeight;

  Offset _cornerOrigin(PipCorner corner) {
    final maxX = (widget.stageSize.width - _pipWidth - _margin).clamp(
      _margin,
      double.infinity,
    );
    final minY = widget.topSafeInset;
    final maxY = (widget.stageSize.height - _pipHeight - widget.bottomSafeInset)
        .clamp(minY, double.infinity);

    return switch (corner) {
      PipCorner.topLeft => Offset(_margin, minY),
      PipCorner.topRight => Offset(maxX, minY),
      PipCorner.bottomLeft => Offset(_margin, maxY),
      PipCorner.bottomRight => Offset(maxX, maxY),
    };
  }

  Offset _clampOffset(Offset raw) {
    final maxX = (widget.stageSize.width - _pipWidth - _margin).clamp(
      _margin,
      double.infinity,
    );
    final minY = widget.topSafeInset;
    final maxY = (widget.stageSize.height - _pipHeight - widget.bottomSafeInset)
        .clamp(minY, double.infinity);
    return Offset(raw.dx.clamp(_margin, maxX), raw.dy.clamp(minY, maxY));
  }

  PipCorner _nearestCorner(Offset origin) {
    final centerX = origin.dx + (_pipWidth / 2);
    final centerY = origin.dy + (_pipHeight / 2);
    final midX = widget.stageSize.width / 2;
    final midY =
        widget.topSafeInset +
        ((widget.stageSize.height - widget.topSafeInset - widget.bottomSafeInset) /
            2);
    final isLeft = centerX < midX;
    final isTop = centerY < midY;
    if (isTop && isLeft) return PipCorner.topLeft;
    if (isTop && !isLeft) return PipCorner.topRight;
    if (!isTop && isLeft) return PipCorner.bottomLeft;
    return PipCorner.bottomRight;
  }

  @override
  Widget build(BuildContext context) {
    final isDragging = _dragOffset != null;
    final pos = _clampOffset(_dragOffset ?? _cornerOrigin(_corner));

    return AnimatedPositioned(
      key: const ValueKey<String>('draggable_self_pip'),
      left: pos.dx,
      top: pos.dy,
      duration: isDragging ? Duration.zero : const Duration(milliseconds: 220),
      curve: Curves.easeOutCubic,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onDoubleTap: () => setState(() => _compact = !_compact),
        onPanStart: (_) {
          setState(() {
            _dragOffset = _cornerOrigin(_corner);
          });
        },
        onPanUpdate: (details) {
          setState(() {
            final current = _dragOffset ?? _cornerOrigin(_corner);
            _dragOffset = _clampOffset(current + details.delta);
          });
        },
        onPanEnd: (_) {
          setState(() {
            final dropped = _dragOffset ?? _cornerOrigin(_corner);
            _corner = _nearestCorner(dropped);
            _dragOffset = null;
          });
        },
        onPanCancel: () {
          setState(() => _dragOffset = null);
        },
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 160),
          width: _pipWidth,
          height: _pipHeight,
          decoration: BoxDecoration(
            color: const Color(0xFF1E293B),
            borderRadius: BorderRadius.circular(AppRadius.md),
            border: Border.all(
              color: isDragging
                  ? const Color(0xFF38BDF8)
                  : Colors.white.withValues(alpha: 0.60),
              width: isDragging ? 2.2 : 1.5,
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: isDragging ? 0.55 : 0.35),
                blurRadius: isDragging ? 14 : 8,
                offset: const Offset(0, 4),
              ),
            ],
          ),
          clipBehavior: Clip.antiAlias,
          child: Stack(
            fit: StackFit.expand,
            children: [
              if (widget.localVideoFrame != null && widget.videoEnabled)
                Image.memory(
                  widget.localVideoFrame!,
                  fit: BoxFit.cover,
                  gaplessPlayback: true,
                )
              else
                Center(
                  child: Icon(
                    widget.videoEnabled
                        ? Icons.photo_camera_front
                        : Icons.videocam_off,
                    color: const Color(0xFF94A3B8),
                    size: _compact ? 20 : 24,
                  ),
                ),
              Positioned(
                left: 4,
                right: 4,
                bottom: 4,
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 5,
                    vertical: 2,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.65),
                    borderRadius: BorderRadius.circular(AppRadius.sm),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Expanded(
                        child: Text(
                          'Bạn',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            color: Colors.white,
                            fontSize: 9.5,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                      if (widget.micMuted)
                        const Padding(
                          padding: EdgeInsets.only(right: 2),
                          child: Icon(
                            Icons.mic_off,
                            size: 10,
                            color: AppColors.stateDanger,
                          ),
                        ),
                      Icon(
                        Icons.open_with,
                        size: 10,
                        color: Colors.white.withValues(alpha: 0.78),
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
