import 'dart:math' as math;
import 'dart:typed_data';

import 'package:aec_mobile_app/core/dsp/adaptive_filters.dart';
import 'package:aec_mobile_app/core/dsp/dsp_modules.dart';
import 'package:aec_mobile_app/features/aec_studio/domain/aec_models.dart';

/// Data Service thực thi chuỗi thuật toán DSP AEC (`lib/data/services/`).
class AecDspService {
  BaseAdaptiveFilter createFilter(AecConfig config) {
    if (config.engine == AecEngineType.nlms) {
      return NlmsFilter(
        filterLength: config.filterLength,
        stepSize: config.stepSize,
      );
    }
    return PbfdafFilter(
      filterLength: config.filterLength,
      stepSize: config.stepSize,
    );
  }

  AecResult process(Float64List xFar, Float64List dMic, AecConfig config) {
    final sw = Stopwatch()..start();
    final n = math.min(xFar.length, dMic.length);
    var xProc = Float64List.sublistView(xFar, 0, n);
    var dProc = Float64List.sublistView(dMic, 0, n);

    if (config.enableHighPass) {
      final hp = ButterworthHighPass(sampleRate: config.sampleRate);
      xProc = hp.filter(xProc);
      dProc = hp.filter(dProc);
    }

    var delaySamples = 0;
    var xAligned = xProc;
    if (config.enableDelayAlign && config.enableAec) {
      final est = DelayEstimator(
        sampleRate: config.sampleRate,
        maxDelayMs: config.maxDelayMs,
      );
      delaySamples = est.estimate(xProc, dProc);
      xAligned = alignReference(xProc, delaySamples);
    }

    if (!config.enableAec) {
      sw.stop();
      return AecResult(
        xFar: xProc,
        dMic: dProc,
        eOut: Float64List.fromList(dProc),
        yHat: Float64List(n),
        dtdMask: List<bool>.filled(n, false),
        delaySamples: 0,
        erleDb: 0.0,
        dtdRatioPct: 0.0,
        elapsedMs: sw.elapsedMicroseconds / 1000.0,
      );
    }

    final filter = createFilter(config);
    final out = filter.update(
      xAligned,
      dProc,
      enableDtd: config.enableDtd,
      dtdThreshold: config.dtdThreshold,
    );

    var eFinal = out.eOut;
    if (config.enablePostFilter) {
      eFinal = WienerPostFilter().suppress(eFinal, out.yHat);
    }

    final skip = math.min(n ~/ 4, (0.3 * config.sampleRate).round());
    final evalMask = List<bool>.filled(n, false);
    var hasEval = false;
    var dtdCount = 0;
    for (var i = 0; i < n; i++) {
      if (out.dtdMask[i]) dtdCount++;
      if (i >= skip && xAligned[i].abs() > 0.02 && !out.dtdMask[i]) {
        evalMask[i] = true;
        hasEval = true;
      }
    }

    final erleDb = computeErleDb(dProc, eFinal, activeMask: hasEval ? evalMask : null);
    final dtdPct = n > 0 ? (100.0 * dtdCount / n) : 0.0;
    sw.stop();

    return AecResult(
      xFar: xProc,
      dMic: dProc,
      eOut: eFinal,
      yHat: out.yHat,
      dtdMask: out.dtdMask,
      delaySamples: delaySamples,
      erleDb: erleDb,
      dtdRatioPct: dtdPct,
      elapsedMs: sw.elapsedMicroseconds / 1000.0,
    );
  }
}
