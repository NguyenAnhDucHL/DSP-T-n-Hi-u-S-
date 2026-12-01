/// Cấu hình tập trung toàn ứng dụng (theo chuẩn `lib/core/config/app_config.dart` của SourceCodeLeos).
/// Không hardcode hằng số cấu hình rải rác trong UI hoặc Service.
///
/// Mặc định trỏ tới máy chủ cục bộ (`http://127.0.0.1:8780`) khi chưa cấu hình,
/// và hỗ trợ truyền URL / API Key máy chủ Cloud riêng lúc build/chạy (không lưu IP thật vào Git):
/// `flutter run --dart-define-from-file=.env.local.json`
/// hoặc `flutter build ios --release --dart-define=DSP_API_URL=https://dsp.example.com --dart-define=DSP_API_KEY=...`
class AppConfig {
  const AppConfig({
    this.appName = 'AEC Mobile Studio',
    this.courseCode = 'DGT501',
    this.audioMethodChannel = 'dgt501.aec/audio',
    this.audioStreamChannel = 'dgt501.aec/audio_stream',
    this.videoStreamChannel = 'dgt501.aec/video_stream',
    this.defaultLanPort = 8765,
    this.lanDiscoveryPort = 8766,
    this.dspApiUrl = envDspApiUrl,
    this.dspApiKey = envDspApiKey,
    this.defaultDspApiHost = 'http://127.0.0.1:8780',
    this.defaultDspApiPort = 8780,
    this.dspDiscoveryPort = 8781,
    this.dspDiscoveryProbe = 'DGT501_DSP_API_DISCOVER',
    this.defaultSampleRate = 16000,
    this.defaultDemoDurationS = 3.5,
    this.defaultDemoDelayMs = 25.0,
    this.defaultFilterLength = 1024,
    this.defaultStepSize = 0.30,
  });

  static const String envDspApiUrl = String.fromEnvironment('DSP_API_URL');
  static const String envDspApiKey = String.fromEnvironment('DSP_API_KEY');

  factory AppConfig.defaults() => const AppConfig();

  final String appName;
  final String courseCode;
  final String audioMethodChannel;
  final String audioStreamChannel;
  final String videoStreamChannel;
  final int defaultLanPort;
  final int lanDiscoveryPort;
  final String dspApiUrl;
  final String dspApiKey;
  final String defaultDspApiHost;
  final int defaultDspApiPort;
  final int dspDiscoveryPort;
  final String dspDiscoveryProbe;
  final int defaultSampleRate;
  final double defaultDemoDurationS;
  final double defaultDemoDelayMs;
  final int defaultFilterLength;
  final double defaultStepSize;

  /// Có cấu hình URL Cloud/Server cố định qua `--dart-define=DSP_API_URL=...` hay không.
  bool get hasConfiguredCloudUrl => dspApiUrl.trim().isNotEmpty;

  /// Địa chỉ máy chủ mặc định khi khởi động (ưu tiên `--dart-define=DSP_API_URL`).
  String get initialDspEndpoint =>
      hasConfiguredCloudUrl ? dspApiUrl.trim() : defaultDspApiHost;
}
