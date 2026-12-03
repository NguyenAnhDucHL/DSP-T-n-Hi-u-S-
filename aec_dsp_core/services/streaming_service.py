"""Dịch vụ xử lý khử tiếng vang thời gian thực theo từng khối (`services/streaming_service.py`).

Tích hợp đầy đủ 4 tầng cho môi trường thu-phát thật (macOS Core Audio / Windows WASAPI):
1. Tiền lọc High-pass 85 Hz (Butterworth bậc 2) loại ù nền DC.
2. Bộ căn trễ thời gian thực (GCC-PHAT trên tín hiệu giảm mẫu 4×, bù trễ phần cứng tới 500 ms)
   giúp tiếng vọng luôn nằm gọn trong cửa sổ PBFDAF dù độ trễ driver lên tới 200–350 ms.
3. Bộ lọc thích nghi đa phân vùng miền tần số PBFDAF kèm DTD tự hiệu chuẩn độ lợi loa–micro.
4. Hậu lọc triệt vang dư STFT Overlap-Add (mạnh khi chỉ có đầu xa, bảo toàn giọng khi nói đè).
"""

from __future__ import annotations

import threading
from collections import deque

import numpy as np
from scipy import signal

from aec_dsp_core.constants import DEFAULT_HIGHPASS_CUTOFF_HZ, DEFAULT_SAMPLE_RATE

# Khối nào bộ lọc làm tín hiệu to hơn chừng này lần micro gốc thì gửi micro gốc thay vì e = d - y
NEVER_LOUDER_RATIO = 1.05


class StreamingPBFDAFAEC:
    """Bộ khử tiếng vang thời gian thực theo khối `block_size` (mặc định 256 mẫu = 16 ms @ 16 kHz)."""

    def __init__(
        self,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        block_size: int = 256,
        filter_length: int = 2048,
        step_size: float = 0.30,
        enable_aec: bool = True,
        enable_highpass: bool = True,
        enable_dtd: bool = True,
        enable_postfilter: bool = True,
        enable_delay_align: bool = True,
        max_delay_ms: float = 600.0,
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
        self.enable_delay_align = bool(enable_delay_align)
        self.max_delay_ms = float(max(0.0, max_delay_ms))
        self.dtd_threshold = float(dtd_threshold)
        self.eps = float(eps)

        self._decim = 4 if self.block_size % 4 == 0 else 1
        self._decim_blk = self.block_size // self._decim
        self._max_delay_samples = int(round(self.max_delay_ms * self.sample_rate / 1000.0))
        self._corr_win_decim = max(2048, int(round(1.5 * self.sample_rate / self._decim)))
        self._corr_nfft = 1 << int(np.ceil(np.log2(2 * self._corr_win_decim)))

        self._sos = signal.butter(
            2,
            DEFAULT_HIGHPASS_CUTOFF_HZ,
            btype="highpass",
            fs=self.sample_rate,
            output="sos",
        )
        self._hann = signal.windows.hann(self.fft_size, sym=False).astype(np.float64)
        self._corr_win_hann = signal.windows.tukey(self._corr_win_decim, alpha=0.10).astype(
            np.float64
        )
        self._init_state()

    def _init_state(self) -> None:
        self._zi_x = np.zeros((self._sos.shape[0], 2), dtype=np.float64)
        self._zi_d = np.zeros((self._sos.shape[0], 2), dtype=np.float64)

        self._x_delay_line = np.zeros(
            self._max_delay_samples + self.block_size, dtype=np.float64
        )
        self._x_corr_buf = np.zeros(self._corr_win_decim, dtype=np.float64)
        self._d_corr_buf = np.zeros(self._corr_win_decim, dtype=np.float64)
        self._bulk_delay_samples = 0
        self._estimated_delay_samples = 0
        self._pending_delay_candidate: int | None = None
        self._delay_locked = False
        self._blocks_since_delay_check = 0

        self._reset_filter_state()

    def _reset_filter_state(self) -> None:
        self._W = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self._X_fdl = np.zeros((self.n_parts, self.n_bins), dtype=np.complex128)
        self._x_hist = np.zeros(self.block_size, dtype=np.float64)
        self._p_est = np.full(self.n_bins, 1e-3, dtype=np.float64)
        self._far_peaks: deque[float] = deque([0.0] * self.n_parts, maxlen=self.n_parts)
        self._far_rms_hist: deque[float] = deque([0.0] * self.n_parts, maxlen=self.n_parts)

        self._e_prev = np.zeros(self.block_size, dtype=np.float64)
        self._y_prev = np.zeros(self.block_size, dtype=np.float64)
        self._x_pf_prev = np.zeros(self.block_size, dtype=np.float64)
        self._p_far_env = np.zeros(self.n_bins, dtype=np.float64)
        self._ola_tail = np.zeros(self.block_size, dtype=np.float64)
        self._prev_gain = np.ones(self.n_bins, dtype=np.float64)

        self._erle_p_in = 1e-6
        self._erle_p_out = 1e-6
        self._erle_db = 0.0
        self._echo_gain = 1.2
        self._active_far_blocks = 0
        self._diverge_blocks = 0
        self._blocks_processed = 0

    @property
    def bulk_delay_samples(self) -> int:
        """Độ trễ phần cứng đang được bù trên đường tham chiếu loa (mẫu)."""
        return self._bulk_delay_samples

    @property
    def estimated_delay_samples(self) -> int:
        """Tổng độ trễ ước lượng giữa loa và micro (mẫu)."""
        return self._estimated_delay_samples

    @property
    def estimated_delay_ms(self) -> float:
        """Tổng độ trễ ước lượng giữa loa và micro (ms)."""
        return 1000.0 * self._estimated_delay_samples / max(1, self.sample_rate)

    def reset(self) -> None:
        with self._lock:
            self._init_state()

    def update_params(
        self,
        *,
        enable_aec: bool | None = None,
        enable_highpass: bool | None = None,
        enable_dtd: bool | None = None,
        enable_postfilter: bool | None = None,
        enable_delay_align: bool | None = None,
        step_size: float | None = None,
        filter_length: int | None = None,
        dtd_threshold: float | None = None,
    ) -> None:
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
            if enable_delay_align is not None:
                self.enable_delay_align = bool(enable_delay_align)
                if not self.enable_delay_align and self._bulk_delay_samples != 0:
                    self._bulk_delay_samples = 0
                    self._reset_filter_state()
            if step_size is not None:
                self.step_size = float(np.clip(step_size, 0.02, 0.90))
            if dtd_threshold is not None:
                self.dtd_threshold = float(np.clip(dtd_threshold, 0.30, 2.00))
            if filter_length is not None and int(filter_length) != self.filter_length:
                self.filter_length = int(filter_length)
                self.n_parts = max(1, int(np.ceil(self.filter_length / self.block_size)))
                self._init_state()

    def _update_delay_buffers(self, x_blk: np.ndarray, d_blk: np.ndarray) -> None:
        """Cập nhật hàng đợi trễ loa và cửa sổ tương quan giảm mẫu 4×."""
        b = self.block_size
        self._x_delay_line[:-b] = self._x_delay_line[b:]
        self._x_delay_line[-b:] = x_blk

        if self._decim > 1:
            x_dec = x_blk.reshape(self._decim_blk, self._decim).mean(axis=1)
            d_dec = d_blk.reshape(self._decim_blk, self._decim).mean(axis=1)
        else:
            x_dec = x_blk
            d_dec = d_blk
        db = self._decim_blk
        self._x_corr_buf[:-db] = self._x_corr_buf[db:]
        self._x_corr_buf[-db:] = x_dec
        self._d_corr_buf[:-db] = self._d_corr_buf[db:]
        self._d_corr_buf[-db:] = d_dec

    def _maybe_update_bulk_delay(self) -> None:
        """Ước lượng độ trễ phần cứng + phòng bằng GCC-PHAT nhanh (< 0.2 ms) khi chưa khóa hoặc ERLE thấp."""
        if not self.enable_delay_align or self._max_delay_samples <= 0:
            return
        self._blocks_since_delay_check += 1
        check_interval = 10 if not self._delay_locked else 15
        if self._blocks_since_delay_check < check_interval:
            return
        if self._delay_locked and self._erle_db >= 10.0:
            return
        self._blocks_since_delay_check = 0

        x_rms = float(np.sqrt(np.mean(self._x_corr_buf**2)))
        d_rms = float(np.sqrt(np.mean(self._d_corr_buf**2)))
        if x_rms < 0.0035 or d_rms < 0.0015:
            return

        x_win = self._x_corr_buf * self._corr_win_hann
        d_win = self._d_corr_buf * self._corr_win_hann
        x_spec = np.fft.rfft(x_win, n=self._corr_nfft)
        d_spec = np.fft.rfft(d_win, n=self._corr_nfft)
        cross = d_spec * np.conj(x_spec)
        mag = np.abs(cross)
        # GCC-PHAT có điều chuẩn: làm sắc đỉnh trễ của giọng nói mà không khuếch đại nhiễu nền
        phat_denom = mag + 0.12 * float(np.mean(mag)) + 1e-12
        corr = np.fft.irfft(cross / phat_denom, n=self._corr_nfft)

        max_lag_decim = min(self._max_delay_samples // self._decim, self._corr_win_decim - 1)
        search = np.abs(corr[: max_lag_decim + 1])
        peak_idx = int(np.argmax(search))
        peak_val = float(search[peak_idx])
        noise_rms = float(np.sqrt(np.mean(search**2))) + 1e-12
        peak_ratio = peak_val / noise_rms

        # Dự phòng tương quan bao năng lượng (chịu méo pha / loa laptop phi tuyến khi GCC-PHAT yếu)
        if peak_ratio < 4.0:
            x_env = np.abs(x_win)
            d_env = np.abs(d_win)
            x_env = x_env - float(np.mean(x_env))
            d_env = d_env - float(np.mean(d_env))
            env_denom = float(np.linalg.norm(x_env) * np.linalg.norm(d_env)) + 1e-12
            env_corr = np.fft.irfft(
                np.fft.rfft(d_env, n=self._corr_nfft)
                * np.conj(np.fft.rfft(x_env, n=self._corr_nfft)),
                n=self._corr_nfft,
            )
            env_search = np.maximum(0.0, env_corr[: max_lag_decim + 1]) / env_denom
            env_idx = int(np.argmax(env_search))
            env_peak = float(env_search[env_idx])
            env_rms = float(np.sqrt(np.mean(env_search**2))) + 1e-12
            env_ratio = env_peak / env_rms
            if env_peak >= 0.42 and env_ratio >= 3.5:
                peak_idx = env_idx
                peak_ratio = env_ratio
            else:
                return

        est_samples = peak_idx * self._decim
        self._estimated_delay_samples = est_samples

        # Nếu tiếng vọng đã nằm gọn trong vùng hiệu dụng của PBFDAF thì giữ nguyên (không reset trọng số)
        rel_delay = est_samples - self._bulk_delay_samples
        safe_hi = max(self.block_size, self.filter_length - 2 * self.block_size)
        if 0 <= rel_delay <= safe_hi:
            self._delay_locked = True
            self._pending_delay_candidate = None
            return

        margin = min(192, max(64, self.filter_length // 8))
        target_bulk = max(0, min(self._max_delay_samples, est_samples - margin))

        # Xác nhận ổn định (đỉnh rất mạnh >= 6.5× hoặc khớp 2 lần liên tiếp trong ±96 mẫu)
        confirmed = peak_ratio >= 6.5 or (
            self._pending_delay_candidate is not None
            and abs(target_bulk - self._pending_delay_candidate) <= 96
        )
        if not confirmed:
            self._pending_delay_candidate = target_bulk
            return

        self._pending_delay_candidate = None
        if abs(target_bulk - self._bulk_delay_samples) > 96:
            self._bulk_delay_samples = target_bulk
            self._delay_locked = True
            self._reset_filter_state()

    def _get_aligned_far_block(self) -> np.ndarray:
        b = self.block_size
        delay = self._bulk_delay_samples
        if delay <= 0:
            return self._x_delay_line[-b:]
        end = len(self._x_delay_line) - delay
        return self._x_delay_line[end - b : end]

    def process_block(
        self,
        x_far_block: np.ndarray,
        d_mic_block: np.ndarray,
    ) -> tuple[np.ndarray, float, bool]:
        """Xử lý 1 khối tín hiệu (độ dài `block_size`), trả về `(e_out, erle_db, dtd_active)`."""
        with self._lock:
            x_blk = np.asarray(x_far_block, dtype=np.float64).ravel()
            d_blk = np.asarray(d_mic_block, dtype=np.float64).ravel()
            n_in = len(d_blk)

            if n_in == 0:
                return np.zeros(0, dtype=np.float64), self._erle_db, False

            if n_in != self.block_size:
                x_pad = np.zeros(self.block_size, dtype=np.float64)
                d_pad = np.zeros(self.block_size, dtype=np.float64)
                take = min(n_in, self.block_size)
                x_pad[:take] = x_blk[:take]
                d_pad[:take] = d_blk[:take]
                x_blk = x_pad
                d_blk = d_pad

            if self.enable_highpass:
                x_hp, self._zi_x = signal.sosfilt(self._sos, x_blk, zi=self._zi_x)
                d_hp, self._zi_d = signal.sosfilt(self._sos, d_blk, zi=self._zi_d)
                x_blk = np.asarray(x_hp, dtype=np.float64)
                d_blk = np.asarray(d_hp, dtype=np.float64)

            self._update_delay_buffers(x_blk, d_blk)

            if not self.enable_aec:
                self._erle_db = 0.0
                return d_blk[:n_in].copy(), 0.0, False

            raw_far_rms = float(np.sqrt(np.mean(x_blk**2)))
            if raw_far_rms > 0.003:
                self._maybe_update_bulk_delay()

            x_aligned = self._get_aligned_far_block()

            self._X_fdl[1:] = self._X_fdl[:-1]
            x_win = np.concatenate([self._x_hist, x_aligned])
            self._X_fdl[0] = np.fft.rfft(x_win)
            self._x_hist = x_aligned.copy()
            far_rms = float(np.sqrt(np.mean(x_aligned**2)))
            self._far_peaks.append(float(np.max(np.abs(x_aligned))))
            self._far_rms_hist.append(far_rms)

            y_fft = np.sum(self._W * self._X_fdl, axis=0)
            y_blk = np.fft.irfft(y_fft, n=self.fft_size)[self.block_size :]
            e_blk = d_blk - y_blk

            far_peak = max(self._far_peaks)
            far_window_rms = max(self._far_rms_hist)
            mic_peak = float(np.max(np.abs(d_blk)))
            d_rms = float(np.sqrt(np.mean(d_blk**2)))
            y_rms = float(np.sqrt(np.mean(y_blk**2)))
            e_rms = float(np.sqrt(np.mean(e_blk**2)))

            # Chỉ coi đầu xa có tín hiệu thật khi cửa sổ bộ lọc vượt ngưỡng nhiễu nền (-49 dB RMS),
            # tránh bộ lọc tự học nhiễu mic im lặng nhưng vẫn bắt được giọng nói nhỏ từ điện thoại.
            far_active_for_adapt = far_window_rms > 0.0035 and far_peak > 0.010

            # Chốt chặn phân kỳ cứng: chỉ kích hoạt khi tín hiệu mic đủ lớn (> -36 dB) và bộ lọc
            # thực sự khuếch đại sai số (e_rms > 1.45 * d_rms và y_rms > 1.25 * d_rms), tránh đánh nhầm
            # vào khoảng lặng giữa các âm tiết.
            diverging = (
                far_active_for_adapt
                and d_rms > 0.015
                and y_rms > 1.25 * d_rms
                and e_rms > 1.45 * d_rms
            )
            if diverging:
                self._diverge_blocks += 1
                e_blk = d_blk.copy()
                y_blk = np.zeros_like(y_blk)
                e_rms = d_rms
                y_rms = 0.0
                if self._diverge_blocks >= 5:
                    self._W.fill(0.0)
                    self._p_est.fill(1e-3)
                    self._delay_locked = False
                    self._pending_delay_candidate = None
                    self._diverge_blocks = 0
            elif far_active_for_adapt:
                self._diverge_blocks = max(0, self._diverge_blocks - 1)

            # Chốt "không bao giờ to hơn micro gốc", kể cả khi micro nhỏ (dưới ngưỡng phân kỳ cứng):
            # khử vang của OS/driver Realtek đã xóa tiếng vọng thì y là bản sao giọng người bên kia
            # và d - y lại BƠM tiếng vọng vào. Gửi d (hậu lọc vẫn dùng y); bộ lọc vẫn học bằng e thật.
            e_send = e_blk
            if e_rms > NEVER_LOUDER_RATIO * d_rms + 1e-6:
                e_send = d_blk

            if far_rms > 0.005:
                self._active_far_blocks += 1

            warmup_done = self._active_far_blocks >= 25
            # Nếu bộ lọc đang triệt rõ tiếng vang (e_rms < 0.72 * d_rms) thì chắc chắn không phải nói đè
            actively_canceling = d_rms > 1e-4 and e_rms < 0.72 * d_rms
            expected_echo_rms = max(y_rms, self._echo_gain * far_window_rms)
            # Bảo vệ ngay cả trong giai đoạn warmup: chỉ chặn khi micro to gấp > 6× đỉnh RMS đầu xa
            # (vẫn cho phép laptop Windows bật Mic Boost 3–5× học bình thường).
            nearend_dominant = far_active_for_adapt and (d_rms > 6.0 * max(far_window_rms, 1e-5))
            dtd_active = (
                self.enable_dtd
                and not actively_canceling
                and far_active_for_adapt
                and (
                    nearend_dominant
                    or (
                        warmup_done
                        and (d_rms > 1.35 * max(expected_echo_rms, 1e-5))
                        and (
                            mic_peak
                            > self.dtd_threshold * max(0.85, self._echo_gain * 0.90) * far_peak
                        )
                    )
                )
            )

            if not dtd_active and not diverging and far_active_for_adapt:
                if far_rms > 0.005:
                    inst_gain = float(np.clip(d_rms / max(far_rms, 1e-4), 0.20, 6.0))
                    self._echo_gain = 0.92 * self._echo_gain + 0.08 * inst_gain

                inst_pow = np.sum(np.abs(self._X_fdl) ** 2, axis=0)
                self._p_est = 0.80 * self._p_est + 0.20 * inst_pow + self.eps
                reg_floor = max(self.eps, 1e-4 * float(np.mean(inst_pow)))
                e_fft = np.fft.rfft(
                    np.concatenate([np.zeros(self.block_size, dtype=np.float64), e_blk])
                )
                eff_step = min(0.55, 1.4 * float(np.clip(self.step_size, 0.02, 0.80)))
                norm_step = eff_step / (np.maximum(self._p_est, inst_pow) + reg_floor)
                leakage = 0.9998

                for p in range(self.n_parts):
                    grad_freq = norm_step * np.conj(self._X_fdl[p]) * e_fft
                    grad_time = np.fft.irfft(grad_freq, n=self.fft_size)[: self.block_size]
                    self._W[p] = leakage * self._W[p] + np.fft.rfft(
                        np.concatenate([grad_time, np.zeros(self.block_size, dtype=np.float64)])
                    )

                max_w_mag = float(np.max(np.abs(self._W)))
                if max_w_mag > 12.0:
                    self._W *= 12.0 / max_w_mag

            x_pf_frame = np.concatenate([self._x_pf_prev, x_aligned]) * self._hann
            self._x_pf_prev = x_aligned.copy()
            p_x_now = np.abs(np.fft.rfft(x_pf_frame)) ** 2
            self._p_far_env = 0.65 * self._p_far_env + 0.35 * p_x_now

            if self.enable_postfilter:
                e_frame = np.concatenate([self._e_prev, e_send]) * self._hann
                y_frame = np.concatenate([self._y_prev, y_blk]) * self._hann
                self._e_prev = e_send.copy()
                self._y_prev = y_blk.copy()

                e_stft = np.fft.rfft(e_frame)
                y_stft = np.fft.rfft(y_frame)
                p_e = np.abs(e_stft) ** 2 + 1e-12
                p_y = np.abs(y_stft) ** 2
                if dtd_active or not far_active_for_adapt:
                    echo_ratio = p_y / (p_e + p_y)
                    gain = (
                        np.clip(1.0 - 0.50 * echo_ratio, 0.40, 1.0)
                        if dtd_active
                        else np.ones(self.n_bins, dtype=np.float64)
                    )
                else:
                    # Tầng triệt vang dư phi tuyến kiểu WebRTC AEC3: kết hợp phổ vang tuyến tính `p_y`
                    # và biên phổ đầu xa đã căn trễ (`_p_far_env`) để khử luôn méo loa & vang đuôi laptop
                    # khi chắc chắn đầu gần đang im (không nói đè).
                    echo_only = self._active_far_blocks >= 8 and (
                        d_rms <= 1.30 * max(expected_echo_rms, 1e-5)
                    )
                    if echo_only:
                        nl_scale = 0.45 * (min(self._echo_gain, 3.0) ** 2)
                        p_echo_est = np.maximum(p_y, nl_scale * self._p_far_env)
                        echo_ratio = p_echo_est / (p_e + p_echo_est)
                        gain = np.clip(1.0 - 1.45 * echo_ratio, 0.015, 1.0)
                    else:
                        echo_ratio = p_y / (p_e + p_y)
                        gain = np.clip(1.0 - 1.25 * echo_ratio, 0.02, 1.0)
                alpha = np.where(gain < self._prev_gain, 0.25, 0.55)
                self._prev_gain = alpha * self._prev_gain + (1.0 - alpha) * gain

                cleaned = np.fft.irfft(e_stft * self._prev_gain, n=self.fft_size)
                out_blk = self._ola_tail + cleaned[: self.block_size]
                self._ola_tail = cleaned[self.block_size :].copy()
            else:
                self._e_prev = e_send.copy()
                self._y_prev = y_blk.copy()
                self._ola_tail.fill(0.0)
                out_blk = e_send

            self._blocks_processed += 1

            if far_active_for_adapt and not dtd_active and d_rms > 0.002:
                p_in = float(np.mean(d_blk**2))
                p_out = float(np.mean(out_blk**2))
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
