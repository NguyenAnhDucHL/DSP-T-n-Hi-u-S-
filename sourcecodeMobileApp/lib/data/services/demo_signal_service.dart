import 'dart:math' as math;
import 'dart:typed_data';

import 'package:aec_mobile_app/core/dsp/dsp_modules.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Data Service sinh dữ liệu mô phỏng phòng vang RIR và nói đè (`lib/data/services/`).
class DemoSignalService {
  DemoAudioSignals generate({
    int sampleRate = 16000,
    double durationS = 3.5,
    double delayMs = 25.0,
    int seed = 42,
  }) {
    final rng = math.Random(seed);
    final n = (sampleRate * durationS).round();
    final xFar = Float64List(n);

    var phaseFar = 0.0;
    var maxAbsX = 0.0;
    for (var i = 0; i < n; i++) {
      final t = i / sampleRate;
      final f0Far = 145.0 + 25.0 * math.sin(2.0 * math.pi * 1.2 * t);
      phaseFar += 2.0 * math.pi * f0Far / sampleRate;
      final envFar =
          (t < 3.0) ? 0.5 * (1.0 + math.sin(2.0 * math.pi * 2.3 * t)) : 0.0;
      final noise = (rng.nextDouble() - 0.5) * 0.4;
      final val = envFar *
          (0.55 * math.sin(phaseFar) +
              0.30 * math.sin(2.0 * phaseFar) +
              0.15 * math.sin(3.0 * phaseFar) +
              0.08 * noise);
      xFar[i] = val;
      if (val.abs() > maxAbsX) maxAbsX = val.abs();
    }

    final normScale = 0.55 / (maxAbsX + 1e-9);
    for (var i = 0; i < n; i++) {
      xFar[i] *= normScale;
    }

    const reflections = <(int, double)>[
      (0, 0.58),
      (22, 0.34),
      (58, -0.22),
      (110, 0.15),
      (185, -0.09),
      (290, 0.05),
    ];

    final echo = Float64List(n);
    for (final (pos, amp) in reflections) {
      for (var i = pos; i < n; i++) {
        echo[i] += amp * xFar[i - pos];
      }
    }
    final delaySamp = (sampleRate * delayMs / 1000.0).round();
    final echoDelayed = alignReference(echo, delaySamp);

    final sNear = Float64List(n);
    final dMic = Float64List(n);
    var phaseNear = 0.0;
    for (var i = 0; i < n; i++) {
      final t = i / sampleRate;
      final f0Near = 250.0 + 30.0 * math.cos(2.0 * math.pi * 1.8 * t);
      phaseNear += 2.0 * math.pi * f0Near / sampleRate;
      final active = (t >= 1.8 && t <= 2.8) ? 1.0 : 0.0;
      final nearVal = active *
          (0.65 * math.sin(phaseNear) + 0.30 * math.sin(2.0 * phaseNear)) *
          (0.55 + 0.45 * math.sin(2.0 * math.pi * 3.5 * t));
      sNear[i] = nearVal;

      final bgNoise = (rng.nextDouble() - 0.5) * 0.008;
      dMic[i] = (echoDelayed[i] + nearVal + bgNoise).clamp(-0.98, 0.98);
    }

    return DemoAudioSignals(xFar: xFar, dMic: dMic, sNear: sNear);
  }
}
