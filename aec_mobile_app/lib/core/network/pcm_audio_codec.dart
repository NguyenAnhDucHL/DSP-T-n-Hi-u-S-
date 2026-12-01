import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

/// Bộ mã hóa / giải mã âm thanh PCM 16-bit LE và mặt nạ DTD bit-packed (`lib/core/network/pcm_audio_codec.dart`).
///
/// Đồng bộ bit-for-bit với `aec_dsp_backend/common/codecs.py` bên Python.
class PcmAudioCodec {
  const PcmAudioCodec._();

  /// Tính mức công suất RMS (dBFS) trực tiếp từ đệm byte PCM16 little-endian.
  static double computePcm16RmsDb(Uint8List pcmBytes) {
    final sampleCount = pcmBytes.length ~/ 2;
    if (sampleCount <= 0) return -90.0;
    final view = ByteData.sublistView(pcmBytes);
    var sumSq = 0.0;
    for (var i = 0; i < sampleCount; i++) {
      final sample = view.getInt16(i * 2, Endian.little) / 32768.0;
      sumSq += sample * sample;
    }
    final rms = math.sqrt(sumSq / sampleCount);
    if (rms <= 1e-6) return -90.0;
    return (20.0 * math.log(rms) / math.ln10).clamp(-90.0, 0.0);
  }

  /// Mã hóa mảng âm thanh `Float64List` trong `[-1.0, 1.0]` thành Base64 của PCM16 little-endian.
  static String encodePcm16Base64(Float64List samples) {
    final n = samples.length;
    if (n == 0) return '';
    final bytes = Uint8List(n * 2);
    final view = ByteData.sublistView(bytes);
    for (var i = 0; i < n; i++) {
      final clamped = samples[i].clamp(-1.0, 1.0);
      final v = (clamped * 32767.0).round().clamp(-32768, 32767);
      view.setInt16(i * 2, v, Endian.little);
    }
    return base64Encode(bytes);
  }

  /// Giải mã chuỗi Base64 PCM16 little-endian thành `Float64List` trong `[-1.0, 1.0]`.
  static Float64List decodePcm16Base64(String encoded) {
    if (encoded.isEmpty) return Float64List(0);
    final raw = base64Decode(encoded);
    final n = raw.length ~/ 2;
    final out = Float64List(n);
    final view = ByteData.sublistView(raw);
    for (var i = 0; i < n; i++) {
      out[i] = view.getInt16(i * 2, Endian.little) / 32768.0;
    }
    return out;
  }

  /// Giải mã mặt nạ DTD đóng gói bit (LSB-first, khớp `np.packbits(..., bitorder='little')`).
  static List<bool> decodeBoolMaskBase64(String encoded, int length) {
    if (length <= 0) return const <bool>[];
    if (encoded.isEmpty) return List<bool>.filled(length, false);
    final raw = base64Decode(encoded);
    final out = List<bool>.filled(length, false);
    for (var i = 0; i < length; i++) {
      final byteIdx = i >> 3;
      if (byteIdx >= raw.length) break;
      out[i] = ((raw[byteIdx] >> (i & 7)) & 1) != 0;
    }
    return out;
  }
}
