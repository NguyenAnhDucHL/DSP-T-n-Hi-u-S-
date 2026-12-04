import 'dart:async';
import 'dart:collection';
import 'dart:typed_data';

/// Bộ trộn âm thanh PCM16 LE 16 kHz đa nguồn cho phòng họp Cloud nhiều người.
///
/// - Khi chỉ có 1 đầu xa đang phát: truyền thẳng khung PCM16 với độ trễ bổ sung 0 ms.
/// - Khi có từ 2 đầu xa trở lên: gom mẫu theo từng `peerId` và trộn định kỳ mỗi 20 ms
///   (320 mẫu) với giới hạn biên độ `[-32767, 32767]` trước khi đẩy xuống loa phần cứng
///   (để Hardware AEC trên iOS/Android lấy tổng tín hiệu phát làm tham chiếu khử vọng).
class PeerAudioMixer {
  PeerAudioMixer({required void Function(Uint8List mixedPcm) onMixedFrame})
    : _onMixedFrame = onMixedFrame;

  static const int _frameSamples = 320; // 20 ms @ 16 kHz
  static const int _maxBufferedSamplesPerPeer = 3200; // ~200 ms

  final void Function(Uint8List mixedPcm) _onMixedFrame;
  final Map<String, Queue<int>> _buffers = <String, Queue<int>>{};
  Timer? _mixTimer;

  bool get isMixingMultiplePeers => _buffers.length > 1;

  void pushPcm16(String peerId, Uint8List pcmBytes) {
    final sampleCount = pcmBytes.length ~/ 2;
    if (sampleCount <= 0) return;

    final key = peerId.isEmpty ? 'lan' : peerId;
    if (_buffers.isEmpty ||
        (_buffers.length == 1 && _buffers.containsKey(key))) {
      _buffers.putIfAbsent(key, Queue<int>.new);
      if (_mixTimer == null) {
        _onMixedFrame(pcmBytes);
        return;
      }
    }

    final queue = _buffers.putIfAbsent(key, Queue<int>.new);
    final bd = ByteData.sublistView(pcmBytes);
    for (var i = 0; i < sampleCount; i++) {
      queue.addLast(bd.getInt16(i * 2, Endian.little));
    }
    while (queue.length > _maxBufferedSamplesPerPeer) {
      queue.removeFirst();
    }

    if (_buffers.length > 1 && _mixTimer == null) {
      _mixTimer = Timer.periodic(
        const Duration(milliseconds: 20),
        (_) => _drainMixedFrame(),
      );
    }
  }

  void _drainMixedFrame() {
    if (_buffers.isEmpty) {
      _mixTimer?.cancel();
      _mixTimer = null;
      return;
    }

    var anySamples = false;
    for (final q in _buffers.values) {
      if (q.isNotEmpty) {
        anySamples = true;
        break;
      }
    }
    if (!anySamples) return;

    final out = Uint8List(_frameSamples * 2);
    final bd = ByteData.sublistView(out);
    for (var i = 0; i < _frameSamples; i++) {
      var sum = 0;
      for (final q in _buffers.values) {
        if (q.isNotEmpty) {
          sum += q.removeFirst();
        }
      }
      if (sum > 32767) {
        sum = 32767;
      } else if (sum < -32767) {
        sum = -32767;
      }
      bd.setInt16(i * 2, sum, Endian.little);
    }
    _onMixedFrame(out);
  }

  void removePeer(String peerId) {
    _buffers.remove(peerId);
    if (_buffers.length <= 1) {
      _mixTimer?.cancel();
      _mixTimer = null;
      for (final q in _buffers.values) {
        q.clear();
      }
    }
  }

  void clear() {
    _mixTimer?.cancel();
    _mixTimer = null;
    _buffers.clear();
  }
}
