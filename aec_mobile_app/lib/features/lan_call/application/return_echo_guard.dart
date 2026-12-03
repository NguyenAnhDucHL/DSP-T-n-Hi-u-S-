import 'dart:math' as math;
import 'dart:typed_data';

/// Bộ chặn tiếng vọng dội ngược từ phòng họp trên thiết bị Mobile (`return_echo_guard.dart`).
///
/// Trong cuộc gọi thực tế (đặc biệt phòng nhiều máy qua Cloud Relay 4G/Wi-Fi), giọng nói do
/// Mobile phát đi (`TX`) có thể bị loa–micro của một máy đối phương dội ngược về luồng nhận (`RX`)
/// sau khoảng `64 ms – 1.200 ms` nếu máy kia dùng bản cũ hoặc loa laptop méo phi tuyến mạnh.
///
/// Thuật toán:
/// - Tách mỗi khung `16 ms` (`256` mẫu @ 16 kHz) thành 2 dải tần (thấp `< ~800 Hz`, cao `> ~800 Hz`).
/// - So tương quan trượt (`W = 60` khung ≈ `960 ms`) giữa `RX` của từng `peerId` và lịch sử `TX`
///   trong khoảng trễ `64 ms .. 1.200 ms`; yêu cầu đồng thuận cả 2 dải tần + khóa trễ ổn định.
/// - Khi xác định chắc chắn tín hiệu `RX` là giọng của chính Mobile dội về (và đối phương không
///   nói đè to hơn), giảm biên độ mượt xuống `-30 dB`; thả ngay về `0 dB` khi đối phương nói.
class MobileReturnEchoGuard {
  static const int _frameSamples = 256; // 16 ms @ 16 kHz
  static const int _corrWindow =
      60; // 960 ms (~3-4 âm tiết để không nhầm giọng người khác)
  static const int _minLag = 4; // 64 ms
  static const int _maxLag = 75; // 1200 ms (bao phủ cả LAN và Cloud 4G)
  static const int _txHistoryCapacity = _corrWindow + _maxLag + 16;

  final List<double> _txLp = <double>[];
  final List<double> _txHp = <double>[];
  final List<double> _txRms = <double>[];
  double _txLpState = 0.0;
  final List<int> _txRemainder = <int>[];

  final Map<String, _PeerReturnState> _peers = <String, _PeerReturnState>{};

  /// Ghi nhận khung PCM16 LE 16 kHz mà micro Mobile vừa gửi đi lên phòng gọi.
  void recordLocalTx(Uint8List pcmBytes) {
    final sampleCount = pcmBytes.length ~/ 2;
    if (sampleCount <= 0) return;

    final bd = ByteData.sublistView(pcmBytes);
    for (var i = 0; i < sampleCount; i++) {
      _txRemainder.add(bd.getInt16(i * 2, Endian.little));
    }

    var offset = 0;
    while (_txRemainder.length - offset >= _frameSamples) {
      var lpAcc = 0.0;
      var hpAcc = 0.0;
      var lp = _txLpState;
      for (var j = 0; j < _frameSamples; j++) {
        final s = _txRemainder[offset + j] / 32768.0;
        lp = 0.73 * lp + 0.27 * s;
        final hp = s - lp;
        lpAcc += lp * lp;
        hpAcc += hp * hp;
      }
      _txLpState = lp;
      final lpRms = math.sqrt(lpAcc / _frameSamples);
      final hpRms = math.sqrt(hpAcc / _frameSamples);
      _txLp.add(lpRms);
      _txHp.add(hpRms);
      _txRms.add(math.sqrt((lpAcc + hpAcc) / _frameSamples));
      offset += _frameSamples;
    }

    if (offset > 0) {
      _txRemainder.removeRange(0, offset);
    }
    if (_txRms.length > _txHistoryCapacity) {
      final drop = _txRms.length - _txHistoryCapacity;
      _txLp.removeRange(0, drop);
      _txHp.removeRange(0, drop);
      _txRms.removeRange(0, drop);
    }
  }

  /// Lọc bỏ tiếng vọng dội ngược của chính Mobile trên luồng `RX` từ `peerId`.
  ///
  /// Khi `enabled == false` (người dùng tắt `AEC MOBILE`), trả nguyên gói gốc để đối chiếu.
  Uint8List filterRemoteRx(
    String peerId,
    Uint8List pcmBytes, {
    required bool enabled,
  }) {
    final sampleCount = pcmBytes.length ~/ 2;
    if (!enabled || sampleCount < _frameSamples) {
      return pcmBytes;
    }

    final key = peerId.isEmpty ? 'lan' : peerId;
    final st = _peers.putIfAbsent(key, _PeerReturnState.new);
    final bdIn = ByteData.sublistView(pcmBytes);

    Uint8List? outBytes;
    ByteData? bdOut;

    var pos = 0;
    while (pos + _frameSamples <= sampleCount) {
      var lpAcc = 0.0;
      var hpAcc = 0.0;
      var lp = st.lpState;
      for (var j = 0; j < _frameSamples; j++) {
        final s = bdIn.getInt16((pos + j) * 2, Endian.little) / 32768.0;
        lp = 0.73 * lp + 0.27 * s;
        final hp = s - lp;
        lpAcc += lp * lp;
        hpAcc += hp * hp;
      }
      st.lpState = lp;
      final lpRms = math.sqrt(lpAcc / _frameSamples);
      final hpRms = math.sqrt(hpAcc / _frameSamples);
      final fullRms = math.sqrt((lpAcc + hpAcc) / _frameSamples);

      st.pushRx(lpRms, hpRms, fullRms, _corrWindow);
      final prevGain = st.currentGain;
      final nextGain = _evaluateGain(st, fullRms);

      if (prevGain < 0.995 || nextGain < 0.995) {
        if (outBytes == null) {
          outBytes = Uint8List.fromList(pcmBytes);
          bdOut = ByteData.sublistView(outBytes);
        }
        final step = (nextGain - prevGain) / _frameSamples;
        for (var j = 0; j < _frameSamples; j++) {
          final g = prevGain + step * j;
          final raw = bdIn.getInt16((pos + j) * 2, Endian.little);
          final scaled = (raw * g).round().clamp(-32767, 32767);
          bdOut!.setInt16((pos + j) * 2, scaled, Endian.little);
        }
      }

      pos += _frameSamples;
    }

    return outBytes ?? pcmBytes;
  }

  double _evaluateGain(_PeerReturnState st, double rxRms) {
    final txLen = _txRms.length;
    final rxLen = st.rxRms.length;
    if (rxLen < _corrWindow || txLen < _corrWindow + _minLag + 2) {
      st.currentGain = 1.0;
      return 1.0;
    }

    st.evalCounter++;
    if (st.evalCounter % 2 == 0) {
      _updateCorrelationLock(st, txLen);
    }

    var suppress = false;
    var holdAttenuation = false;
    if (st.lagStreak >= 3 && st.lockedLag >= _minLag) {
      final center = txLen - 1 - st.lockedLag;
      var refEnergy = 0.0;
      final lo = math.max(0, center - 2);
      final hi = math.min(txLen - 1, center + 2);
      for (var idx = lo; idx <= hi; idx++) {
        if (_txRms[idx] > refEnergy) {
          refEnergy = _txRms[idx];
        }
      }

      final alignedTx = _txRms[center];
      if (refEnergy > 0.008) {
        if (st.lastCorr >= 0.76 && rxRms > 0.008 && alignedTx > 0.008) {
          final instRatio = (rxRms / alignedTx).clamp(0.10, 3.0);
          st.returnGain = 0.85 * st.returnGain + 0.15 * instRatio;
        }
        if (rxRms <= 1.55 * st.returnGain * refEnergy) {
          suppress = true;
        }
      } else if (rxRms < 0.008) {
        // Khoảng lặng giữa 2 âm tiết khi đã khóa trễ vọng: giữ nguyên độ suy giảm
        // để đầu âm tiết vọng tiếp theo không bị lọt 16 ms trước khi đóng cổng.
        holdAttenuation = true;
      }
    }

    if (suppress) {
      st.currentGain = 0.10 * st.currentGain + 0.90 * 0.03;
    } else if (holdAttenuation) {
      st.currentGain = 0.92 * st.currentGain + 0.08 * 0.03;
    } else {
      // Mở cực nhanh khi phát hiện đối phương thật sự lên tiếng (tránh hụt chữ đầu câu)
      st.currentGain = 0.35 * st.currentGain + 0.65 * 1.0;
    }
    return st.currentGain;
  }

  void _updateCorrelationLock(_PeerReturnState st, int txLen) {
    final rxLp = st.rxLp;
    final rxHp = st.rxHp;

    final rxLpStats = _meanAndNorm(rxLp, 0, _corrWindow);
    final rxHpStats = _meanAndNorm(rxHp, 0, _corrWindow);
    if (rxLpStats.std + rxHpStats.std < 0.005) {
      st.lastCorr = 0.0;
      return;
    }

    final maxAvailLag = math.min(_maxLag, txLen - _corrWindow);
    var bestCorr = -1.0;
    var bestLag = -1;

    for (var lag = _minLag; lag <= maxAvailLag; lag++) {
      final start = txLen - lag - _corrWindow;
      final txLpStats = _meanAndNorm(_txLp, start, _corrWindow);
      final txHpStats = _meanAndNorm(_txHp, start, _corrWindow);
      if (txLpStats.std + txHpStats.std < 0.005) {
        continue;
      }

      final cl = _pearson(rxLp, 0, rxLpStats, _txLp, start, txLpStats);
      if (cl <= bestCorr) continue;
      final ch = _pearson(rxHp, 0, rxHpStats, _txHp, start, txHpStats);
      final c = cl < ch ? cl : ch;
      if (c > bestCorr) {
        bestCorr = c;
        bestLag = lag;
      }
    }

    st.lastCorr = bestCorr;
    if (bestCorr >= 0.78 && bestLag >= _minLag) {
      if (st.lockedLag >= 0 && (bestLag - st.lockedLag).abs() <= 3) {
        st.lagStreak = math.min(24, st.lagStreak + 1);
        st.lockedLag = bestLag;
      } else {
        st.lockedLag = bestLag;
        st.lagStreak = 1;
      }
    } else {
      st.lagStreak = math.max(0, st.lagStreak - 2);
    }
  }

  static ({double mean, double norm, double std}) _meanAndNorm(
    List<double> arr,
    int start,
    int len,
  ) {
    var sum = 0.0;
    for (var i = 0; i < len; i++) {
      sum += arr[start + i];
    }
    final mean = sum / len;
    var sq = 0.0;
    for (var i = 0; i < len; i++) {
      final d = arr[start + i] - mean;
      sq += d * d;
    }
    final norm = math.sqrt(sq);
    return (mean: mean, norm: norm, std: math.sqrt(sq / len));
  }

  static double _pearson(
    List<double> a,
    int aStart,
    ({double mean, double norm, double std}) aStats,
    List<double> b,
    int bStart,
    ({double mean, double norm, double std}) bStats,
  ) {
    if (aStats.norm < 1e-6 || bStats.norm < 1e-6) return 0.0;
    var dot = 0.0;
    for (var i = 0; i < _corrWindow; i++) {
      dot += (a[aStart + i] - aStats.mean) * (b[bStart + i] - bStats.mean);
    }
    return dot / (aStats.norm * bStats.norm);
  }

  void removePeer(String peerId) {
    _peers.remove(peerId);
  }

  void clear() {
    _txLp.clear();
    _txHp.clear();
    _txRms.clear();
    _txRemainder.clear();
    _txLpState = 0.0;
    _peers.clear();
  }
}

class _PeerReturnState {
  final List<double> rxLp = <double>[];
  final List<double> rxHp = <double>[];
  final List<double> rxRms = <double>[];
  double lpState = 0.0;
  int evalCounter = 0;
  int lockedLag = -1;
  int lagStreak = 0;
  double lastCorr = 0.0;
  double returnGain = 0.5;
  double currentGain = 1.0;

  void pushRx(double lp, double hp, double full, int maxLen) {
    rxLp.add(lp);
    rxHp.add(hp);
    rxRms.add(full);
    if (rxRms.length > maxLen) {
      rxLp.removeAt(0);
      rxHp.removeAt(0);
      rxRms.removeAt(0);
    }
  }
}
