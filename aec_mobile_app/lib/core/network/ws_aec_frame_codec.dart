import 'dart:typed_data';

/// Khung kết quả nhị phân giải mã từ `/api/v1/ws/stream-aec` (Server -> Mobile).
class WsAecOutFrame {
  const WsAecOutFrame({
    required this.seqId,
    required this.eOut,
    required this.erleDb,
    required this.dtdActive,
  });

  final int seqId;
  final Float64List eOut;
  final double erleDb;
  final bool dtdActive;
}

/// Bộ mã hóa / giải mã khung nhị phân WebSocket 16 ms (`lib/core/network/ws_aec_frame_codec.dart`).
///
/// Khớp bit-for-bit với `WS_IN_HEADER (>IH)` và `WS_OUT_HEADER (>IBf)` trong `aec_dsp_backend/common/codecs.py`:
/// - Client -> Server: `[4B uint32 BE seq][2B uint16 BE n_samples][x_far PCM16 LE][d_mic PCM16 LE]`
/// - Server -> Client: `[4B uint32 BE seq][1B flags (bit0=dtd)][4B float32 BE erle_db][e_out PCM16 LE]`
class WsAecFrameCodec {
  const WsAecFrameCodec._();

  static const int inHeaderBytes = 6;
  static const int outHeaderBytes = 9;

  static Uint8List encodeBinaryIn(
    int seqId,
    Float64List xFar,
    Float64List dMic,
  ) {
    final n = xFar.length < dMic.length ? xFar.length : dMic.length;
    final totalBytes = inHeaderBytes + n * 4;
    final buffer = Uint8List(totalBytes);
    final view = ByteData.sublistView(buffer);

    view.setUint32(0, seqId & 0xFFFFFFFF, Endian.big);
    view.setUint16(4, n, Endian.big);

    var offset = inHeaderBytes;
    for (var i = 0; i < n; i++) {
      final clamped = xFar[i].clamp(-1.0, 1.0);
      final pcm = (clamped * 32767.0).round().clamp(-32768, 32767);
      view.setInt16(offset, pcm, Endian.little);
      offset += 2;
    }
    for (var i = 0; i < n; i++) {
      final clamped = dMic[i].clamp(-1.0, 1.0);
      final pcm = (clamped * 32767.0).round().clamp(-32768, 32767);
      view.setInt16(offset, pcm, Endian.little);
      offset += 2;
    }
    return buffer;
  }

  static WsAecOutFrame decodeBinaryOut(Uint8List frame) {
    if (frame.length < outHeaderBytes) {
      throw const FormatException('Khung phản hồi nhị phân WebSocket quá ngắn.');
    }
    final view = ByteData.sublistView(frame);
    final seqId = view.getUint32(0, Endian.big);
    final flags = view.getUint8(4);
    final erleDb = view.getFloat32(5, Endian.big);

    final pcmBytes = frame.length - outHeaderBytes;
    final nSamples = pcmBytes ~/ 2;
    final eOut = Float64List(nSamples);
    for (var i = 0; i < nSamples; i++) {
      eOut[i] =
          view.getInt16(outHeaderBytes + i * 2, Endian.little) / 32768.0;
    }

    return WsAecOutFrame(
      seqId: seqId,
      eOut: eOut,
      erleDb: erleDb,
      dtdActive: (flags & 0x01) != 0,
    );
  }
}
