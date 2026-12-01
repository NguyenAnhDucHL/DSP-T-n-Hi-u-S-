import 'dart:math' as math;
import 'dart:typed_data';

/// Hạ tầng DSP lõi (`lib/core/dsp/`) dùng chung toàn ứng dụng.
///
/// Đồng bộ 100% công thức toán học với Desktop App Python (`aec_desktop_app/services/dsp_modules.py`):
/// 1. Radix-2 FFT / IFFT (Bài 6 & Bài 7 DGT501).
/// 2. Butterworth High-pass bậc 2 (< 85 Hz — Bài 9).
/// 3. Delay Estimator dùng tương quan chéo FFT (Bài 2 & Bài 7).
/// 4. Geigel Double-Talk Detector (DTD).
/// 5. Wiener Post-Filter miền STFT (STFT & Bài 5).
/// 6. Đo chỉ số ERLE (dB) theo chuẩn ITU-T G.168.

class Radix2Fft {
  static int nextPowerOfTwo(int n) {
    var p = 1;
    while (p < n) {
      p <<= 1;
    }
    return p;
  }

  static void transform(
    Float64List re,
    Float64List im, {
    bool inverse = false,
  }) {
    final n = re.length;
    if (n <= 1) return;

    var j = 0;
    for (var i = 1; i < n; i++) {
      var bit = n >> 1;
      for (; (j & bit) != 0; bit >>= 1) {
        j ^= bit;
      }
      j ^= bit;
      if (i < j) {
        final tr = re[i];
        re[i] = re[j];
        re[j] = tr;
        final ti = im[i];
        im[i] = im[j];
        im[j] = ti;
      }
    }

    final sign = inverse ? 1.0 : -1.0;
    for (var len = 2; len <= n; len <<= 1) {
      final halfLen = len >> 1;
      final ang = sign * 2.0 * math.pi / len;
      final wLenRe = math.cos(ang);
      final wLenIm = math.sin(ang);

      for (var i = 0; i < n; i += len) {
        var wRe = 1.0;
        var wIm = 0.0;
        for (var k = 0; k < halfLen; k++) {
          final uRe = re[i + k];
          final uIm = im[i + k];
          final vRe = re[i + k + halfLen] * wRe - im[i + k + halfLen] * wIm;
          final vIm = re[i + k + halfLen] * wIm + im[i + k + halfLen] * wRe;

          re[i + k] = uRe + vRe;
          im[i + k] = uIm + vIm;
          re[i + k + halfLen] = uRe - vRe;
          im[i + k + halfLen] = uIm - vIm;

          final nextWRe = wRe * wLenRe - wIm * wLenIm;
          wIm = wRe * wLenIm + wIm * wLenRe;
          wRe = nextWRe;
        }
      }
    }

    if (inverse) {
      final invN = 1.0 / n;
      for (var i = 0; i < n; i++) {
        re[i] *= invN;
        im[i] *= invN;
      }
    }
  }
}

Float64List alignReference(Float64List xFar, int delaySamples) {
  if (delaySamples <= 0) {
    return Float64List.fromList(xFar);
  }
  final aligned = Float64List(xFar.length);
  if (delaySamples < xFar.length) {
    for (var i = delaySamples; i < xFar.length; i++) {
      aligned[i] = xFar[i - delaySamples];
    }
  }
  return aligned;
}

class ButterworthHighPass {
  ButterworthHighPass({this.sampleRate = 16000, this.cutoffHz = 85.0}) {
    final omega = 2.0 * math.pi * cutoffHz / sampleRate;
    final cosW = math.cos(omega);
    final sinW = math.sin(omega);
    final alpha = sinW / math.sqrt2;

    final a0 = 1.0 + alpha;
    _b0 = ((1.0 + cosW) * 0.5) / a0;
    _b1 = -(1.0 + cosW) / a0;
    _b2 = ((1.0 + cosW) * 0.5) / a0;
    _a1 = (-2.0 * cosW) / a0;
    _a2 = (1.0 - alpha) / a0;
  }

  final int sampleRate;
  final double cutoffHz;
  late final double _b0, _b1, _b2, _a1, _a2;

  Float64List filter(Float64List input) {
    final out = Float64List(input.length);
    if (input.length < 16 || cutoffHz <= 0 || cutoffHz >= sampleRate * 0.45) {
      out.setAll(0, input);
      return out;
    }

    var z1 = 0.0;
    var z2 = 0.0;
    for (var i = 0; i < input.length; i++) {
      final x = input[i];
      final y = _b0 * x + z1;
      z1 = _b1 * x - _a1 * y + z2;
      z2 = _b2 * x - _a2 * y;
      out[i] = y;
    }
    return out;
  }
}

class DelayEstimator {
  DelayEstimator({this.sampleRate = 16000, this.maxDelayMs = 150.0});

  final int sampleRate;
  final double maxDelayMs;

  int estimate(Float64List xFar, Float64List dMic) {
    final n = math.min(math.min(xFar.length, dMic.length), sampleRate * 2);
    if (n < 64) return 0;

    var meanX = 0.0;
    var meanD = 0.0;
    for (var i = 0; i < n; i++) {
      meanX += xFar[i];
      meanD += dMic[i];
    }
    meanX /= n;
    meanD /= n;

    final fftSize = Radix2Fft.nextPowerOfTwo(2 * n);
    final xRe = Float64List(fftSize);
    final xIm = Float64List(fftSize);
    final dRe = Float64List(fftSize);
    final dIm = Float64List(fftSize);

    var maxX = 0.0;
    var maxD = 0.0;
    for (var i = 0; i < n; i++) {
      final xv = xFar[i] - meanX;
      final dv = dMic[i] - meanD;
      xRe[i] = xv;
      dRe[i] = dv;
      if (xv.abs() > maxX) maxX = xv.abs();
      if (dv.abs() > maxD) maxD = dv.abs();
    }
    if (maxX < 1e-9 || maxD < 1e-9) return 0;

    Radix2Fft.transform(xRe, xIm);
    Radix2Fft.transform(dRe, dIm);

    final cRe = Float64List(fftSize);
    final cIm = Float64List(fftSize);
    for (var k = 0; k < fftSize; k++) {
      cRe[k] = dRe[k] * xRe[k] + dIm[k] * xIm[k];
      cIm[k] = dIm[k] * xRe[k] - dRe[k] * xIm[k];
    }
    Radix2Fft.transform(cRe, cIm, inverse: true);

    final maxLag = math.min((sampleRate * maxDelayMs / 1000.0).round(), n - 1);
    var bestLag = 0;
    var bestVal = -1.0;
    for (var lag = 0; lag <= maxLag; lag++) {
      final v = cRe[lag].abs();
      if (v > bestVal) {
        bestVal = v;
        bestLag = lag;
      }
    }
    return bestLag;
  }
}

class GeigelDtd {
  const GeigelDtd({this.threshold = 0.85});

  final double threshold;

  bool isDoubleTalk(double micVal, double farPeak) {
    return (farPeak > 1e-4) && (micVal.abs() > threshold * farPeak);
  }
}

class WienerPostFilter {
  WienerPostFilter({
    this.alpha = 0.90,
    this.gMin = 0.08,
    this.frameSize = 512,
    this.hopSize = 256,
  });

  final double alpha;
  final double gMin;
  final int frameSize;
  final int hopSize;

  Float64List suppress(Float64List eOut, Float64List yHat) {
    final n = eOut.length;
    if (n < frameSize) return Float64List.fromList(eOut);

    final win = Float64List(frameSize);
    for (var i = 0; i < frameSize; i++) {
      win[i] = 0.5 * (1.0 - math.cos(2.0 * math.pi * i / frameSize));
    }

    final out = Float64List(n);
    final norm = Float64List(n);
    final prevGain = Float64List(frameSize)..fillRange(0, frameSize, 1.0);

    final eRe = Float64List(frameSize);
    final eIm = Float64List(frameSize);
    final yRe = Float64List(frameSize);
    final yIm = Float64List(frameSize);

    for (var start = 0; start + frameSize <= n; start += hopSize) {
      for (var i = 0; i < frameSize; i++) {
        final w = win[i];
        eRe[i] = eOut[start + i] * w;
        eIm[i] = 0.0;
        yRe[i] = yHat[start + i] * w;
        yIm[i] = 0.0;
      }

      Radix2Fft.transform(eRe, eIm);
      Radix2Fft.transform(yRe, yIm);

      for (var k = 0; k < frameSize; k++) {
        final pE = eRe[k] * eRe[k] + eIm[k] * eIm[k] + 1e-12;
        final pY = yRe[k] * yRe[k] + yIm[k] * yIm[k];
        final rawGain = math.max(gMin, 1.0 - alpha * (pY / (pE + pY)));
        final smoothGain = 0.4 * prevGain[k] + 0.6 * rawGain;
        prevGain[k] = smoothGain;

        eRe[k] *= smoothGain;
        eIm[k] *= smoothGain;
      }

      Radix2Fft.transform(eRe, eIm, inverse: true);

      for (var i = 0; i < frameSize; i++) {
        final w = win[i];
        out[start + i] += eRe[i] * w;
        norm[start + i] += w * w;
      }
    }

    for (var i = 0; i < n; i++) {
      if (norm[i] > 1e-8) {
        out[i] /= norm[i];
      } else {
        out[i] = eOut[i];
      }
    }
    return out;
  }
}

double computeErleDb(
  Float64List dMic,
  Float64List eOut, {
  List<bool>? activeMask,
}) {
  const eps = 1e-12;
  var sumIn = 0.0;
  var sumOut = 0.0;
  var count = 0;

  for (var i = 0; i < dMic.length; i++) {
    if (activeMask != null && !activeMask[i]) continue;
    sumIn += dMic[i] * dMic[i];
    sumOut += eOut[i] * eOut[i];
    count++;
  }

  if (count == 0) {
    for (var i = 0; i < dMic.length; i++) {
      sumIn += dMic[i] * dMic[i];
      sumOut += eOut[i] * eOut[i];
    }
    count = math.max(1, dMic.length);
  }

  final pIn = (sumIn / count) + eps;
  final pOut = (sumOut / count) + eps;
  return 10.0 * (math.log(pIn / pOut) / math.ln10);
}
