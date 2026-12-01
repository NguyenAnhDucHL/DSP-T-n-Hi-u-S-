import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:flutter_litert/native.dart';

import 'package:aec_mobile_app/core/dsp/dsp_modules.dart';

/// Mô tả trạng thái thực tế của bộ tăng tốc phần cứng LiteRT / TFLite (NPU / GPU / CPU).
class NeuralResRuntimeInfo {
  const NeuralResRuntimeInfo({
    required this.isLoaded,
    required this.backendLabel,
    required this.isHardwareAccelerated,
    this.isNpuActive = false,
    this.isFullyAccelerated = false,
    this.modelSizeBytes = 0,
    this.verificationDeviationPct,
    this.errorDetail,
  });

  final bool isLoaded;
  final String backendLabel;
  final bool isHardwareAccelerated;
  final bool isNpuActive;
  final bool isFullyAccelerated;
  final int modelSizeBytes;
  final double? verificationDeviationPct;
  final String? errorDetail;

  static const unloaded = NeuralResRuntimeInfo(
    isLoaded: false,
    backendLabel: 'Chưa nạp mô hình TFLite',
    isHardwareAccelerated: false,
  );
}

/// Tầng hậu lọc Neural Residual Echo Suppressor (TFLite / LiteRT) cho kiến trúc Neural-Hybrid AEC.
///
/// Đồng bộ 100% cấu hình STFT & 32 dải tần ERB với script huấn luyện `scripts/train_neural_res_tflite.py`:
/// - Input  : `[1, 5, 32, 6]` float32 (5 khung STFT nhân quả = 80 ms, 32 dải ERB, 6 đặc trưng âm học)
/// - Output : `[1, 1, 32, 1]` float32 (32 độ lợi Ideal Ratio Mask G_neural(t, b) trong [0, 1])
/// - Tăng tốc phần cứng: Tự động ưu tiên Apple Neural Engine (CoreML NPU) / Android NPU -> GPU -> CPU XNNPACK
///   kèm tự kiểm chứng độ chính xác số học (`verifyCompiledModel`) ngay khi khởi tạo.
class NeuralResidualEchoSuppressor {
  NeuralResidualEchoSuppressor({this.gMin = 0.04, this.temporalSmooth = 0.35}) {
    _hannWindow = Float64List(frameSize);
    for (var i = 0; i < frameSize; i++) {
      _hannWindow[i] = 0.5 * (1.0 - math.cos(2.0 * math.pi * i / frameSize));
    }
    _bandCenters = Float64List(nBands);
    for (var b = 0; b < nBands; b++) {
      _bandCenters[b] = 0.5 * (erbBandEdges[b] + erbBandEdges[b + 1] - 1.0);
    }
  }

  static const String defaultAssetPath = 'assets/models/neural_res_aec.tflite';
  static const int frameSize = 512;
  static const int hopSize = 256;
  static const int nBins = frameSize ~/ 2 + 1; // 257
  static const int contextFrames = 5;
  static const int nBands = 32;
  static const int nFeatures = 6;
  static const int _frameFeatureLen = nBands * nFeatures; // 192
  static const int _inputTensorLen = contextFrames * _frameFeatureLen; // 960

  /// 33 biên bin FFT phân chia 32 dải tần cảm nhận ERB (0..257 @ 16 kHz).
  static const List<int> erbBandEdges = <int>[
    0,
    2,
    4,
    6,
    8,
    10,
    12,
    14,
    16,
    19,
    22,
    25,
    29,
    33,
    38,
    43,
    49,
    55,
    62,
    70,
    79,
    89,
    100,
    112,
    125,
    139,
    154,
    170,
    187,
    206,
    227,
    248,
    257,
  ];

  final double gMin;
  final double temporalSmooth;

  late final Float64List _hannWindow;
  late final Float64List _bandCenters;

  CompiledModel? _compiledModel;
  Interpreter? _fallbackInterpreter;
  NeuralResRuntimeInfo _runtimeInfo = NeuralResRuntimeInfo.unloaded;

  NeuralResRuntimeInfo get runtimeInfo => _runtimeInfo;
  bool get isReady => _compiledModel != null || _fallbackInterpreter != null;

  /// Nạp mô hình `.tflite` từ Flutter asset bundle.
  Future<NeuralResRuntimeInfo> loadFromAsset({
    String assetPath = defaultAssetPath,
  }) async {
    try {
      final byteData = await rootBundle.load(assetPath);
      final bytes = byteData.buffer.asUint8List(
        byteData.offsetInBytes,
        byteData.lengthInBytes,
      );
      return loadFromBytes(bytes);
    } catch (e) {
      _runtimeInfo = NeuralResRuntimeInfo(
        isLoaded: false,
        backendLabel: 'Lỗi nạp asset TFLite',
        isHardwareAccelerated: false,
        errorDetail: '$e',
      );
      return _runtimeInfo;
    }
  }

  /// Nạp trực tiếp từ file cục bộ (hữu ích cho Unit Test & Benchmark trên máy tính).
  NeuralResRuntimeInfo loadFromFile(String filePath) {
    try {
      final bytes = File(filePath).readAsBytesSync();
      return loadFromBytes(bytes);
    } catch (e) {
      _runtimeInfo = NeuralResRuntimeInfo(
        isLoaded: false,
        backendLabel: 'Lỗi đọc file TFLite',
        isHardwareAccelerated: false,
        errorDetail: '$e',
      );
      return _runtimeInfo;
    }
  }

  /// Nạp mô hình từ buffer byte `.tflite` và chọn bộ tăng tốc tốt nhất:
  /// 1. NPU (Apple Neural Engine CoreML trên iOS/macOS; Qualcomm HTP NPU trên Android)
  /// 2. GPU (Metal trên iOS/macOS; OpenCL/GL trên Android)
  /// 3. CPU (XNNPACK đa luồng)
  NeuralResRuntimeInfo loadFromBytes(Uint8List modelBytes) {
    dispose();
    if (modelBytes.isEmpty) {
      _runtimeInfo = const NeuralResRuntimeInfo(
        isLoaded: false,
        backendLabel: 'File TFLite rỗng',
        isHardwareAccelerated: false,
      );
      return _runtimeInfo;
    }

    final sizeBytes = modelBytes.length;

    // 1. Ưu tiên NPU (Apple Neural Engine CoreML / Android NPU) kèm tự kiểm chứng toán học
    try {
      final npuModel = CompiledModel.fromBufferWithConfig(
        modelBytes,
        config: const CompiledModelConfig.npuWithCpuFallback(),
      );
      final hasNpu =
          !npuModel.didFallback &&
          npuModel.accelerators.contains(Accelerator.npu);
      if (hasNpu) {
        final check = verifyCompiledModel(modelBytes, npuModel);
        if (check.agrees) {
          _compiledModel = npuModel;
          final hwTag = (Platform.isIOS || Platform.isMacOS)
              ? 'NPU · Apple Neural Engine'
              : 'NPU · LiteRT Accelerator';
          _runtimeInfo = NeuralResRuntimeInfo(
            isLoaded: true,
            backendLabel: hwTag,
            isHardwareAccelerated: true,
            isNpuActive: true,
            isFullyAccelerated: npuModel.isFullyAccelerated,
            modelSizeBytes: sizeBytes,
            verificationDeviationPct: check.relativeDeviation * 100.0,
          );
          return _runtimeInfo;
        }
      }
      npuModel.close();
    } catch (_) {
      // Bỏ qua để chuyển xuống tầng GPU
    }

    // 2. Dự phòng tăng tốc GPU (Metal trên iOS/macOS, OpenCL/GL trên Android)
    try {
      final gpuModel = CompiledModel.fromBufferWithGpuFallback(modelBytes);
      final hasGpu =
          !gpuModel.didFallback &&
          gpuModel.accelerators.contains(Accelerator.gpu);
      if (hasGpu) {
        final check = verifyCompiledModel(modelBytes, gpuModel);
        if (check.agrees) {
          _compiledModel = gpuModel;
          final hwTag = (Platform.isIOS || Platform.isMacOS)
              ? 'GPU · Apple Metal'
              : 'GPU · LiteRT OpenCL';
          _runtimeInfo = NeuralResRuntimeInfo(
            isLoaded: true,
            backendLabel: hwTag,
            isHardwareAccelerated: true,
            isNpuActive: false,
            isFullyAccelerated: gpuModel.isFullyAccelerated,
            modelSizeBytes: sizeBytes,
            verificationDeviationPct: check.relativeDeviation * 100.0,
          );
          return _runtimeInfo;
        }
      }
      gpuModel.close();
    } catch (_) {
      // Bỏ qua để chuyển xuống tầng CPU XNNPACK
    }

    // 3. Dự phòng an toàn: CompiledModel CPU (XNNPACK)
    try {
      final cpuModel = CompiledModel.fromBuffer(
        modelBytes,
        accelerators: const {Accelerator.cpu},
      );
      _compiledModel = cpuModel;
      _runtimeInfo = NeuralResRuntimeInfo(
        isLoaded: true,
        backendLabel: 'CPU · LiteRT XNNPACK',
        isHardwareAccelerated: false,
        isNpuActive: false,
        isFullyAccelerated: false,
        modelSizeBytes: sizeBytes,
        verificationDeviationPct: 0.0,
      );
      return _runtimeInfo;
    } catch (_) {
      // Thử classic Interpreter CPU làm chốt chặn cuối
    }

    try {
      final interp = Interpreter.fromBuffer(modelBytes);
      _fallbackInterpreter = interp;
      _runtimeInfo = NeuralResRuntimeInfo(
        isLoaded: true,
        backendLabel: 'CPU · TFLite Interpreter',
        isHardwareAccelerated: false,
        modelSizeBytes: sizeBytes,
      );
      return _runtimeInfo;
    } catch (e) {
      _runtimeInfo = NeuralResRuntimeInfo(
        isLoaded: false,
        backendLabel: 'TFLite chưa khả dụng',
        isHardwareAccelerated: false,
        modelSizeBytes: sizeBytes,
        errorDetail: '$e',
      );
      return _runtimeInfo;
    }
  }

  /// Trích xuất 6 đặc trưng âm học trên 32 dải ERB cho 1 khung phổ FFT.
  static void extractBandFeatures(
    Float64List eRe,
    Float64List eIm,
    Float64List yRe,
    Float64List yIm,
    Float64List xRe,
    Float64List xIm,
    Float32List outFrame,
  ) {
    const eps = 1e-10;
    const invLn10 = 1.0 / math.ln10;

    for (var b = 0; b < nBands; b++) {
      final lo = erbBandEdges[b];
      final hi = erbBandEdges[b + 1];
      final width = (hi - lo).toDouble();

      var sumPe = 0.0;
      var sumPy = 0.0;
      var sumPx = 0.0;
      var crossRe = 0.0;
      var crossIm = 0.0;

      for (var k = lo; k < hi; k++) {
        final er = eRe[k];
        final ei = eIm[k];
        final yr = yRe[k];
        final yi = yIm[k];
        final xr = xRe[k];
        final xi = xIm[k];

        sumPe += er * er + ei * ei;
        sumPy += yr * yr + yi * yi;
        sumPx += xr * xr + xi * xi;

        crossRe += er * xr + ei * xi;
        crossIm += ei * xr - er * xi;
      }

      final pE = sumPe / width;
      final pY = sumPy / width;
      final pX = sumPx / width;

      final f0 = (((math.log(pE + eps) * invLn10) + 6.0) / 6.0).clamp(
        -1.0,
        1.5,
      );
      final f1 = (((math.log(pY + eps) * invLn10) + 6.0) / 6.0).clamp(
        -1.0,
        1.5,
      );
      final f2 = (((math.log(pX + eps) * invLn10) + 6.0) / 6.0).clamp(
        -1.0,
        1.5,
      );
      final f3 = pY / (pE + pY + eps);
      final f4 = pX / (pE + pX + eps);

      final crossMag = math.sqrt(crossRe * crossRe + crossIm * crossIm);
      final coh = (crossMag / (math.sqrt(sumPe * sumPx) + eps)).clamp(0.0, 1.0);

      final base = b * nFeatures;
      outFrame[base] = f0;
      outFrame[base + 1] = f1;
      outFrame[base + 2] = f2;
      outFrame[base + 3] = f3;
      outFrame[base + 4] = f4;
      outFrame[base + 5] = coh;
    }
  }

  /// Chạy suy luận mô hình TFLite trên 1 cửa sổ 5 khung nhân quả `[1, 5, 32, 6]` -> 32 độ lợi IRM.
  Float32List _predictBandGains(Float32List inputFlat) {
    final compiled = _compiledModel;
    if (compiled != null) {
      final outputs = compiled.run(<Float32List>[inputFlat]);
      return outputs.first;
    }

    final interp = _fallbackInterpreter;
    if (interp != null) {
      final in4d = inputFlat.reshape(<int>[
        1,
        contextFrames,
        nBands,
        nFeatures,
      ]);
      final outBuf = Float32List(nBands);
      final out4d = outBuf.reshape(<int>[1, 1, nBands, 1]);
      interp.run(in4d, out4d);
      // Extract back into flat Float32List
      final flat = Float32List(nBands);
      final row = (out4d[0] as List)[0] as List;
      for (var b = 0; b < nBands; b++) {
        flat[b] = ((row[b] as List)[0] as num).toDouble();
      }
      return flat;
    }

    return Float32List(nBands)..fillRange(0, nBands, 1.0);
  }

  /// Triệt tiếng vang dư (kể cả vang méo phi tuyến) trên miền STFT bằng mô hình TFLite.
  Float64List suppress(
    Float64List eOut,
    Float64List yHat,
    Float64List xAligned,
  ) {
    final n = eOut.length;
    if (n < frameSize || !isReady) {
      return Float64List.fromList(eOut);
    }

    final out = Float64List(n);
    final norm = Float64List(n);

    final eRe = Float64List(frameSize);
    final eIm = Float64List(frameSize);
    final yRe = Float64List(frameSize);
    final yIm = Float64List(frameSize);
    final xRe = Float64List(frameSize);
    final xIm = Float64List(frameSize);

    final currentFrameFeats = Float32List(_frameFeatureLen);
    final ringInput = Float32List(_inputTensorLen);
    final prevBandGains = Float64List(nBands)..fillRange(0, nBands, 1.0);
    final smoothBandGains = Float64List(nBands);
    final binGains = Float64List(nBins);

    var firstFrame = true;
    final oneMinusSmooth = 1.0 - temporalSmooth;

    for (var start = 0; start + frameSize <= n; start += hopSize) {
      for (var i = 0; i < frameSize; i++) {
        final w = _hannWindow[i];
        eRe[i] = eOut[start + i] * w;
        eIm[i] = 0.0;
        yRe[i] = yHat[start + i] * w;
        yIm[i] = 0.0;
        xRe[i] = xAligned[start + i] * w;
        xIm[i] = 0.0;
      }

      Radix2Fft.transform(eRe, eIm);
      Radix2Fft.transform(yRe, yIm);
      Radix2Fft.transform(xRe, xIm);

      extractBandFeatures(eRe, eIm, yRe, yIm, xRe, xIm, currentFrameFeats);

      if (firstFrame) {
        for (var f = 0; f < contextFrames; f++) {
          ringInput.setRange(
            f * _frameFeatureLen,
            (f + 1) * _frameFeatureLen,
            currentFrameFeats,
          );
        }
        firstFrame = false;
      } else {
        // Dịch trái bộ đệm 5 khung nhân quả và ghi khung mới nhất vào cuối
        ringInput.setRange(
          0,
          (contextFrames - 1) * _frameFeatureLen,
          ringInput,
          _frameFeatureLen,
        );
        ringInput.setRange(
          (contextFrames - 1) * _frameFeatureLen,
          _inputTensorLen,
          currentFrameFeats,
        );
      }

      final rawGains = _predictBandGains(ringInput);
      for (var b = 0; b < nBands; b++) {
        final g = rawGains[b].toDouble().clamp(gMin, 1.0);
        final sm = temporalSmooth * prevBandGains[b] + oneMinusSmooth * g;
        prevBandGains[b] = sm;
        smoothBandGains[b] = sm;
      }

      // Nội suy tuyến tính mượt từ 32 dải ERB sang 257 bin FFT (chống musical noise)
      _interpolateBandGainsToBins(smoothBandGains, binGains);

      // Nhân phổ đối xứng Hermitian để bảo toàn tín hiệu thực khi IFFT
      eRe[0] *= binGains[0];
      eIm[0] *= binGains[0];
      for (var k = 1; k < nBins - 1; k++) {
        final g = binGains[k];
        eRe[k] *= g;
        eIm[k] *= g;
        final mirror = frameSize - k;
        eRe[mirror] *= g;
        eIm[mirror] *= g;
      }
      final gNyq = binGains[nBins - 1];
      eRe[nBins - 1] *= gNyq;
      eIm[nBins - 1] *= gNyq;

      Radix2Fft.transform(eRe, eIm, inverse: true);

      for (var i = 0; i < frameSize; i++) {
        final w = _hannWindow[i];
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

  void _interpolateBandGainsToBins(
    Float64List bandGains,
    Float64List binGains,
  ) {
    var seg = 0;
    for (var k = 0; k < nBins; k++) {
      final kf = k.toDouble();
      if (kf <= _bandCenters[0]) {
        binGains[k] = bandGains[0];
        continue;
      }
      if (kf >= _bandCenters[nBands - 1]) {
        binGains[k] = bandGains[nBands - 1];
        continue;
      }
      while (seg < nBands - 2 && _bandCenters[seg + 1] < kf) {
        seg++;
      }
      final x0 = _bandCenters[seg];
      final x1 = _bandCenters[seg + 1];
      final t = (kf - x0) / (x1 - x0);
      binGains[k] = bandGains[seg] + t * (bandGains[seg + 1] - bandGains[seg]);
    }
  }

  void dispose() {
    try {
      _compiledModel?.close();
    } catch (_) {}
    try {
      _fallbackInterpreter?.close();
    } catch (_) {}
    _compiledModel = null;
    _fallbackInterpreter = null;
  }
}
