import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/live_hardware/application/live_hardware_state.dart';
import 'package:aec_mobile_app/shared/widgets/status_badge.dart';

/// Thẻ điều khiển & giám sát luồng Binary WebSocket Streaming 16 ms tới Python DSP Backend.
class WsCloudStreamCard extends StatelessWidget {
  const WsCloudStreamCard({
    super.key,
    required this.state,
    required this.onTogglePressed,
  });

  final LiveHardwareState state;
  final VoidCallback onTogglePressed;

  @override
  Widget build(BuildContext context) {
    final active = state.isWsStreaming;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Cloud Binary WebSocket AEC (16 ms)',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                  ),
                ),
                StatusBadge(
                  label: active ? 'WS STREAMING' : 'SẴN SÀNG',
                  color: active ? AppColors.brandBlue : AppColors.textMuted,
                  icon: active ? Icons.bolt_rounded : Icons.cloud_queue_rounded,
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              active
                  ? 'Endpoint: ${state.wsEndpointLabel}'
                  : 'Truyền trực tiếp từng khung PCM16 256 mẫu (16 ms) qua /api/v1/ws/stream-aec không tốn Base64.',
              style: const TextStyle(
                fontSize: 12,
                color: AppColors.textSecondary,
              ),
            ),
            if (active) ...[
              const SizedBox(height: AppSpacing.sm),
              Wrap(
                spacing: 12,
                runSpacing: 6,
                children: [
                  _metricChip(
                    'Khung xử lý',
                    '${state.wsFramesProcessed}',
                    AppColors.brandPrimary,
                  ),
                  _metricChip(
                    'ERLE thực thời',
                    '${state.wsErleDb >= 0 ? "+" : ""}${state.wsErleDb.toStringAsFixed(1)} dB',
                    AppColors.brandTeal,
                  ),
                  _metricChip(
                    'Geigel DTD',
                    state.wsDtdActive ? 'NÓI ĐÈ' : 'ỔN ĐỊNH',
                    state.wsDtdActive
                        ? AppColors.brandAmber
                        : AppColors.stateSuccess,
                  ),
                ],
              ),
            ],
            const SizedBox(height: AppSpacing.md),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                style: OutlinedButton.styleFrom(
                  foregroundColor: active
                      ? AppColors.stateDanger
                      : AppColors.brandBlue,
                  side: BorderSide(
                    color: active ? AppColors.stateDanger : AppColors.brandBlue,
                  ),
                  padding: const EdgeInsets.symmetric(vertical: 12),
                ),
                onPressed: onTogglePressed,
                icon: Icon(
                  active ? Icons.stop_circle_outlined : Icons.bolt_rounded,
                ),
                label: Text(
                  active
                      ? 'Dừng Stream WebSocket 16 ms'
                      : 'Bắt Đầu Stream Binary WebSocket (16 ms)',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _metricChip(String title, String value, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.09),
        borderRadius: BorderRadius.circular(AppRadius.sm),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Text(
        '$title: $value',
        style: TextStyle(
          fontSize: 11.5,
          fontWeight: FontWeight.w700,
          color: color,
        ),
      ),
    );
  }
}
