"""Tầng View — Thành phần vẽ 4 đồ thị dạng sóng và STFT Spectrogram bằng Matplotlib.

Hỗ trợ responsive hoàn toàn theo kích thước khung hiển thị:
- Rộng (>= 560 px): lưới 2×2 tự co giãn cỡ chữ và tự động ngắt dòng tiêu đề cân đối theo
  độ rộng từng cột, tránh chồng chữ hoặc cắt sát mép phải.
- Hẹp (< 560 px): tự động chuyển sang bố cục 4×1 xếp dọc có thể cuộn trong `QScrollArea`.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass

import numpy as np
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from models.aec_models import AECResult
from PyQt5.QtGui import QResizeEvent
from PyQt5.QtWidgets import QSizePolicy
from scipy import signal

SINGLE_COL_BREAKPOINT_PX = 560
GRID_2X2_MIN_HEIGHT = 340
STACK_4X1_MIN_HEIGHT = 920

RAW_TITLES: tuple[str, str, str, str] = (
    "1. Tín hiệu Loa tham chiếu x(n)",
    "2. So sánh Micro có vang d(n) vs Sau AEC e(n)",
    "3. Spectrogram TRƯỚC AEC (Còn tiếng vang)",
    "4. Spectrogram SAU AEC (Đã triệt vang)",
)


@dataclass(slots=True)
class _PlotCache:
    """Dữ liệu sóng âm và STFT đã tính sẵn để đổi bố cục 2×2 ↔ 4×1 tức thì khi resize."""

    t: np.ndarray
    x_far: np.ndarray
    d_mic: np.ndarray
    e_out: np.ndarray
    dtd_mask: np.ndarray
    f1_khz: np.ndarray
    t1: np.ndarray
    db_before: np.ndarray
    f2_khz: np.ndarray
    t2: np.ndarray
    db_after: np.ndarray
    vmin: float
    vmax: float


def _wrap_title_balanced(title: str, max_chars: int) -> str:
    """Ngắt dòng tiêu đề theo độ rộng cột sao cho cân đối và không vượt biên subplot."""
    limit = max(16, max_chars)
    if len(title) <= limit:
        return title
    # Nếu vừa trong 2 dòng, ưu tiên tách cân đối quanh điểm giữa để tránh dòng cuối cụt 1 từ
    if len(title) <= limit * 2 - 2:
        mid = len(title) // 2
        best_idx = -1
        best_dist = len(title)
        for idx, ch in enumerate(title):
            if ch == " ":
                left_len = idx
                right_len = len(title) - idx - 1
                if left_len <= limit and right_len <= limit:
                    dist = abs(idx - mid)
                    if dist < best_dist:
                        best_dist = dist
                        best_idx = idx
        if best_idx > 0:
            return f"{title[:best_idx]}\n{title[best_idx + 1:]}"
    return textwrap.fill(title, width=limit)


def _compute_typography(width_px: int, cols: int) -> tuple[float, float, float, float, int]:
    """Tính cỡ chữ (title, axis_label, tick, legend) và số ký tự tối đa mỗi dòng tiêu đề."""
    effective_w = max(320, width_px)
    axes_w = max(160.0, (effective_w - (135.0 if cols == 2 else 85.0)) / cols)

    if axes_w >= 420.0:
        title_fs, label_fs, tick_fs, legend_fs = 11.5, 10.0, 9.5, 9.0
    elif axes_w >= 310.0:
        title_fs, label_fs, tick_fs, legend_fs = 10.5, 9.5, 9.0, 8.5
    elif axes_w >= 230.0:
        title_fs, label_fs, tick_fs, legend_fs = 9.8, 9.0, 8.5, 8.0
    else:
        title_fs, label_fs, tick_fs, legend_fs = 9.2, 8.5, 8.0, 7.5

    # Ước lượng bề rộng trung bình 1 ký tự đậm tiếng Việt để tiêu đề không bao giờ tràn biên
    px_per_char = title_fs * 0.96
    max_chars = max(16, int((axes_w - 8.0) / px_per_char))
    return title_fs, label_fs, tick_fs, legend_fs, max_chars


class AECCanvas(FigureCanvas):
    """Canvas Matplotlib responsive hiển thị tín hiệu trước/sau AEC và STFT Spectrogram."""

    def __init__(self) -> None:
        self.fig = Figure(figsize=(9.5, 6.8), dpi=100, facecolor="#FFFFFF", layout="constrained")
        super().__init__(self.fig)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(320, GRID_2X2_MIN_HEIGHT)

        self._cols: int = 2
        self._cache: _PlotCache | None = None
        self._updating_layout: bool = False
        self._last_style_sig: tuple[int, float, int] | None = None

        self._rebuild_subplots(cols=2)
        self._configure_layout_pads(cols=2)

    @property
    def grid_columns(self) -> int:
        """Số cột hiện tại của lưới biểu đồ (`2` cho 2×2 hoặc `1` cho 4×1 xếp dọc)."""
        return self._cols

    def _configure_layout_pads(self, cols: int) -> None:
        engine = self.fig.get_layout_engine()
        if engine is not None and hasattr(engine, "set"):
            if cols == 2:
                engine.set(w_pad=0.08, h_pad=0.08, wspace=0.08, hspace=0.10)
            else:
                engine.set(w_pad=0.08, h_pad=0.10, wspace=0.04, hspace=0.12)

    def _rebuild_subplots(self, cols: int) -> None:
        self._cols = cols
        rows = 2 if cols == 2 else 4
        self.fig.clear()
        self.ax_far = self.fig.add_subplot(rows, cols, 1)
        self.ax_cmp = self.fig.add_subplot(rows, cols, 2)
        self.ax_spec_before = self.fig.add_subplot(rows, cols, 3)
        self.ax_spec_after = self.fig.add_subplot(rows, cols, 4)
        self._configure_layout_pads(cols)

    def _current_width_px(self) -> int:
        w = self.width()
        return w if w >= 200 else 840

    def _apply_typography(self) -> None:
        """Cập nhật cỡ chữ, định dạng trục và ngắt dòng tiêu đề theo độ rộng hiện tại."""
        width_px = self._current_width_px()
        title_fs, label_fs, tick_fs, legend_fs, max_chars = _compute_typography(
            width_px, self._cols
        )
        sig = (self._cols, title_fs, max_chars)
        self._last_style_sig = sig

        axes = (self.ax_far, self.ax_cmp, self.ax_spec_before, self.ax_spec_after)
        ylabels = (
            "Biên độ",
            "Biên độ" if self._cols == 1 else "",
            "Tần số (kHz)",
            "Tần số (kHz)",
        )
        for ax, raw_title, ylabel in zip(axes, RAW_TITLES, ylabels):
            ax.set_title(
                _wrap_title_balanced(raw_title, max_chars),
                fontsize=title_fs,
                fontweight="bold",
                pad=6,
            )
            ax.set_xlabel("Thời gian (s)", fontsize=label_fs)
            if ylabel:
                ax.set_ylabel(ylabel, fontsize=label_fs)
            ax.tick_params(axis="both", labelsize=tick_fs)
            ax.xaxis.set_major_locator(MaxNLocator(nbins=5))

        legend = self.ax_cmp.get_legend()
        if legend is not None:
            for text in legend.get_texts():
                text.set_fontsize(legend_fs)

    def _render_from_cache(self) -> None:
        """Vẽ lại cả 4 đồ thị từ dữ liệu đã tính sẵn trong `self._cache`."""
        for ax in (self.ax_far, self.ax_cmp, self.ax_spec_before, self.ax_spec_after):
            ax.clear()

        cache = self._cache
        if cache is None:
            self._apply_typography()
            self.draw_idle()
            return

        # 1. Tín hiệu loa tham chiếu x(n)
        self.ax_far.plot(cache.t, cache.x_far, color="#2563EB", linewidth=0.8)
        self.ax_far.grid(True, alpha=0.25)

        # 2. So sánh d(n) vs e(n) + vùng nói đè DTD
        self.ax_cmp.plot(
            cache.t, cache.d_mic, color="#EF4444", alpha=0.55, linewidth=0.8, label="Trước AEC d(n)"
        )
        self.ax_cmp.plot(
            cache.t, cache.e_out, color="#0D9488", alpha=0.92, linewidth=0.8, label="Sau AEC e(n)"
        )
        if np.any(cache.dtd_mask):
            y_lim = max(0.3, float(np.max(np.abs(cache.d_mic))) * 1.05)
            self.ax_cmp.fill_between(
                cache.t,
                -y_lim,
                y_lim,
                where=cache.dtd_mask.tolist(),
                color="#F59E0B",
                alpha=0.18,
                label="Nói đè (DTD)",
            )
        self.ax_cmp.legend(loc="upper right", fontsize=8.5, framealpha=0.85)
        self.ax_cmp.grid(True, alpha=0.25)

        # 3 & 4. Phổ STFT Spectrogram cùng thang màu dB để so sánh trực quan
        self.ax_spec_before.pcolormesh(
            cache.t1,
            cache.f1_khz,
            cache.db_before,
            shading="gouraud",
            cmap="magma",
            vmin=cache.vmin,
            vmax=cache.vmax,
        )
        self.ax_spec_after.pcolormesh(
            cache.t2,
            cache.f2_khz,
            cache.db_after,
            shading="gouraud",
            cmap="magma",
            vmin=cache.vmin,
            vmax=cache.vmax,
        )

        self._apply_typography()
        self.draw_idle()

    def _sync_responsive_layout(self, width_px: int) -> None:
        if self._updating_layout or width_px < 200:
            return
        self._updating_layout = True
        try:
            target_cols = 2 if width_px >= SINGLE_COL_BREAKPOINT_PX else 1
            title_fs, _l, _t, _leg, max_chars = _compute_typography(width_px, target_cols)
            sig = (target_cols, title_fs, max_chars)

            if target_cols != self._cols:
                self._rebuild_subplots(target_cols)
                self.setMinimumHeight(
                    GRID_2X2_MIN_HEIGHT if target_cols == 2 else STACK_4X1_MIN_HEIGHT
                )
                self._render_from_cache()
            elif sig != self._last_style_sig:
                self._apply_typography()
                self.draw_idle()
        finally:
            self._updating_layout = False

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._sync_responsive_layout(event.size().width())

    def plot_result(self, res: AECResult, sample_rate: int) -> None:
        """Tính dữ liệu phổ và vẽ lại toàn bộ 4 biểu đồ từ đối tượng kết quả `AECResult`."""
        n = len(res.d_mic)
        t = np.arange(n, dtype=np.float64) / sample_rate

        nperseg = min(512, max(64, n // 8))
        noverlap = nperseg // 2
        f1, t1, s_before = signal.spectrogram(
            res.d_mic, fs=sample_rate, nperseg=nperseg, noverlap=noverlap
        )
        f2, t2, s_after = signal.spectrogram(
            res.e_out, fs=sample_rate, nperseg=nperseg, noverlap=noverlap
        )

        db_before = 10.0 * np.log10(s_before + 1e-12)
        db_after = 10.0 * np.log10(s_after + 1e-12)
        vmax = float(np.max(db_before))
        vmin = max(vmax - 70.0, float(np.percentile(db_before, 5)))

        self._cache = _PlotCache(
            t=t,
            x_far=np.asarray(res.x_far, dtype=np.float64),
            d_mic=np.asarray(res.d_mic, dtype=np.float64),
            e_out=np.asarray(res.e_out, dtype=np.float64),
            dtd_mask=np.asarray(res.dtd_mask, dtype=bool),
            f1_khz=f1 / 1000.0,
            t1=t1,
            db_before=db_before,
            f2_khz=f2 / 1000.0,
            t2=t2,
            db_after=db_after,
            vmin=vmin,
            vmax=vmax,
        )

        target_cols = 2 if self._current_width_px() >= SINGLE_COL_BREAKPOINT_PX else 1
        if target_cols != self._cols:
            self._rebuild_subplots(target_cols)
            self.setMinimumHeight(
                GRID_2X2_MIN_HEIGHT if target_cols == 2 else STACK_4X1_MIN_HEIGHT
            )
        self._render_from_cache()
