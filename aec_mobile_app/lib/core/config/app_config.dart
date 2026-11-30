/// Cấu hình tập trung toàn ứng dụng (theo chuẩn `lib/core/config/app_config.dart` của SourceCodeLeos).
/// Không hardcode hằng số cấu hình rải rác trong UI hoặc Service.
class AppConfig {
  const AppConfig({
    this.appName = 'AEC Mobile Studio',
    this.courseCode = 'DGT501',
    this.audioMethodChannel = 'dgt501.aec/audio',
    this.audioStreamChannel = 'dgt501.aec/audio_stream',
    this.videoStreamChannel = 'dgt501.aec/video_stream',
    this.defaultLanPort = 8765,
    this.lanDiscoveryPort = 8766,
    this.defaultSampleRate = 16000,
    this.defaultDemoDurationS = 3.5,
    this.defaultDemoDelayMs = 25.0,
    this.defaultFilterLength = 1024,
    this.defaultStepSize = 0.30,
  });

  factory AppConfig.defaults() => const AppConfig();

  final String appName;
  final String courseCode;
  final String audioMethodChannel;
  final String audioStreamChannel;
  final String videoStreamChannel;
  final int defaultLanPort;
  final int lanDiscoveryPort;
  final int defaultSampleRate;
  final double defaultDemoDurationS;
  final double defaultDemoDelayMs;
  final int defaultFilterLength;
  final double defaultStepSize;
}
