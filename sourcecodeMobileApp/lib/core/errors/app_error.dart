/// Lớp lỗi chuẩn hóa toàn ứng dụng (theo chuẩn `lib/core/errors/` của SourceCodeLeos).
class AppFailure {
  const AppFailure({
    required this.code,
    required this.message,
    this.cause,
  });

  final String code;
  final String message;
  final Object? cause;

  @override
  String toString() => 'AppFailure($code): $message';
}

/// Kiểu kết quả an toàn tránh văng Exception trực tiếp lên UI (tương tự `ApiResult` trong SourceCodeLeos).
sealed class AppResult<T> {
  const AppResult();
}

final class AppSuccess<T> extends AppResult<T> {
  const AppSuccess(this.data);
  final T data;
}

final class AppError<T> extends AppResult<T> {
  const AppError(this.failure);
  final AppFailure failure;
}
