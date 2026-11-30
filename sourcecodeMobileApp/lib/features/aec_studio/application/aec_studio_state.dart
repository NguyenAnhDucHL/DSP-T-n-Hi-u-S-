import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';
import 'package:aec_mobile_app/shared/models/screen_status.dart';

/// Immutable State cho Feature AEC Studio (theo chuẩn `*_state.dart` của SourceCodeLeos).
class AecStudioState {
  const AecStudioState({
    required this.status,
    required this.config,
    this.result,
    this.statusMessage = '',
    this.errorMessage,
  });

  const AecStudioState.initial()
      : this(
          status: ScreenStatus.loading,
          config: const AecConfig(),
          statusMessage: 'Đang khởi tạo tín hiệu mô phỏng 16 kHz...',
        );

  final ScreenStatus status;
  final AecConfig config;
  final AecResult? result;
  final String statusMessage;
  final String? errorMessage;

  bool get isBusy =>
      status == ScreenStatus.loading || status == ScreenStatus.submitting;

  AecStudioState copyWith({
    ScreenStatus? status,
    AecConfig? config,
    AecResult? result,
    String? statusMessage,
    String? errorMessage,
    bool clearError = false,
  }) {
    return AecStudioState(
      status: status ?? this.status,
      config: config ?? this.config,
      result: result ?? this.result,
      statusMessage: statusMessage ?? this.statusMessage,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}
