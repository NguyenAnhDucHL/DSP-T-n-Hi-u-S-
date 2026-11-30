import 'dart:math' as math;
import 'dart:typed_data';

import 'package:aec_mobile_app/core/dsp/dsp_modules.dart';

/// Đầu ra của bộ lọc thích nghi tuyến tính (`lib/core/dsp/`).
class AdaptiveFilterOutput {
  const AdaptiveFilterOutput({
    required this.eOut,
    required this.yHat,
    required this.dtdMask,
  });

  final Float64List eOut;
  final Float64List yHat;
  final List<bool> dtdMask;
}

/// Lớp cơ sở trừu tượng (OOP) quy định chuẩn cho mọi bộ lọc thích nghi AEC.
abstract class BaseAdaptiveFilter {
  BaseAdaptiveFilter({required this.filterLength, required this.stepSize});

  final int filterLength;
  final double stepSize;

  AdaptiveFilterOutput update(
    Float64List xFar,
    Float64List dMic, {
    bool enableDtd = true,
    double dtdThreshold = 0.85,
  });

  void reset();
}

/// Bộ lọc thích nghi miền thời gian NLMS kèm Geigel DTD.
class NlmsFilter extends BaseAdaptiveFilter {
  NlmsFilter({
    super.filterLength = 1024,
    super.stepSize = 0.25,
    this.eps = 1e-6,
  })  : _w = Float64List(filterLength),
        _xBuf = Float64List(filterLength);

  final double eps;
  final Float64List _w;
  final Float64List _xBuf;

  @override
  void reset() {
    _w.fillRange(0, _w.length, 0.0);
    _xBuf.fillRange(0, _xBuf.length, 0.0);
  }

  @override
  AdaptiveFilterOutput update(
    Float64List xFar,
    Float64List dMic, {
    bool enableDtd = true,
    double dtdThreshold = 0.85,
  }) {
    final nSamples = dMic.length;
    final eOut = Float64List(nSamples);
    final yHatArr = Float64List(nSamples);
    final dtdMask = List<bool>.filled(nSamples, false);
    final dtd = GeigelDtd(threshold: dtdThreshold);

    for (var n = 0; n < nSamples; n++) {
      for (var k = filterLength - 1; k > 0; k--) {
        _xBuf[k] = _xBuf[k - 1];
      }
      _xBuf[0] = xFar[n];

      var yHat = 0.0;
      var energy = eps;
      var farPeak = 0.0;
      for (var k = 0; k < filterLength; k++) {
        final xv = _xBuf[k];
        yHat += _w[k] * xv;
        energy += xv * xv;
        final ax = xv.abs();
        if (ax > farPeak) farPeak = ax;
      }

      yHatArr[n] = yHat;
      final e = dMic[n] - yHat;
      eOut[n] = e;

      if (enableDtd && dtd.isDoubleTalk(dMic[n], farPeak)) {
        dtdMask[n] = true;
        continue;
      }

      if (farPeak > 1e-5) {
        final gain = (stepSize / energy) * e;
        for (var k = 0; k < filterLength; k++) {
          _w[k] += gain * _xBuf[k];
        }
      }
    }

    return AdaptiveFilterOutput(eOut: eOut, yHat: yHatArr, dtdMask: dtdMask);
  }
}

/// Bộ lọc thích nghi miền tần số phân đoạn PBFDAF (Overlap-Save + Radix-2 FFT).
class PbfdafFilter extends BaseAdaptiveFilter {
  PbfdafFilter({
    super.filterLength = 1024,
    super.stepSize = 0.30,
    this.blockSize = 256,
    this.eps = 1e-5,
  })  : fftSize = 2 * blockSize,
        nParts = math.max(1, (filterLength / blockSize).ceil()) {
    _wRe = List.generate(nParts, (_) => Float64List(fftSize));
    _wIm = List.generate(nParts, (_) => Float64List(fftSize));
    _xFdlRe = List.generate(nParts, (_) => Float64List(fftSize));
    _xFdlIm = List.generate(nParts, (_) => Float64List(fftSize));
    _xHist = Float64List(blockSize);
    _pEst = Float64List(fftSize)..fillRange(0, fftSize, 1e-3);
  }

  final int blockSize;
  final int fftSize;
  final int nParts;
  final double eps;

  late final List<Float64List> _wRe;
  late final List<Float64List> _wIm;
  late final List<Float64List> _xFdlRe;
  late final List<Float64List> _xFdlIm;
  late final Float64List _xHist;
  late final Float64List _pEst;

  @override
  void reset() {
    for (var p = 0; p < nParts; p++) {
      _wRe[p].fillRange(0, fftSize, 0.0);
      _wIm[p].fillRange(0, fftSize, 0.0);
      _xFdlRe[p].fillRange(0, fftSize, 0.0);
      _xFdlIm[p].fillRange(0, fftSize, 0.0);
    }
    _xHist.fillRange(0, blockSize, 0.0);
    _pEst.fillRange(0, fftSize, 1e-3);
  }

  @override
  AdaptiveFilterOutput update(
    Float64List xFar,
    Float64List dMic, {
    bool enableDtd = true,
    double dtdThreshold = 0.85,
  }) {
    final nSamples = dMic.length;
    final nBlocks = (nSamples / blockSize).ceil();
    final paddedLen = nBlocks * blockSize;

    final xPad = Float64List(paddedLen)..setAll(0, xFar);
    final dPad = Float64List(paddedLen)..setAll(0, dMic);
    final ePad = Float64List(paddedLen);
    final yPad = Float64List(paddedLen);
    final dtdPad = List<bool>.filled(paddedLen, false);
    final dtd = GeigelDtd(threshold: dtdThreshold);

    final yFftRe = Float64List(fftSize);
    final yFftIm = Float64List(fftSize);
    final eFftRe = Float64List(fftSize);
    final eFftIm = Float64List(fftSize);
    final gradRe = Float64List(fftSize);
    final gradIm = Float64List(fftSize);
    final instPowArr = Float64List(fftSize);
    final effStep = math.min(0.75, 1.4 * stepSize.clamp(0.02, 0.80));

    for (var b = 0; b < nBlocks; b++) {
      final sIdx = b * blockSize;
      final eIdx = sIdx + blockSize;

      for (var p = nParts - 1; p > 0; p--) {
        _xFdlRe[p].setAll(0, _xFdlRe[p - 1]);
        _xFdlIm[p].setAll(0, _xFdlIm[p - 1]);
      }

      final curRe = _xFdlRe[0];
      final curIm = _xFdlIm[0];
      for (var i = 0; i < blockSize; i++) {
        curRe[i] = _xHist[i];
        curRe[blockSize + i] = xPad[sIdx + i];
        _xHist[i] = xPad[sIdx + i];
      }
      curIm.fillRange(0, fftSize, 0.0);
      Radix2Fft.transform(curRe, curIm);

      yFftRe.fillRange(0, fftSize, 0.0);
      yFftIm.fillRange(0, fftSize, 0.0);
      for (var p = 0; p < nParts; p++) {
        final wRe = _wRe[p];
        final wIm = _wIm[p];
        final xRe = _xFdlRe[p];
        final xIm = _xFdlIm[p];
        for (var k = 0; k < fftSize; k++) {
          yFftRe[k] += wRe[k] * xRe[k] - wIm[k] * xIm[k];
          yFftIm[k] += wRe[k] * xIm[k] + wIm[k] * xRe[k];
        }
      }

      Radix2Fft.transform(yFftRe, yFftIm, inverse: true);
      var micPeak = 0.0;
      for (var i = 0; i < blockSize; i++) {
        final yVal = yFftRe[blockSize + i];
        final dVal = dPad[sIdx + i];
        yPad[sIdx + i] = yVal;
        ePad[sIdx + i] = dVal - yVal;
        final ad = dVal.abs();
        if (ad > micPeak) micPeak = ad;
      }

      var farPeak = 0.0;
      final lookbackStart = math.max(0, sIdx - filterLength);
      for (var i = lookbackStart; i < eIdx; i++) {
        final ax = xPad[i].abs();
        if (ax > farPeak) farPeak = ax;
      }
      if (enableDtd && dtd.isDoubleTalk(micPeak, farPeak)) {
        for (var i = sIdx; i < eIdx; i++) {
          dtdPad[i] = true;
        }
        continue;
      }

      var meanPow = 0.0;
      for (var k = 0; k < fftSize; k++) {
        var instPow = 0.0;
        for (var p = 0; p < nParts; p++) {
          final xr = _xFdlRe[p][k];
          final xi = _xFdlIm[p][k];
          instPow += xr * xr + xi * xi;
        }
        instPowArr[k] = instPow;
        meanPow += instPow;
        _pEst[k] = 0.80 * _pEst[k] + 0.20 * instPow + eps;
      }
      meanPow /= fftSize;
      final regFloor = math.max(eps, 1e-4 * meanPow);

      eFftRe.fillRange(0, blockSize, 0.0);
      for (var i = 0; i < blockSize; i++) {
        eFftRe[blockSize + i] = ePad[sIdx + i];
      }
      eFftIm.fillRange(0, fftSize, 0.0);
      Radix2Fft.transform(eFftRe, eFftIm);

      for (var p = 0; p < nParts; p++) {
        final xRe = _xFdlRe[p];
        final xIm = _xFdlIm[p];
        for (var k = 0; k < fftSize; k++) {
          final denom = math.max(_pEst[k], instPowArr[k]) + regFloor;
          final muNorm = effStep / denom;
          gradRe[k] = muNorm * (xRe[k] * eFftRe[k] + xIm[k] * eFftIm[k]);
          gradIm[k] = muNorm * (xRe[k] * eFftIm[k] - xIm[k] * eFftRe[k]);
        }
        Radix2Fft.transform(gradRe, gradIm, inverse: true);

        gradRe.fillRange(blockSize, fftSize, 0.0);
        gradIm.fillRange(0, fftSize, 0.0);
        Radix2Fft.transform(gradRe, gradIm);

        final wRe = _wRe[p];
        final wIm = _wIm[p];
        for (var k = 0; k < fftSize; k++) {
          wRe[k] += gradRe[k];
          wIm[k] += gradIm[k];
        }
      }
    }

    return AdaptiveFilterOutput(
      eOut: Float64List.sublistView(ePad, 0, nSamples),
      yHat: Float64List.sublistView(yPad, 0, nSamples),
      dtdMask: dtdPad.sublist(0, nSamples),
    );
  }
}
