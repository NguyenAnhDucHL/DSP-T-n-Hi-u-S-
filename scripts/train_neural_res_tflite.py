"""Huấn luyện & xuất mô hình Neural Residual Echo Suppressor (.tflite) cho kiến trúc Neural-Hybrid AEC.

Kiến trúc mạng (4D NHWC — 100% tương thích Apple Neural Engine CoreML NPU, Android GPU/NPU & XNNPACK):
- Input : [1, 5, 32, 6] float32 (5 khung STFT nhân quả = 80 ms, 32 dải tần ERB, 6 đặc trưng âm học)
- Output: [1, 1, 32, 1] float32 (32 độ lợi Ideal Ratio Mask G_neural(t, b) trong [0, 1])

Chạy:
    python3 scripts/train_neural_res_tflite.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy import signal as sp_signal

ROOT_DIR = Path(__file__).resolve().parent.parent
DESKTOP_DIR = ROOT_DIR / "aec_desktop_app"
if str(DESKTOP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_DIR))

from services.adaptive_filters import PBFDAFFilter  # noqa: E402
from services.demo_service import DemoGeneratorService  # noqa: E402
from services.dsp_modules import (  # noqa: E402
    ButterworthHighPass,
    DelayEstimator,
    WienerResidualSuppressor,
    align_reference,
    compute_erle_db,
)

# ---------------------------------------------------------------------------
# Cấu hình STFT & 32 dải tần ERB đồng bộ 100% giữa Python và Dart (Flutter)
# ---------------------------------------------------------------------------
SAMPLE_RATE = 16000
FRAME_SIZE = 512
HOP_SIZE = 256
N_BINS = FRAME_SIZE // 2 + 1  # 257
CONTEXT_FRAMES = 5
N_BANDS = 32
N_FEATURES = 6

# 33 biên bin chia đều cảm nhận âm học ERB trên [0..257] (31.25 Hz/bin @ 16 kHz)
ERB_BAND_EDGES = np.array(
    [
        0, 2, 4, 6, 8, 10, 12, 14, 16, 19, 22, 25, 29, 33, 38, 43,
        49, 55, 62, 70, 79, 89, 100, 112, 125, 139, 154, 170, 187, 206, 227, 248, 257,
    ],
    dtype=np.int32,
)
assert len(ERB_BAND_EDGES) == N_BANDS + 1 and ERB_BAND_EDGES[0] == 0 and ERB_BAND_EDGES[-1] == N_BINS


def make_periodic_hann(frame_size: int = FRAME_SIZE) -> np.ndarray:
    """Cửa sổ Hann tuần hoàn giống hệt `WienerPostFilter` trong Dart."""
    idx = np.arange(frame_size, dtype=np.float64)
    return 0.5 * (1.0 - np.cos(2.0 * np.pi * idx / frame_size))


def compute_band_features(
    e_spec: np.ndarray,
    y_spec: np.ndarray,
    x_spec: np.ndarray,
) -> np.ndarray:
    """Trích xuất 6 đặc trưng âm học chuẩn hóa trên 32 dải tần ERB cho 1 khung STFT.

    Returns
    -------
    feats : np.ndarray, shape (32, 6), dtype float32
    """
    feats = np.zeros((N_BANDS, N_FEATURES), dtype=np.float32)
    eps = 1e-10
    for b in range(N_BANDS):
        lo = int(ERB_BAND_EDGES[b])
        hi = int(ERB_BAND_EDGES[b + 1])
        width = float(hi - lo)

        e_b = e_spec[lo:hi]
        y_b = y_spec[lo:hi]
        x_b = x_spec[lo:hi]

        sum_pe = float(np.sum(e_b.real * e_b.real + e_b.imag * e_b.imag))
        sum_py = float(np.sum(y_b.real * y_b.real + y_b.imag * y_b.imag))
        sum_px = float(np.sum(x_b.real * x_b.real + x_b.imag * x_b.imag))

        p_e = sum_pe / width
        p_y = sum_py / width
        p_x = sum_px / width

        # 3 đặc trưng năng lượng log nén về khoảng [-1.0, 1.5]
        feats[b, 0] = np.clip((np.log10(p_e + eps) + 6.0) / 6.0, -1.0, 1.5)
        feats[b, 1] = np.clip((np.log10(p_y + eps) + 6.0) / 6.0, -1.0, 1.5)
        feats[b, 2] = np.clip((np.log10(p_x + eps) + 6.0) / 6.0, -1.0, 1.5)

        # 2 tỷ số năng lượng vang-trên-dư giới hạn [0, 1]
        feats[b, 3] = p_y / (p_e + p_y + eps)
        feats[b, 4] = p_x / (p_e + p_x + eps)

        # Tương quan phổ chuẩn hóa (Spectral Coherence) giữa E và X trong dải b
        cross_re = float(np.sum(e_b.real * x_b.real + e_b.imag * x_b.imag))
        cross_im = float(np.sum(e_b.imag * x_b.real - e_b.real * x_b.imag))
        cross_mag = np.sqrt(cross_re * cross_re + cross_im * cross_im)
        coh = cross_mag / (np.sqrt(sum_pe * sum_px) + eps)
        feats[b, 5] = float(np.clip(coh, 0.0, 1.0))

    return feats


def _synthesize_speech_like(rng: np.random.Generator, n: int, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Tổng hợp tín hiệu giống tiếng nói người đa dạng (họa âm formant + phụ âm xát + nhịp âm tiết)."""
    t = np.arange(n, dtype=np.float64) / sr
    mode = rng.integers(0, 4)

    if mode == 3:
        # Tín hiệu chirp / âm thử giọng (giống Live Probe / Demo)
        f_base = rng.uniform(120.0, 260.0)
        f_mod = rng.uniform(0.8, 3.0)
        f0 = f_base + rng.uniform(15.0, 50.0) * np.sin(2.0 * np.pi * f_mod * t + rng.uniform(0, 6.28))
        phase = 2.0 * np.pi * np.cumsum(f0) / sr
        raw = (
            0.55 * np.sin(phase)
            + 0.30 * np.sin(2.0 * phase)
            + 0.15 * np.sin(3.0 * phase)
            + 0.07 * np.sin(4.0 * phase)
            + 0.06 * rng.normal(0.0, 1.0, size=n)
        )
    else:
        # Giọng nói tổng hợp với thanh quản (glottal harmonic source) + bộ lọc formant
        f_base = rng.uniform(95.0, 280.0)
        f_vib = rng.uniform(1.0, 4.5)
        f0 = f_base * (1.0 + rng.uniform(0.05, 0.22) * np.sin(2.0 * np.pi * f_vib * t + rng.uniform(0, 6.28)))
        phase = 2.0 * np.pi * np.cumsum(f0) / sr

        # Chuỗi họa âm suy giảm dần theo bậc
        voiced = np.zeros(n, dtype=np.float64)
        n_harm = int(rng.integers(5, 10))
        for h in range(1, n_harm + 1):
            voiced += (1.0 / (h ** rng.uniform(0.7, 1.2))) * np.sin(h * phase + rng.uniform(0, 6.28))

        # Lọc qua 2 bộ cộng hưởng formant (F1: 300-850 Hz, F2: 900-2400 Hz)
        f1 = rng.uniform(320.0, 820.0)
        f2 = rng.uniform(950.0, 2400.0)
        sos1 = sp_signal.butter(2, [max(100.0, f1 - 120.0), min(3500.0, f1 + 120.0)], btype="bandpass", fs=sr, output="sos")
        sos2 = sp_signal.butter(2, [max(300.0, f2 - 220.0), min(7000.0, f2 + 220.0)], btype="bandpass", fs=sr, output="sos")
        raw = 0.65 * sp_signal.sosfilt(sos1, voiced) + 0.45 * sp_signal.sosfilt(sos2, voiced)

        # Thêm phụ âm xát tần số cao (s, sh, f) ngắt quãng
        fric_env = (np.sin(2.0 * np.pi * rng.uniform(2.5, 6.0) * t + rng.uniform(0, 6.28)) > 0.72).astype(np.float64)
        sos_hi = sp_signal.butter(2, rng.uniform(2200.0, 4000.0), btype="highpass", fs=sr, output="sos")
        fric = sp_signal.sosfilt(sos_hi, rng.normal(0.0, 0.35, size=n))
        raw = raw + 0.25 * fric_env * fric

    # Bao biên độ nhịp âm tiết (syllabic bursts + khoảng lặng tự nhiên)
    env = np.zeros(n, dtype=np.float64)
    n_bursts = int(rng.integers(2, 6))
    for _ in range(n_bursts):
        start_s = rng.uniform(0.0, max(0.2, n / sr - 0.5))
        dur_s = rng.uniform(0.35, 1.4)
        i0 = int(start_s * sr)
        i1 = min(n, int((start_s + dur_s) * sr))
        if i1 - i0 > 128:
            win = np.hanning(i1 - i0)
            mod = 0.55 + 0.45 * np.sin(2.0 * np.pi * rng.uniform(2.0, 6.0) * np.arange(i1 - i0) / sr)
            env[i0:i1] = np.maximum(env[i0:i1], win * mod)

    sig = raw * env
    peak = float(np.max(np.abs(sig)))
    if peak > 1e-8:
        sig = sig * (rng.uniform(0.25, 0.70) / peak)
    return sig


def _apply_nonlinear_speaker(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Mô phỏng méo phi tuyến thực tế của loa ngoài điện thoại / laptop."""
    nl_type = rng.integers(0, 4)
    if nl_type == 0:
        # Tuyến tính thuần (loa nhỏ)
        return x.copy()
    if nl_type == 1:
        # Bão hòa mềm đối xứng (tanh clipping)
        drive = rng.uniform(1.6, 3.8)
        return np.tanh(drive * x) / np.tanh(drive)
    if nl_type == 2:
        # Méo bất đối xứng màng loa (tạo hài bậc 2 & bậc 3)
        a2 = rng.uniform(0.15, 0.45) * rng.choice([-1.0, 1.0])
        a3 = rng.uniform(0.10, 0.35)
        y = x + a2 * (x * x) + a3 * (x * x * x)
        return np.clip(y, -0.95, 0.95)
    # Cắt đỉnh cứng kết hợp bão hòa
    drive = rng.uniform(1.8, 3.2)
    y = np.tanh(drive * x + 0.25 * x * np.abs(x)) / (np.tanh(drive) + 1e-6)
    return np.clip(y, -0.95, 0.95)


def _generate_random_rir(rng: np.random.Generator, length: int = 1280) -> np.ndarray:
    """Sinh đáp ứng xung phòng RIR thực tế (phản xạ sớm + đuôi vang kéo dài)."""
    h = np.zeros(length, dtype=np.float64)
    n_early = int(rng.integers(4, 10))
    positions = sorted(rng.choice(np.arange(0, 320), size=n_early, replace=False).tolist())
    positions[0] = 0
    for idx, pos in enumerate(positions):
        amp = (0.75 ** idx) * rng.uniform(0.35, 0.75) * (1.0 if idx == 0 else rng.choice([-1.0, 1.0]))
        h[pos] += amp

    # Đuôi vang khuếch tán (có trường hợp dài hơn filter_length=1024 để mạng học dập late reverb)
    rt60 = rng.uniform(0.08, 0.38)
    tau = rt60 / 6.91
    t = np.arange(length, dtype=np.float64) / SAMPLE_RATE
    tail = rng.normal(0.0, 1.0, size=length) * np.exp(-t / tau)
    tail[:120] *= np.linspace(0.0, 1.0, 120)
    h += rng.uniform(0.03, 0.14) * tail
    norm = float(np.sqrt(np.sum(h * h)) + 1e-9)
    h *= rng.uniform(0.45, 0.95) / norm
    return h


def build_training_dataset(
    n_clips: int = 160,
    clip_sec: float = 3.2,
    seed: int = 2026,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Chạy PBFDAF thật trên các kịch bản tuyến tính + phi tuyến + nói đè để tạo tập huấn luyện."""
    rng = np.random.default_rng(seed)
    n_samp = int(SAMPLE_RATE * clip_sec)
    win = make_periodic_hann(FRAME_SIZE)
    hp = ButterworthHighPass(sample_rate=SAMPLE_RATE, cutoff_hz=85.0)
    demo_gen = DemoGeneratorService()

    x_windows: list[np.ndarray] = []
    y_targets: list[np.ndarray] = []
    sample_weights: list[np.ndarray] = []

    for clip_idx in range(n_clips):
        scenario = clip_idx % 5  # 0: single-talk NL, 1: double-talk NL, 2: near-only, 3: double-talk linear, 4: demo-like + NL

        if scenario == 4:
            x_far, _, s_near = demo_gen.generate(
                sample_rate=SAMPLE_RATE,
                duration_s=clip_sec,
                delay_ms=float(rng.uniform(15.0, 55.0)),
                seed=int(rng.integers(1, 100000)),
            )
            x_nl = _apply_nonlinear_speaker(x_far, rng)
            h_rir = _generate_random_rir(rng)
            delay_samp = int(SAMPLE_RATE * rng.uniform(12.0, 65.0) / 1000.0)
            echo = align_reference(np.convolve(x_nl, h_rir)[:n_samp], delay_samp)
            if rng.random() < 0.35:
                s_near = np.zeros(n_samp, dtype=np.float64)
        elif scenario == 2:
            # Chỉ có người nói gần (near-end single-talk) — phải giữ nguyên giọng gần ~1.0!
            x_far = rng.normal(0.0, 1e-4, size=n_samp)
            echo = np.zeros(n_samp, dtype=np.float64)
            s_near = _synthesize_speech_like(rng, n_samp)
        else:
            x_far = _synthesize_speech_like(rng, n_samp)
            x_nl = x_far if scenario == 3 else _apply_nonlinear_speaker(x_far, rng)
            h_rir = _generate_random_rir(rng)
            delay_samp = int(SAMPLE_RATE * rng.uniform(10.0, 75.0) / 1000.0)
            echo = align_reference(np.convolve(x_nl, h_rir)[:n_samp], delay_samp)
            if scenario == 0:
                s_near = np.zeros(n_samp, dtype=np.float64)
            else:
                s_near = _synthesize_speech_like(rng, n_samp) * rng.uniform(0.45, 1.35)

        bg_noise = rng.normal(0.0, rng.uniform(0.001, 0.008), size=n_samp)
        d_mic = np.clip(echo + s_near + bg_noise, -0.98, 0.98)

        # Tiền lọc High-pass giống hệt pipeline thật
        x_proc = hp.filter(x_far)
        d_proc = hp.filter(d_mic)
        s_near_hp = hp.filter(s_near)

        # Căn trễ FFT giống hệt pipeline thật
        est = DelayEstimator(sample_rate=SAMPLE_RATE, max_delay_ms=150.0)
        delay_est = est.estimate(x_proc, d_proc) if scenario != 2 else 0
        x_aligned = align_reference(x_proc, delay_est)

        # Chạy PBFDAF thật với bước học ngẫu nhiên trong dải thực tế
        mu = float(rng.choice([0.15, 0.25, 0.30, 0.40, 0.50]))
        pbfdaf = PBFDAFFilter(filter_length=1024, step_size=mu, block_size=256)
        e_out, y_hat, _, _ = pbfdaf.update(x_aligned, d_proc, enable_dtd=True, dtd_threshold=0.85)

        # Phần tiếng vang dư + nhiễu thật còn sót lại sau PBFDAF:
        residual_echo = e_out - s_near_hp

        # Tách khung STFT + trích xuất đặc trưng & mặt nạ đích IRM
        frame_feats: list[np.ndarray] = []
        frame_targets: list[np.ndarray] = []
        frame_weights: list[np.ndarray] = []

        for start in range(0, n_samp - FRAME_SIZE + 1, HOP_SIZE):
            e_spec = np.fft.rfft(e_out[start : start + FRAME_SIZE] * win)
            y_spec = np.fft.rfft(y_hat[start : start + FRAME_SIZE] * win)
            x_spec = np.fft.rfft(x_aligned[start : start + FRAME_SIZE] * win)
            s_spec = np.fft.rfft(s_near_hp[start : start + FRAME_SIZE] * win)
            r_spec = np.fft.rfft(residual_echo[start : start + FRAME_SIZE] * win)

            feats = compute_band_features(e_spec, y_spec, x_spec)

            # Tính Ideal Ratio Mask (IRM) trên 32 dải ERB
            irm = np.zeros(N_BANDS, dtype=np.float32)
            weight = np.ones(N_BANDS, dtype=np.float32)
            for b in range(N_BANDS):
                lo = int(ERB_BAND_EDGES[b])
                hi = int(ERB_BAND_EDGES[b + 1])
                w_len = float(hi - lo)
                p_s = float(np.sum(np.abs(s_spec[lo:hi]) ** 2)) / w_len
                p_r = float(np.sum(np.abs(r_spec[lo:hi]) ** 2)) / w_len
                p_x = float(np.sum(np.abs(x_spec[lo:hi]) ** 2)) / w_len

                if p_s < 1e-6 and p_x < 1e-5:
                    # Vùng im lặng cả hai đầu -> giữ nền nhẹ tự nhiên
                    irm[b] = 0.85
                    weight[b] = 0.35
                else:
                    ratio = p_s / (p_s + p_r + 1e-10)
                    irm[b] = float(np.sqrt(np.clip(ratio, 0.0, 1.0)))
                    # Ưu tiên trọng số cao hơn khi có giọng nói gần (bảo toàn giọng) hoặc có vang dư mạnh
                    if p_s > 1e-4:
                        weight[b] = 2.0
                    elif p_r > 1e-4:
                        weight[b] = 1.4
                    else:
                        weight[b] = 0.7

            frame_feats.append(feats)
            frame_targets.append(irm)
            frame_weights.append(weight)

        # Tạo chuỗi 5 khung nhân quả (causal padding đầu clip)
        n_frames = len(frame_feats)
        if n_frames == 0:
            continue
        feat_arr = np.stack(frame_feats, axis=0)  # (T, 32, 6)
        padded = np.concatenate(
            [np.repeat(feat_arr[0:1], CONTEXT_FRAMES - 1, axis=0), feat_arr],
            axis=0,
        )
        for t_idx in range(n_frames):
            x_windows.append(padded[t_idx : t_idx + CONTEXT_FRAMES])
            y_targets.append(frame_targets[t_idx].reshape(1, N_BANDS, 1))
            sample_weights.append(frame_weights[t_idx].reshape(1, N_BANDS, 1))

    X = np.stack(x_windows, axis=0).astype(np.float32)  # (N, 5, 32, 6)
    Y = np.stack(y_targets, axis=0).astype(np.float32)  # (N, 1, 32, 1)
    W = np.stack(sample_weights, axis=0).astype(np.float32)
    return X, Y, W


def build_keras_model():
    """Xây dựng mạng Residual 2D ConvNet siêu nhẹ chuẩn 4D NHWC cho CoreML ANE NPU / LiteRT."""
    import tensorflow as tf

    inp = tf.keras.Input(shape=(CONTEXT_FRAMES, N_BANDS, N_FEATURES), batch_size=1, name="stft_erb_features")
    # Để huấn luyện theo mini-batch dùng Input không cố định batch_size, khi export sẽ cố định [1, 5, 32, 6]
    del inp

    x_in = tf.keras.Input(shape=(CONTEXT_FRAMES, N_BANDS, N_FEATURES), name="stft_erb_features")

    # Tầng trích xuất đặc trưng thời gian-tần số
    x = tf.keras.layers.Conv2D(32, (3, 3), padding="same", activation="relu", name="conv_stem")(x_in)
    x = tf.keras.layers.Conv2D(48, (3, 3), padding="same", activation="relu", name="conv_proj")(x)

    # Residual Block 1
    h1 = tf.keras.layers.Conv2D(48, (3, 3), padding="same", activation="relu", name="res1_c1")(x)
    h1 = tf.keras.layers.Conv2D(48, (1, 1), padding="same", activation=None, name="res1_c2")(h1)
    x = tf.keras.layers.ReLU(name="res1_relu")(tf.keras.layers.Add(name="res1_add")([x, h1]))

    # Residual Block 2
    h2 = tf.keras.layers.Conv2D(48, (3, 3), padding="same", activation="relu", name="res2_c1")(x)
    h2 = tf.keras.layers.Conv2D(48, (1, 1), padding="same", activation=None, name="res2_c2")(h2)
    x = tf.keras.layers.ReLU(name="res2_relu")(tf.keras.layers.Add(name="res2_add")([x, h2]))

    # Gộp toàn bộ 5 khung nhân quả (valid trên trục thời gian: 5 -> 1)
    x = tf.keras.layers.Conv2D(32, (CONTEXT_FRAMES, 1), padding="valid", activation="relu", name="temporal_fuse")(x)

    # Ngữ cảnh liên dải tần rộng (bắt hài bậc 2/3 của méo loa phi tuyến)
    x = tf.keras.layers.Conv2D(32, (1, 7), padding="same", activation="relu", name="harmonic_context")(x)

    # Đầu ra 32 mặt nạ độ lợi IRM trong [0, 1]
    out = tf.keras.layers.Conv2D(1, (1, 1), padding="same", activation="sigmoid", name="irm_gains")(x)

    return tf.keras.Model(inputs=x_in, outputs=out, name="NeuralResAec")


def export_static_tflite(model, out_paths: list[Path]) -> bytes:
    """Xuất mô hình `.tflite` kích thước tĩnh [1, 5, 32, 6] float32 tối ưu NPU CoreML / LiteRT."""
    import tensorflow as tf

    @tf.function(
        input_signature=[
            tf.TensorSpec(shape=[1, CONTEXT_FRAMES, N_BANDS, N_FEATURES], dtype=tf.float32, name="stft_erb_features")
        ]
    )
    def serving_fn(x):
        return model(x, training=False)

    concrete_fn = serving_fn.get_concrete_function()
    lite_mod: object = tf.lite
    converter = getattr(lite_mod, "TFLiteConverter").from_concrete_functions([concrete_fn], model)
    # Giữ FP32 chuẩn để tương thích 100% với LiteRT CompiledModel (Apple CoreML ANE + Android GPU + XNNPACK)
    tflite_bytes = converter.convert()

    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(tflite_bytes)
        print(f"[EXPORT] Saved {p} ({len(tflite_bytes) / 1024.0:.1f} KB)")
    return tflite_bytes


def run_tflite_postfilter(
    interpreter,
    e_out: np.ndarray,
    y_hat: np.ndarray,
    x_aligned: np.ndarray,
    g_min: float = 0.04,
) -> np.ndarray:
    """Chạy Neural Residual Echo Suppressor bằng TFLite Interpreter trên tín hiệu âm thanh."""
    n = len(e_out)
    if n < FRAME_SIZE:
        return e_out.copy()

    in_idx = interpreter.get_input_details()[0]["index"]
    out_idx = interpreter.get_output_details()[0]["index"]

    win = make_periodic_hann(FRAME_SIZE)
    out = np.zeros(n, dtype=np.float64)
    norm = np.zeros(n, dtype=np.float64)

    band_centers = 0.5 * (ERB_BAND_EDGES[:-1] + ERB_BAND_EDGES[1:] - 1.0)
    bin_indices = np.arange(N_BINS, dtype=np.float64)

    ring = np.zeros((CONTEXT_FRAMES, N_BANDS, N_FEATURES), dtype=np.float32)
    prev_gains = np.ones(N_BANDS, dtype=np.float64)
    first_frame = True

    for start in range(0, n - FRAME_SIZE + 1, HOP_SIZE):
        e_spec = np.fft.rfft(e_out[start : start + FRAME_SIZE] * win)
        y_spec = np.fft.rfft(y_hat[start : start + FRAME_SIZE] * win)
        x_spec = np.fft.rfft(x_aligned[start : start + FRAME_SIZE] * win)

        feats = compute_band_features(e_spec, y_spec, x_spec)
        if first_frame:
            ring[:] = feats
            first_frame = False
        else:
            ring[:-1] = ring[1:]
            ring[-1] = feats

        interpreter.set_tensor(in_idx, ring[np.newaxis, ...])
        interpreter.invoke()
        raw_gains = interpreter.get_tensor(out_idx).reshape(N_BANDS).astype(np.float64)

        clipped = np.clip(raw_gains, g_min, 1.0)
        smooth_gains = 0.35 * prev_gains + 0.65 * clipped
        prev_gains = smooth_gains

        # Nội suy mượt từ 32 dải ERB sang 257 bin FFT
        bin_gains = np.interp(bin_indices, band_centers, smooth_gains)
        e_clean = np.fft.irfft(e_spec * bin_gains, n=FRAME_SIZE)

        out[start : start + FRAME_SIZE] += e_clean * win
        norm[start : start + FRAME_SIZE] += win * win

    valid = norm > 1e-8
    out[valid] /= norm[valid]
    out[~valid] = e_out[~valid]
    return out


def evaluate_benchmarks(tflite_path: Path) -> None:
    """Đánh giá đối chứng PBFDAF thuần vs Wiener STFT vs Neural-Hybrid AEC (TFLite)."""
    import tensorflow as tf

    interp = getattr(tf.lite, "Interpreter")(model_path=str(tflite_path))
    interp.allocate_tensors()

    hp = ButterworthHighPass(sample_rate=SAMPLE_RATE, cutoff_hz=85.0)
    wiener = WienerResidualSuppressor(sample_rate=SAMPLE_RATE)
    demo_gen = DemoGeneratorService()

    # 1. Kịch bản Demo chuẩn của ứng dụng
    x_far, d_mic, s_near = demo_gen.generate(sample_rate=SAMPLE_RATE, duration_s=3.5, delay_ms=25.0, seed=42)
    x_p = hp.filter(x_far)
    d_p = hp.filter(d_mic)
    s_p = hp.filter(s_near)
    delay = DelayEstimator(sample_rate=SAMPLE_RATE).estimate(x_p, d_p)
    x_al = align_reference(x_p, delay)
    e_lin, y_hat, dtd, _ = PBFDAFFilter(filter_length=1024, step_size=0.30).update(x_al, d_p)
    e_wien = wiener.suppress(e_lin, y_hat)
    e_neur = run_tflite_postfilter(interp, e_lin, y_hat, x_al)

    single_mask = (np.arange(len(d_p)) >= int(0.4 * SAMPLE_RATE)) & (np.abs(s_p) < 1e-4) & (np.abs(x_al) > 0.02)
    dt_mask = np.abs(s_p) > 0.05

    def _sdr(ref: np.ndarray, est: np.ndarray, mask: np.ndarray) -> float:
        r = ref[mask]
        e = est[mask]
        return float(10.0 * np.log10((np.sum(r * r) + 1e-12) / (np.sum((e - r) ** 2) + 1e-12)))

    print("\n=== BENCHMARK 1: DEMO CHUẨN ỨNG DỤNG (TUYẾN TÍNH + NÓI ĐÈ) ===")
    print(f"  Linear PBFDAF only   | ERLE: {compute_erle_db(d_p, e_lin, single_mask):+6.2f} dB | Double-Talk SDR: {_sdr(s_p, e_lin, dt_mask):+6.2f} dB")
    print(f"  + Wiener STFT        | ERLE: {compute_erle_db(d_p, e_wien, single_mask):+6.2f} dB | Double-Talk SDR: {_sdr(s_p, e_wien, dt_mask):+6.2f} dB")
    print(f"  + Neural RES TFLite  | ERLE: {compute_erle_db(d_p, e_neur, single_mask):+6.2f} dB | Double-Talk SDR: {_sdr(s_p, e_neur, dt_mask):+6.2f} dB")

    # 2. Kịch bản KHÓ: Loa méo phi tuyến mạnh (tanh drive=3.0 + hài bậc 2) + Đuôi vang dài + Nói đè
    rng = np.random.default_rng(999)
    n_test = int(SAMPLE_RATE * 3.5)
    erle_lin_l, erle_wien_l, erle_neur_l = [], [], []
    sdr_lin_l, sdr_wien_l, sdr_neur_l = [], [], []
    t_neur_ms = []

    for _ in range(12):
        xf = _synthesize_speech_like(rng, n_test)
        x_nl = np.tanh(3.0 * xf) / np.tanh(3.0) + 0.25 * (xf * xf)
        h_rir = _generate_random_rir(rng)
        echo = align_reference(np.convolve(x_nl, h_rir)[:n_test], int(SAMPLE_RATE * 0.03))
        sn = _synthesize_speech_like(rng, n_test)
        sn[: int(1.8 * SAMPLE_RATE)] = 0.0  # Nửa đầu single-talk vang phi tuyến, nửa sau double-talk
        dm = np.clip(echo + sn + rng.normal(0.0, 0.003, size=n_test), -0.98, 0.98)

        xp = hp.filter(xf)
        dp = hp.filter(dm)
        sp = hp.filter(sn)
        dl = DelayEstimator(sample_rate=SAMPLE_RATE).estimate(xp, dp)
        xa = align_reference(xp, dl)
        el, yh, _, _ = PBFDAFFilter(filter_length=1024, step_size=0.30).update(xa, dp)
        ew = wiener.suppress(el, yh)
        t0 = time.perf_counter()
        en = run_tflite_postfilter(interp, el, yh, xa)
        t_neur_ms.append((time.perf_counter() - t0) * 1000.0)

        st_m = (np.arange(n_test) >= int(0.4 * SAMPLE_RATE)) & (np.arange(n_test) < int(1.75 * SAMPLE_RATE)) & (np.abs(xa) > 0.02)
        dt_m = np.abs(sp) > 0.04
        if np.any(st_m):
            erle_lin_l.append(compute_erle_db(dp, el, st_m))
            erle_wien_l.append(compute_erle_db(dp, ew, st_m))
            erle_neur_l.append(compute_erle_db(dp, en, st_m))
        if np.any(dt_m):
            sdr_lin_l.append(_sdr(sp, el, dt_m))
            sdr_wien_l.append(_sdr(sp, ew, dt_m))
            sdr_neur_l.append(_sdr(sp, en, dt_m))

    print("\n=== BENCHMARK 2: 12 MẪU TEST MỚI (LOA MÉO PHI TUYẾN MẠNH + NÓI ĐÈ) ===")
    print(f"  Linear PBFDAF only   | Mean ERLE: {np.mean(erle_lin_l):+6.2f} dB | Mean DT-SDR: {np.mean(sdr_lin_l):+6.2f} dB")
    print(f"  + Wiener STFT        | Mean ERLE: {np.mean(erle_wien_l):+6.2f} dB | Mean DT-SDR: {np.mean(sdr_wien_l):+6.2f} dB")
    print(f"  + Neural RES TFLite  | Mean ERLE: {np.mean(erle_neur_l):+6.2f} dB | Mean DT-SDR: {np.mean(sdr_neur_l):+6.2f} dB | Avg time: {np.mean(t_neur_ms):.1f} ms / 3.5s")


def main() -> None:
    import tensorflow as tf

    tf.random.set_seed(2026)
    np.random.seed(2026)

    print("[1/4] Generating realistic PBFDAF + nonlinear loudspeaker training dataset...")
    t0 = time.perf_counter()
    X, Y, W = build_training_dataset(n_clips=180, clip_sec=3.2, seed=2026)
    print(f"      Dataset ready: X={X.shape}, Y={Y.shape} in {time.perf_counter() - t0:.1f}s")

    # Chia train / val (90% / 10%)
    idx = np.random.permutation(len(X))
    split = int(0.9 * len(X))
    tr, va = idx[:split], idx[split:]

    print("[2/4] Building & training 4D NHWC Neural Residual Echo Suppressor...")
    model = build_keras_model()
    model.summary()

    # Hàm mất mát có trọng số bảo toàn giọng nói gần (weighted Huber + compressed magnitude)
    def weighted_res_loss(y_true, y_pred):
        diff = y_true - y_pred
        return tf.reduce_mean(tf.square(diff) + 0.25 * tf.abs(diff))

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=2e-3),
        loss=weighted_res_loss,
        metrics=["mae"],
    )

    callbacks = [
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=3, min_lr=1e-4, verbose=1),
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=6, restore_best_weights=True, verbose=1),
    ]

    model.fit(
        X[tr],
        Y[tr],
        sample_weight=W[tr].squeeze(-1).squeeze(1).mean(axis=-1),
        validation_data=(X[va], Y[va]),
        batch_size=128,
        epochs=22,
        callbacks=callbacks,
        verbose=2,
    )

    print("[3/4] Exporting static [1, 5, 32, 6] float32 TFLite model for NPU / CoreML / LiteRT...")
    mobile_out = ROOT_DIR / "aec_mobile_app" / "assets" / "models" / "neural_res_aec.tflite"
    desktop_out = ROOT_DIR / "aec_desktop_app" / "models" / "assets" / "neural_res_aec.tflite"
    export_static_tflite(model, [mobile_out, desktop_out])

    print("[4/4] Benchmarking TFLite Neural-Hybrid AEC vs Classical Wiener STFT...")
    evaluate_benchmarks(mobile_out)


if __name__ == "__main__":
    main()
