import 'dart:async';
import 'dart:typed_data';

import 'package:aec_mobile_app/core/network/pcm_audio_codec.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Gói thông tin lát cắt âm thanh đã giải cho trình phát thử trên Studio.
class PlaybackTrackSlice {
  const PlaybackTrackSlice({
    required this.slice,
    required this.label,
    required this.totalSec,
    required this.clampedStartSec,
  });

  final Float64List slice;
  final String label;
  final double totalSec;
  final double clampedStartSec;
}

/// Bộ theo dõi tiến độ phát âm thanh, lát cắt phát & thu Micro cho `AecStudioController`.
class StudioAudioSessionTracker {
  Timer? _recordTimer;
  Timer? _playbackTimer;
  StreamSubscription<Uint8List>? _micLevelSub;
  final Stopwatch _playbackWatch = Stopwatch();
  double _playbackStartOffsetSec = 0.0;
  DateTime _lastMeterUpdate = DateTime.fromMillisecondsSinceEpoch(0);

  /// Cắt lát tín hiệu theo mốc tua `startAtSec` (trả `null` nếu đã hết đoạn).
  static PlaybackTrackSlice? resolveTrackSlice({
    required AecResult result,
    required int sampleRate,
    required String which,
    required double startAtSec,
  }) {
    final Float64List fullSig;
    final String label;
    switch (which) {
      case 'far':
        fullSig = result.xFar;
        label = 'Đang phát tín hiệu Loa tham chiếu x(n)...';
      case 'mic':
        fullSig = result.dMic;
        label = 'Đang phát tín hiệu Micro gốc d(n) (trước AEC)...';
      default:
        fullSig = result.eOut;
        label = 'Đang phát tín hiệu sạch e(n) (sau AEC)...';
    }

    final totalSec = fullSig.length / sampleRate;
    final clampedStart = startAtSec.clamp(0.0, totalSec);
    final startIdx = (clampedStart * sampleRate).round().clamp(0, fullSig.length);
    if (startIdx >= fullSig.length) {
      return null;
    }

    final slice = startIdx == 0
        ? fullSig
        : Float64List.sublistView(fullSig, startIdx);
    return PlaybackTrackSlice(
      slice: slice,
      label: label,
      totalSec: totalSec,
      clampedStartSec: clampedStart,
    );
  }

  /// Ghép vòng lặp tín hiệu loa tham chiếu khớp đúng độ dài bản thu Micro thật.
  static DemoAudioSignals buildLiveMicSignals({
    required Float64List probeLoop,
    required Float64List recordedMic,
  }) {
    final xFarMatched = Float64List(recordedMic.length);
    final loopLen = probeLoop.length;
    for (var i = 0; i < recordedMic.length; i++) {
      xFarMatched[i] = probeLoop[i % loopLen];
    }
    return DemoAudioSignals(
      xFar: xFarMatched,
      dMic: recordedMic,
      sNear: Float64List(recordedMic.length),
    );
  }

  void startRecordingMeter({
    required Stream<Uint8List> micStream,
    required int maxRecordingSeconds,
    required int Function() getCurrentSeconds,
    required void Function(int nextSec) onSecondTick,
    required void Function() onMaxDurationReached,
    required void Function(double rmsDb) onMicDbUpdate,
  }) {
    stopRecordingMeter();
    _recordTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      final nextSec = getCurrentSeconds() + 1;
      if (nextSec >= maxRecordingSeconds) {
        onMaxDurationReached();
        return;
      }
      onSecondTick(nextSec);
    });

    _micLevelSub = micStream.listen((pcmBytes) {
      final now = DateTime.now();
      if (now.difference(_lastMeterUpdate).inMilliseconds < 70) return;
      _lastMeterUpdate = now;
      onMicDbUpdate(PcmAudioCodec.computePcm16RmsDb(pcmBytes));
    });
  }

  void stopRecordingMeter() {
    _recordTimer?.cancel();
    _recordTimer = null;
    _micLevelSub?.cancel();
    _micLevelSub = null;
  }

  void startPlaybackProgress({
    required double startOffsetSec,
    required double totalDurationSec,
    required void Function(double positionSec) onPositionTick,
    required void Function() onCompleted,
  }) {
    stopPlaybackProgress();
    _playbackStartOffsetSec = startOffsetSec;
    _playbackWatch
      ..reset()
      ..start();

    _playbackTimer = Timer.periodic(const Duration(milliseconds: 50), (_) {
      final elapsed =
          _playbackStartOffsetSec + (_playbackWatch.elapsedMilliseconds / 1000.0);
      if (elapsed >= totalDurationSec) {
        stopPlaybackProgress();
        onCompleted();
      } else {
        onPositionTick(elapsed);
      }
    });
  }

  void stopPlaybackProgress() {
    _playbackTimer?.cancel();
    _playbackTimer = null;
    _playbackWatch
      ..stop()
      ..reset();
  }

  void dispose() {
    stopRecordingMeter();
    stopPlaybackProgress();
  }
}
