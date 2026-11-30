"""Bộ xử lý khử tiếng vang thời gian thực theo từng khối (Streaming Real-Time AEC).

Dùng cho luồng gọi thoại song công (Full-Duplex) qua mạng LAN giữa Desktop (Python) và Mobile (Flutter iOS/Android):
1. Tiền lọc thông cao Butterworth bậc 2 lưu trạng thái (Stateful SOS) — không tạo tiếng click biên khối.
2. Lọc thích nghi miền tần số phân đoạn PBFDAF (Overlap-Save FFT) với L = 1024..2048 mẫu (64–128 ms),
   tự động học cả độ trễ DAC/ADC lẫn đáp ứng xung phòng h(n).
3. Bảo vệ nói đè (Geigel DTD) kèm leakage ổn định trọng số khi chạy liên tục.
4. Hậu lọc phi tuyến dập vang dư bằng Wiener Overlap-Add cửa sổ Hann 50% (Perfect Reconstruction).
5. Đo chỉ số ERLE thời gian thực (EMA mượt).
"""

from __future__ import annotations

from collections import deque
import threading
import numpy as np
from scipy import signal


def rms_db(samples: np.ndarray, floor_db: float = -60.0) -> float:
    """Tính mức năng lượng RMS quy đổi sang dBFS."""
    if len(samples) == 0:
        return floor_db
    rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
    if rms <= 1e-6:
        return floor_db
    return float(max(floor_db, 20.0 * np.log10(rms)))


class StreamingPBFDAFAEC:
    """Bộ khử tiếng vang thời gian thực theo khối `block_size` (mặc định 256 mẫu = 16 ms @ 16 kHz)."""

    def __init__(
        self,
        sample_rate: int = 16000,
        block_size: int = 256,
        filter_length: int = 2048,
        step_size: float = 0.30,
        enable_aec: bool = True,
        enable_highpass: bool = True,
        enable_dtd: bool = True,
        enable_postfilter: bool = True,
        dtd_threshold: float = 0.95,
        eps: float = 1e-5,
    ) -> None:
        self._lock = threading.Lock()
        self.sample_rate = int(sample_rate)
        self.block_size = int(block_size)
        self.fft_size = 2 * self.block_size
        self.n_bins = self.fft_size // 2 + 1
        self.filter_length = int(filter_length)
        self.n_parts = max(1, int(np.ceil(self.filter_length / self.block_size)))
        self.step_size = float(step_size)
        self.enable_aec = bool(enable_aec)
        self.enable_highpass = bool(enable_highpass)
        self.enable_dtd = bool(enable_dtd)
        self.enable_postfilter = bool(enable_postfilter)
        self.dtd_threshold = float(dtd_threshold)
        self.eps = float(eps)

        # Bộ lọc thông cao Butterworth bậc 2 (fc = 85 Hz) lưu trạng thái liên tục
        self._sos = signal.butter(
            2, 85.0, btype="highpass", fs=self.sample_rate, output="sos"
        )
        # Cửa sổ Hann chu kỳ cho Overlap-Add 50% (tổng 2 khung chồng bằng 1.0 chính xác)
        self._hann = signal.windows.hann(self.fft_size, sym=False).astype(np.float64)

        self._init_state()

    def _init_state(self) -> None:
        """Khởi tạo toàn bộ bộ đệm và trọng số bên trong về 0."""
        self._zi_x = np.zeros((self._sos.shape[0], 2), dtype=np.float64)
        self._zi_d = np.zeros((self._sos.shape[0], 2), dtype=np.float64)

        self._W = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self._X_fdl = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self._x_hist = np.zeros(self.block_size, dtype=np.float64)
        self._p_est = np.full(self.n_bins, 1e-3, dtype=np.float64)
        self._far_peaks: deque[float] = deque([0.0] * self.n_parts, maxlen=self.n_parts)

        # Bộ đệm Overlap-Add cho hậu lọc Wiener
        self._e_prev = np.zeros(self.block_size, dtype=np.float64)
        self._y_prev = np.zeros(self.block_size, dtype=np.float64)
        self._ola_tail = np.zeros(self.block_size, dtype=np.float64)
        self._prev_gain = np.ones(self.n_bins, dtype=np.float64)

        # Thống kê ERLE làm mượt EMA
        self._erle_p_in = 1e-6
        self._erle_p_out = 1e-6
        self._erle_db = 0.0
        self._blocks_processed = 0

    def reset(self) -> None:
        """Đặt lại toàn bộ trọng số bộ lọc và bộ đệm trạng thái."""
        with self._lock:
            self._init_state()

    def update_params(
        self,
        *,
        enable_aec: bool | None = None,
        enable_highpass: bool | None = None,
        enable_dtd: bool | None = None,
        enable_postfilter: bool | None = None,
        step_size: float | None = None,
        filter_length: int | None = None,
        dtd_threshold: float | None = None,
    ) -> None:
        """Cập nhật tham số nóng an toàn luồng ngay trong khi đang gọi thoại."""
        with self._lock:
            if enable_aec is not None:
                self.enable_aec = bool(enable_aec)
                if not self.enable_aec:
                    self._erle_db = 0.0
            if enable_highpass is not None:
                self.enable_highpass = bool(enable_highpass)
            if enable_dtd is not None:
                self.enable_dtd = bool(enable_dtd)
            if enable_postfilter is not None:
                self.enable_postfilter = bool(enable_postfilter)
            if step_size is not None:
                self.step_size = float(np.clip(step_size, 0.02, 0.90))
            if dtd_threshold is not None:
                self.dtd_threshold = float(np.clip(dtd_threshold, 0.30, 2.00))
            if filter_length is not None and int(filter_length) != self.filter_length:
                self.filter_length = int(filter_length)
                self.n_parts = max(1, int(np.ceil(self.filter_length / self.block_size)))
                self._init_state()

    def process_block(
        self, x_far_block: np.ndarray, d_mic_block: np.ndarray
    ) -> tuple[np.ndarray, float, bool]:
        """Xử lý 1 khối tín hiệu (độ dài `block_size`), trả về `(e_out, erle_db, dtd_active)`."""
        with self._lock:
            x_blk = np.asarray(x_far_block, dtype=np.float64).ravel()
            d_blk = np.asarray(d_mic_block, dtype=np.float64).ravel()
            n_in = len(d_blk)

            if n_in == 0:
                return np.zeros(0, dtype=np.float64), self._erle_db, False

            # Chuẩn hóa chiều dài đúng bằng block_size nếu callback đưa khối lệch kích thước
            if n_in != self.block_size:
                x_pad = np.zeros(self.block_size, dtype=np.float64)
                d_pad = np.zeros(self.block_size, dtype=np.float64)
                take = min(n_in, self.block_size)
                x_pad[:take] = x_blk[:take]
                d_pad[:take] = d_blk[:take]
                x_blk = x_pad
                d_blk = d_pad

            # 1. Tiền lọc thông cao (luôn chạy liên tục để giữ trạng thái mượt)
            if self.enable_highpass:
                x_hp, self._zi_x = signal.sosfilt(self._sos, x_blk, zi=self._zi_x)
                d_hp, self._zi_d = signal.sosfilt(self._sos, d_blk, zi=self._zi_d)
                x_blk = np.asarray(x_hp, dtype=np.float64)
                d_blk = np.asarray(d_hp, dtype=np.float64)

            # Chế độ Tắt AEC (Bypass): trả thẳng tín hiệu Micro để nghe rõ tiếng vọng
            if not self.enable_aec:
                self._erle_db = 0.0
                return d_blk[:n_in].copy(), 0.0, False

            # 2. PBFDAF Overlap-Save FFT
            self._X_fdl[1:] = self._X_fdl[:-1]
            x_win = np.concatenate([self._x_hist, x_blk])
            self._X_fdl[0] = np.fft.rfft(x_win)
            self._x_hist = x_blk.copy()
            self._far_peaks.append(float(np.max(np.abs(x_blk))))

            Y_fft = np.sum(self._W * self._X_fdl, axis=0)
            y_blk = np.fft.irfft(Y_fft, n=self.fft_size)[self.block_size :]
            e_blk = d_blk - y_blk

            # 3. Phát hiện nói đè (Double-Talk Detector)
            far_peak = max(self._far_peaks)
            mic_peak = float(np.max(np.abs(d_blk)))
            far_rms = float(np.sqrt(np.mean(x_blk ** 2)))

            # Cho phép bộ lọc hội tụ trong ~0.4s đầu trước khi khóa DTD chặt
            warmup_done = self._blocks_processed >= 25
            dtd_active = (
                self.enable_dtd
                and warmup_done
                and (far_peak > 1e-4)
                and (mic_peak > self.dtd_threshold * far_peak)
            )

            # 4. Cập nhật trọng số thích nghi trong miền tần số khi không nói đè
            if not dtd_active and far_peak > 1e-4:
                inst_pow = np.sum(np.abs(self._X_fdl) ** 2, axis=0)
                self._p_est = 0.80 * self._p_est + 0.20 * inst_pow + self.eps
                reg_floor = max(self.eps, 1e-4 * float(np.mean(inst_pow)))
                E_fft = np.fft.rfft(
                    np.concatenate([np.zeros(self.block_size, dtype=np.float64), e_blk])
                )
                eff_step = min(0.75, 1.4 * float(np.clip(self.step_size, 0.02, 0.80)))
                norm_step = eff_step / (np.maximum(self._p_est, inst_pow) + reg_floor)
                leakage = 0.9998

                for p in range(self.n_parts):
                    grad_freq = norm_step * np.conj(self._X_fdl[p]) * E_fft
                    grad_time = np.fft.irfft(grad_freq, n=self.fft_size)[: self.block_size]
                    self._W[p] = leakage * self._W[p] + np.fft.rfft(
                        np.concatenate([grad_time, np.zeros(self.block_size, dtype=np.float64)])
                    )

            # 5. Hậu lọc phi tuyến Wiener Overlap-Add (50% Hann) dập tiếng vang dư
            if self.enable_postfilter:
                e_frame = np.concatenate([self._e_prev, e_blk]) * self._hann
                y_frame = np.concatenate([self._y_prev, y_blk]) * self._hann
                self._e_prev = e_blk.copy()
                self._y_prev = y_blk.copy()

                E_stft = np.fft.rfft(e_frame)
                Y_stft = np.fft.rfft(y_frame)
                p_e = np.abs(E_stft) ** 2 + 1e-12
                p_y = np.abs(Y_stft) ** 2
                gain = np.maximum(0.10, 1.0 - 0.85 * (p_y / (p_e + p_y)))
                self._prev_gain = 0.45 * self._prev_gain + 0.55 * gain

                cleaned = np.fft.irfft(E_stft * self._prev_gain, n=self.fft_size)
                out_blk = self._ola_tail + cleaned[: self.block_size]
                self._ola_tail = cleaned[self.block_size :].copy()
            else:
                self._e_prev = e_blk.copy()
                self._y_prev = y_blk.copy()
                self._ola_tail.fill(0.0)
                out_blk = e_blk

            self._blocks_processed += 1

            # 6. Ước lượng chỉ số ERLE thời gian thực (chỉ cập nhật khi có tín hiệu loa & không nói đè)
            if far_rms > 0.008 and not dtd_active:
                p_in = float(np.mean(d_blk ** 2))
                p_out = float(np.mean(out_blk ** 2))
                self._erle_p_in = 0.85 * self._erle_p_in + 0.15 * p_in
                self._erle_p_out = 0.85 * self._erle_p_out + 0.15 * p_out
                self._erle_db = float(
                    np.clip(
                        10.0 * np.log10((self._erle_p_in + 1e-12) / (self._erle_p_out + 1e-12)),
                        -10.0,
                        45.0,
                    )
                )

            out_clipped = np.clip(out_blk, -1.0, 1.0)
            return out_clipped[:n_in].copy(), self._erle_db, dtd_active
