import 'package:flutter/material.dart';

import 'package:aec_mobile_app/app/theme/app_colors.dart';
import 'package:aec_mobile_app/app/theme/app_tokens.dart';
import 'package:aec_mobile_app/features/lan_call/application/lan_call_controller.dart';
import 'package:aec_mobile_app/features/lan_call/presentation/widgets/lan_video_stage.dart';

/// Màn hình phòng họp toàn màn hình (kiểu Google Meet / Microsoft Teams) cho tối đa 8 máy.
class LanFullscreenCallPage extends StatelessWidget {
  const LanFullscreenCallPage({super.key, required this.controller});

  final LanCallController controller;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF020617),
      body: SafeArea(
        child: AnimatedBuilder(
          animation: controller,
          builder: (context, _) {
            final s = controller.state;
            final aecOn = s.aecMode.isEnabled;

            return Column(
              children: [
                Expanded(
                  child: LanVideoStage(
                    state: s,
                    isFullscreen: true,
                    onToggleFullscreen: () => Navigator.of(context).pop(),
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: AppSpacing.md,
                    vertical: AppSpacing.sm,
                  ),
                  color: const Color(0xFF0F172A),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                    children: [
                      _DockActionButton(
                        icon: aecOn ? Icons.hearing : Icons.volume_up,
                        label: aecOn ? 'AEC BẬT' : 'AEC TẮT',
                        backgroundColor: aecOn
                            ? AppColors.stateSuccess
                            : AppColors.stateDanger,
                        onTap: () => controller.setAecEnabled(!aecOn),
                      ),
                      _DockActionButton(
                        icon: s.micMuted ? Icons.mic_off : Icons.mic,
                        label: s.micMuted ? 'Mic TẮT' : 'Mic MỞ',
                        backgroundColor: s.micMuted
                            ? AppColors.stateDanger
                            : const Color(0xFF334155),
                        onTap: () => controller.setMicMuted(!s.micMuted),
                      ),
                      _DockActionButton(
                        icon: s.videoEnabled
                            ? Icons.videocam
                            : Icons.videocam_off,
                        label: s.videoEnabled ? 'Cam BẬT' : 'Cam TẮT',
                        backgroundColor: s.videoEnabled
                            ? const Color(0xFF334155)
                            : AppColors.stateDanger,
                        onTap: () =>
                            controller.setVideoEnabled(!s.videoEnabled),
                      ),
                      if (s.videoEnabled)
                        _DockActionButton(
                          icon: Icons.cameraswitch_rounded,
                          label: s.useFrontCamera ? 'Cam trước' : 'Cam sau',
                          backgroundColor: const Color(0xFF334155),
                          onTap: controller.toggleCameraFacing,
                        ),
                      _DockActionButton(
                        icon: s.speakerphone
                            ? Icons.volume_up
                            : Icons.phone_in_talk,
                        label: s.speakerphone ? 'Loa ngoài' : 'Loa trong',
                        backgroundColor: const Color(0xFF334155),
                        onTap: () =>
                            controller.setSpeakerphone(!s.speakerphone),
                      ),
                      if (s.isConnected)
                        _DockActionButton(
                          icon: Icons.call_end,
                          label: 'Rời phòng',
                          backgroundColor: AppColors.stateDanger,
                          onTap: () async {
                            await controller.disconnectCall();
                            if (context.mounted) {
                              Navigator.of(context).pop();
                            }
                          },
                        ),
                    ],
                  ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _DockActionButton extends StatelessWidget {
  const _DockActionButton({
    required this.icon,
    required this.label,
    required this.backgroundColor,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final Color backgroundColor;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 46,
            height: 46,
            decoration: BoxDecoration(
              color: backgroundColor,
              shape: BoxShape.circle,
            ),
            child: Icon(icon, color: Colors.white, size: 22),
          ),
          const SizedBox(height: 4),
          Text(
            label,
            style: const TextStyle(
              color: Color(0xFFE2E8F0),
              fontSize: 10.5,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}
