import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/core/network/http_api_client.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_state.dart';
import 'package:aec_mobile_app/features/lan_call/domain/lan_call_models.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/lan_controls_and_telemetry_cards.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/lan_fullscreen_call_page.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/lan_video_stage.dart';
import 'package:aec_mobile_app/shared/widgets/app_error_banner.dart';

/// Màn hình Feature 3: Gọi Video & Thoại song công qua mạng LAN (Desktop <-> Mobile).
class LanCallScreen extends StatefulWidget {
  const LanCallScreen({super.key, required this.controller});

  final LanCallController controller;

  @override
  State<LanCallScreen> createState() => _LanCallScreenState();
}

class _LanCallScreenState extends State<LanCallScreen> {
  late final TextEditingController _hostController;
  late final TextEditingController _portController;
  late final TextEditingController _roomController;
  String? _lastShownError;

  @override
  void initState() {
    super.initState();
    _hostController = TextEditingController(text: widget.controller.state.host);
    _portController = TextEditingController(
      text: '${widget.controller.state.port}',
    );
    _roomController = TextEditingController(
      text: widget.controller.state.roomId,
    );
    widget.controller.addListener(_onControllerChanged);
  }

  void _onControllerChanged() {
    final err = widget.controller.state.errorMessage;
    if (err == null || err.isEmpty) {
      _lastShownError = null;
      return;
    }
    if (err != _lastShownError && mounted) {
      _lastShownError = err;
      final messenger = ScaffoldMessenger.maybeOf(context);
      if (messenger != null) {
        messenger
          ..hideCurrentSnackBar()
          ..showSnackBar(
            SnackBar(
              content: Text(err),
              backgroundColor: AppColors.stateDanger,
              behavior: SnackBarBehavior.floating,
              duration: const Duration(seconds: 4),
            ),
          );
      }
    }
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onControllerChanged);
    _hostController.dispose();
    _portController.dispose();
    _roomController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.controller,
      builder: (context, _) {
        final s = widget.controller.state;
        if (_hostController.text != s.host && s.host.isNotEmpty) {
          _hostController.text = s.host;
        }

        return ListView(
          padding: const EdgeInsets.all(AppSpacing.md),
          children: [
            if (s.errorMessage != null) ...[
              AppErrorBanner(message: s.errorMessage!),
              const SizedBox(height: AppSpacing.md),
            ],
            LanVideoStage(
              state: s,
              onToggleFullscreen: () {
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) =>
                        LanFullscreenCallPage(controller: widget.controller),
                  ),
                );
              },
            ),
            const SizedBox(height: AppSpacing.md),
            LanLiveControlsCard(state: s, controller: widget.controller),
            const SizedBox(height: AppSpacing.md),
            LanTelemetryCard(state: s),
            const SizedBox(height: AppSpacing.md),
            _buildConnectionCard(s),
          ],
        );
      },
    );
  }

  Widget _buildConnectionCard(LanCallState s) {
    final isCloud = s.isCloudRelayMode;
    final cloudLabel = s.cloudServerUrl.trim().isNotEmpty
        ? HttpApiClient.formatEndpointLabel(s.cloudServerUrl, 8780)
        : 'Chưa cấu hình máy chủ Cloud';

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Gọi Online Video & Thoại (Cloud / LAN)',
              style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: AppSpacing.sm),
            SegmentedButton<CallTransportMode>(
              segments: const [
                ButtonSegment<CallTransportMode>(
                  value: CallTransportMode.lan,
                  icon: Icon(Icons.wifi, size: 16),
                  label: Text('Wi-Fi LAN'),
                ),
                ButtonSegment<CallTransportMode>(
                  value: CallTransportMode.cloudRelay,
                  icon: Icon(Icons.cloud_outlined, size: 16),
                  label: Text('Cloud (Khác mạng)'),
                ),
              ],
              selected: <CallTransportMode>{s.transportMode},
              onSelectionChanged: s.isConnected || s.isBusy
                  ? null
                  : (Set<CallTransportMode> next) {
                      if (next.isNotEmpty) {
                        widget.controller.setTransportMode(next.first);
                      }
                    },
            ),
            const SizedBox(height: AppSpacing.sm),
            if (isCloud) ...[
              TextField(
                controller: _roomController,
                enabled: !s.isConnected && !s.isBusy,
                textCapitalization: TextCapitalization.characters,
                decoration: const InputDecoration(
                  labelText: 'Mã phòng Cloud (nhập giống Desktop)',
                  hintText: 'VD: DGT501',
                  prefixIcon: Icon(Icons.meeting_room_outlined, size: 18),
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                onChanged: widget.controller.setRoomId,
              ),
              const SizedBox(height: AppSpacing.xs),
              Text(
                'Trạm Cloud Relay: $cloudLabel',
                style: const TextStyle(
                  fontSize: 11,
                  color: AppColors.textSecondary,
                ),
              ),
            ] else ...[
              Align(
                alignment: Alignment.centerRight,
                child: TextButton.icon(
                  onPressed: s.isConnected || s.isBusy
                      ? null
                      : widget.controller.discoverDesktops,
                  icon:
                      s.connectionStatus == LanCallConnectionStatus.discovering
                      ? const SizedBox(
                          width: 15,
                          height: 15,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.radar, size: 18),
                  label: Text(
                    s.connectionStatus == LanCallConnectionStatus.discovering
                        ? 'Đang quét LAN...'
                        : 'Tìm máy tính LAN',
                  ),
                ),
              ),
              if (s.discoveredDesktops.isNotEmpty) ...[
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  children: s.discoveredDesktops
                      .map(
                        (d) => ActionChip(
                          avatar: const Icon(Icons.computer, size: 16),
                          label: Text(
                            d.displayLabel,
                            style: const TextStyle(fontSize: 12),
                          ),
                          onPressed: s.isConnected
                              ? null
                              : () {
                                  widget.controller.selectDiscoveredDesktop(d);
                                  _hostController.text = d.host;
                                  _portController.text = '${d.port}';
                                },
                        ),
                      )
                      .toList(),
                ),
                const SizedBox(height: AppSpacing.sm),
              ],
              Row(
                children: [
                  Expanded(
                    flex: 3,
                    child: TextField(
                      controller: _hostController,
                      enabled: !s.isConnected && !s.isBusy,
                      decoration: const InputDecoration(
                        labelText: 'IP máy tính (LAN)',
                        hintText: 'VD: 192.168.1.10',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      keyboardType: TextInputType.url,
                      onChanged: widget.controller.setHost,
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    flex: 1,
                    child: TextField(
                      controller: _portController,
                      enabled: !s.isConnected && !s.isBusy,
                      decoration: const InputDecoration(
                        labelText: 'Cổng',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      keyboardType: TextInputType.number,
                      onChanged: (val) {
                        final parsed = int.tryParse(val);
                        if (parsed != null) widget.controller.setPort(parsed);
                      },
                    ),
                  ),
                ],
              ),
            ],
            const SizedBox(height: AppSpacing.sm),
            if (isCloud && !s.isConnected)
              Row(
                children: [
                  Expanded(
                    child: FilledButton.icon(
                      style: FilledButton.styleFrom(
                        backgroundColor: AppColors.brandPrimary,
                        padding: const EdgeInsets.symmetric(vertical: 13),
                      ),
                      onPressed: s.isBusy
                          ? null
                          : () => widget.controller.createCloudRoom(
                              roomIdOverride: _roomController.text.trim(),
                            ),
                      icon: const Icon(Icons.add_call, size: 18),
                      label: Text(
                        s.isBusy ? 'Đang tạo...' : 'Tạo phòng Cloud',
                        style: const TextStyle(fontSize: 12.5),
                      ),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: FilledButton.icon(
                      style: FilledButton.styleFrom(
                        backgroundColor: AppColors.brandBlue,
                        padding: const EdgeInsets.symmetric(vertical: 13),
                      ),
                      onPressed: s.isBusy
                          ? null
                          : () => widget.controller.connectAndStartCall(
                              roomIdOverride: _roomController.text.trim(),
                            ),
                      icon: const Icon(Icons.login, size: 18),
                      label: Text(
                        s.isBusy ? 'Đang vào...' : 'Vào phòng Cloud',
                        style: const TextStyle(fontSize: 12.5),
                      ),
                    ),
                  ),
                ],
              )
            else
              FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: s.isConnected
                      ? AppColors.stateDanger
                      : AppColors.brandBlue,
                  padding: const EdgeInsets.symmetric(vertical: 13),
                ),
                onPressed: s.isBusy
                    ? null
                    : () {
                        if (s.isConnected) {
                          widget.controller.disconnectCall();
                        } else {
                          final port =
                              int.tryParse(_portController.text.trim()) ??
                              s.port;
                          widget.controller.connectAndStartCall(
                            hostOverride: _hostController.text.trim(),
                            portOverride: port,
                          );
                        }
                      },
                icon: Icon(s.isConnected ? Icons.call_end : Icons.video_call),
                label: Text(
                  s.isConnected
                      ? (isCloud
                            ? 'Rời / Đóng Phòng Cloud'
                            : 'Ngắt Cuộc Gọi LAN')
                      : (s.isBusy
                            ? 'Đang kết nối...'
                            : 'Kết nối & Gọi Video / Thoại LAN'),
                ),
              ),
            const SizedBox(height: AppSpacing.sm),
            if (s.errorMessage != null)
              AppErrorBanner(message: s.errorMessage!)
            else
              Text(
                s.statusMessage,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textSecondary,
                ),
              ),
          ],
        ),
      ),
    );
  }
}
