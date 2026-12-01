import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Khung vẽ so sánh sóng âm Loa x(n) và Micro d(n) vs Sau AEC e(n) + vùng nói đè DTD.
class WaveformPanel extends StatelessWidget {
  const WaveformPanel({
    super.key,
    required this.result,
    this.sampleRate = 16000,
    this.updatedAt,
  });

  final AecResult result;
  final int sampleRate;
  final DateTime? updatedAt;

  String _twoDigits(int value) => value.toString().padLeft(2, '0');

  String _formatDateTime(DateTime dt) {
    final local = dt.toLocal();
    final time =
        '${_twoDigits(local.hour)}:${_twoDigits(local.minute)}:${_twoDigits(local.second)}';
    final date =
        '${_twoDigits(local.day)}/${_twoDigits(local.month)}/${local.year}';
    return '$time · $date';
  }

  String _formatDuration(double seconds) {
    if (seconds < 60.0) {
      return '${seconds.toStringAsFixed(1)}s';
    }
    final mins = seconds ~/ 60;
    final remSec = seconds - mins * 60;
    return '${mins}p ${remSec.toStringAsFixed(1)}s';
  }

  @override
  Widget build(BuildContext context) {
    final safeSr = sampleRate > 0 ? sampleRate : 16000;
    final durationSec = result.dMic.length / safeSr;
    final ts = updatedAt;

    return Card(
      elevation: 0.5,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppRadius.md),
        side: const BorderSide(color: AppColors.border),
      ),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(
                color: AppColors.surfaceSoft,
                borderRadius: BorderRadius.circular(AppRadius.sm),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(
                        Icons.schedule_rounded,
                        size: 14,
                        color: AppColors.brandPrimary,
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          ts != null
                              ? 'Cập nhật biểu đồ: ${_formatDateTime(ts)}'
                              : 'Cập nhật biểu đồ: Chưa có dữ liệu',
                          style: const TextStyle(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w700,
                            color: AppColors.brandPrimary,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 3),
                  Text(
                    'Thời lượng tín hiệu: ${_formatDuration(durationSec)} · Thời gian xử lý: ${result.elapsedMs.toStringAsFixed(1)} ms',
                    style: const TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                      color: AppColors.textSecondary,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                const Expanded(
                  child: Text(
                    '1. Tín hiệu Loa tham chiếu x(n)',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5),
                  ),
                ),
                _legendDot('Loa x(n)', AppColors.waveFar),
              ],
            ),
            const SizedBox(height: 6),
            SizedBox(
              height: 70,
              width: double.infinity,
              child: CustomPaint(
                painter: _AecWaveformPainter(
                  primarySignal: result.xFar,
                  primaryColor: AppColors.waveFar,
                ),
              ),
            ),
            const SizedBox(height: 12),
            const Text(
              '2. So sánh trước & sau khử tiếng vang',
              style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5),
            ),
            const SizedBox(height: 4),
            Wrap(
              spacing: 10,
              runSpacing: 4,
              children: [
                _legendDot('Mic gốc d(n)', AppColors.waveMic),
                _legendDot('Sau AEC e(n)', AppColors.waveClean),
                _legendDot('Nói đè DTD', AppColors.waveDtd),
              ],
            ),
            const SizedBox(height: 6),
            SizedBox(
              height: 100,
              width: double.infinity,
              child: CustomPaint(
                painter: _AecWaveformPainter(
                  primarySignal: result.dMic,
                  secondarySignal: result.eOut,
                  dtdMask: result.dtdMask,
                  primaryColor: AppColors.waveMic.withValues(alpha: 0.55),
                  secondaryColor: AppColors.waveClean,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _legendDot(String text, Color color) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 4),
        Text(
          text,
          style: const TextStyle(
            fontSize: 11,
            fontWeight: FontWeight.w600,
            color: AppColors.textSecondary,
          ),
        ),
      ],
    );
  }
}

class _AecWaveformPainter extends CustomPainter {
  const _AecWaveformPainter({
    required this.primarySignal,
    this.secondarySignal,
    this.dtdMask,
    required this.primaryColor,
    this.secondaryColor,
  });

  final Float64List primarySignal;
  final Float64List? secondarySignal;
  final List<bool>? dtdMask;
  final Color primaryColor;
  final Color? secondaryColor;

  @override
  void paint(Canvas canvas, Size size) {
    final bgPaint = Paint()..color = AppColors.surfaceSoft;
    canvas.drawRRect(
      RRect.fromRectAndRadius(Offset.zero & size, const Radius.circular(10)),
      bgPaint,
    );

    final gridPaint = Paint()
      ..color = AppColors.border
      ..strokeWidth = 1.0;

    final midY = size.height * 0.5;
    canvas.drawLine(Offset(0, midY), Offset(size.width, midY), gridPaint);
    canvas.drawLine(
      Offset(0, size.height * 0.25),
      Offset(size.width, size.height * 0.25),
      gridPaint,
    );
    canvas.drawLine(
      Offset(0, size.height * 0.75),
      Offset(size.width, size.height * 0.75),
      gridPaint,
    );

    final n = primarySignal.length;
    if (n < 2) return;

    final mask = dtdMask;
    if (mask != null && mask.length == n) {
      final dtdPaint = Paint()..color = AppColors.waveDtd.withValues(alpha: 0.18);
      final bins = math.max(1, size.width.round());
      final step = n / bins;
      for (var px = 0; px < bins; px++) {
        final s = (px * step).floor();
        final e = math.min(n, ((px + 1) * step).ceil());
        var hasDt = false;
        for (var i = s; i < e; i++) {
          if (mask[i]) {
            hasDt = true;
            break;
          }
        }
        if (hasDt) {
          canvas.drawRect(
            Rect.fromLTWH(px.toDouble(), 0, 1.5, size.height),
            dtdPaint,
          );
        }
      }
    }

    var peak = 0.25;
    for (var i = 0; i < n; i++) {
      final a = primarySignal[i].abs();
      if (a > peak) peak = a;
    }
    final sec = secondarySignal;
    if (sec != null) {
      for (var i = 0; i < math.min(n, sec.length); i++) {
        final a = sec[i].abs();
        if (a > peak) peak = a;
      }
    }

    _drawWaveEnvelope(canvas, size, primarySignal, peak, primaryColor);
    if (sec != null && secondaryColor != null) {
      _drawWaveEnvelope(canvas, size, sec, peak, secondaryColor!);
    }
  }

  void _drawWaveEnvelope(
    Canvas canvas,
    Size size,
    Float64List data,
    double peak,
    Color color,
  ) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.2
      ..style = PaintingStyle.stroke;

    final bins = math.max(1, size.width.round());
    final step = data.length / bins;
    final midY = size.height * 0.5;
    final scaleY = (size.height * 0.44) / peak;

    for (var px = 0; px < bins; px++) {
      final s = (px * step).floor();
      final e = math.min(data.length, ((px + 1) * step).ceil());
      if (s >= e) continue;
      var minVal = data[s];
      var maxVal = data[s];
      for (var i = s + 1; i < e; i++) {
        final v = data[i];
        if (v < minVal) minVal = v;
        if (v > maxVal) maxVal = v;
      }
      final x = px.toDouble();
      canvas.drawLine(
        Offset(x, midY - maxVal * scaleY),
        Offset(x, midY - minVal * scaleY),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _AecWaveformPainter oldDelegate) {
    return oldDelegate.primarySignal != primarySignal ||
        oldDelegate.secondarySignal != secondarySignal ||
        oldDelegate.dtdMask != dtdMask;
  }
}
