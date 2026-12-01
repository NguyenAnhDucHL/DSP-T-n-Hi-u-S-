import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Thẻ quản lý kết nối tầng xử lý Python DSP Backend (Cloud Server / Wi-Fi LAN) cho Flutter Thin Client.
class PythonBackendCard extends StatefulWidget {
  const PythonBackendCard({
    super.key,
    required this.host,
    required this.port,
    required this.backendStatus,
    required this.discoveredBackends,
    required this.isScanning,
    required this.isConnecting,
    required this.onScanPressed,
    required this.onConnectPressed,
  });

  final String host;
  final int port;
  final PythonBackendStatus backendStatus;
  final List<DiscoveredDspServer> discoveredBackends;
  final bool isScanning;
  final bool isConnecting;
  final VoidCallback onScanPressed;
  final void Function(String host, int port) onConnectPressed;

  @override
  State<PythonBackendCard> createState() => _PythonBackendCardState();
}

class _PythonBackendCardState extends State<PythonBackendCard> {
  late final TextEditingController _hostController;
  late final TextEditingController _portController;
  bool? _manualExpanded;

  @override
  void initState() {
    super.initState();
    _hostController = TextEditingController(text: widget.host);
    _portController = TextEditingController(text: widget.port.toString());
  }

  @override
  void didUpdateWidget(covariant PythonBackendCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.host != widget.host && _hostController.text != widget.host) {
      _hostController.text = widget.host;
    }
    if (oldWidget.port != widget.port &&
        _portController.text != widget.port.toString()) {
      _portController.text = widget.port.toString();
    }
    if (!oldWidget.backendStatus.connected && widget.backendStatus.connected) {
      _manualExpanded = false;
    }
  }

  @override
  void dispose() {
    _hostController.dispose();
    _portController.dispose();
    super.dispose();
  }

  bool get _isExpanded => _manualExpanded ?? !widget.backendStatus.connected;

  void _submitConnect() {
    final host = _hostController.text.trim();
    final port = int.tryParse(_portController.text.trim()) ?? widget.port;
    widget.onConnectPressed(host, port);
  }

  @override
  Widget build(BuildContext context) {
    final connected = widget.backendStatus.connected;
    final accentColor = connected ? AppColors.brandTeal : AppColors.stateDanger;

    final subtitle = connected
        ? '${widget.backendStatus.endpointLabel} · ${widget.backendStatus.neuralBackend} (${widget.backendStatus.roundTripMs.toStringAsFixed(0)} ms)'
        : (widget.isScanning
              ? 'Đang quét tìm máy chủ Python LAN...'
              : (widget.isConnecting
                    ? 'Đang kết nối ${widget.host}...'
                    : 'Chưa kết nối — bấm Kết nối hoặc Quét LAN'));

    return Card(
      elevation: 0.5,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppRadius.md),
        side: BorderSide(color: accentColor.withValues(alpha: 0.35)),
      ),
      child: Column(
        children: [
          InkWell(
            borderRadius: BorderRadius.circular(AppRadius.md),
            onTap: () => setState(() => _manualExpanded = !_isExpanded),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(6),
                    decoration: BoxDecoration(
                      color: accentColor.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Icon(
                      connected ? Icons.cloud_done_rounded : Icons.cloud_off_rounded,
                      size: 16,
                      color: accentColor,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Container(
                              width: 7,
                              height: 7,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                color: accentColor,
                              ),
                            ),
                            const SizedBox(width: 6),
                            const Expanded(
                              child: Text(
                                'Python DSP Backend (Thin Client)',
                                style: TextStyle(
                                  fontWeight: FontWeight.w700,
                                  fontSize: 13,
                                ),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 2),
                        Text(
                          subtitle,
                          style: TextStyle(
                            fontSize: 11.5,
                            fontWeight: FontWeight.w600,
                            color: accentColor,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 6),
                  Icon(
                    _isExpanded
                        ? Icons.keyboard_arrow_up
                        : Icons.keyboard_arrow_down,
                    size: 18,
                    color: AppColors.textSecondary,
                  ),
                ],
              ),
            ),
          ),
          AnimatedCrossFade(
            duration: const Duration(milliseconds: 200),
            crossFadeState: _isExpanded
                ? CrossFadeState.showSecond
                : CrossFadeState.showFirst,
            firstChild: const SizedBox.shrink(),
            secondChild: Padding(
              padding: const EdgeInsets.fromLTRB(14, 0, 14, 14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Divider(height: 12),
                  const SizedBox(height: 4),
                  Row(
                    children: [
                      Expanded(
                        flex: 3,
                        child: TextField(
                          controller: _hostController,
                          enabled: !widget.isConnecting,
                          keyboardType: TextInputType.url,
                          decoration: const InputDecoration(
                            isDense: true,
                            labelText: 'URL Cloud hoặc IP LAN',
                            hintText: 'https://dsp.example.com hoặc 192.168.1.10',
                            border: OutlineInputBorder(),
                          ),
                          onSubmitted: (_) => _submitConnect(),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        flex: 1,
                        child: TextField(
                          controller: _portController,
                          enabled: !widget.isConnecting,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(
                            isDense: true,
                            labelText: 'Cổng',
                            border: OutlineInputBorder(),
                          ),
                          onSubmitted: (_) => _submitConnect(),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: (widget.isScanning || widget.isConnecting)
                              ? null
                              : widget.onScanPressed,
                          icon: widget.isScanning
                              ? const SizedBox(
                                  width: 14,
                                  height: 14,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                  ),
                                )
                              : const Icon(Icons.radar_rounded, size: 17),
                          label: Text(
                            widget.isScanning ? 'Đang quét...' : 'Quét LAN',
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: FilledButton.icon(
                          style: FilledButton.styleFrom(
                            backgroundColor: AppColors.brandTeal,
                          ),
                          onPressed: widget.isConnecting ? null : _submitConnect,
                          icon: widget.isConnecting
                              ? const SizedBox(
                                  width: 14,
                                  height: 14,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: Colors.white,
                                  ),
                                )
                              : const Icon(Icons.link_rounded, size: 17),
                          label: Text(
                            widget.isConnecting
                                ? 'Đang nối...'
                                : (connected ? 'Kiểm tra lại' : 'Kết nối'),
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                  if (widget.discoveredBackends.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: widget.discoveredBackends.map((srv) {
                        return ActionChip(
                          avatar: const Icon(
                            Icons.computer_rounded,
                            size: 15,
                            color: AppColors.brandTeal,
                          ),
                          label: Text(
                            '${srv.hostname} (${srv.endpointLabel})',
                            style: const TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                          onPressed: widget.isConnecting
                              ? null
                              : () => widget.onConnectPressed(srv.host, srv.port),
                        );
                      }).toList(),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
