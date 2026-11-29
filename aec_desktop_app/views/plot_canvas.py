"""Tầng View — Thành phần vẽ 4 đồ thị dạng sóng và STFT Spectrogram bằng Matplotlib."""

from __future__ import annotations

import numpy as np
from scipy import signal
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from models.aec_models import AECResult


class AECCanvas(FigureCanvas):
    """Canvas Matplotlib hiển thị trực quan tín hiệu trước/sau AEC và ảnh phổ Spectrogram."""

    def __init__(self) -> None:
        self.fig = Figure(figsize=(9.5, 6.8), dpi=100, facecolor="#F8FAFC")
        super().__init__(self.fig)
        self.ax_far = self.fig.add_subplot(2, 2, 1)
        self.ax_cmp = self.fig.add_subplot(2, 2, 2)
        self.ax_spec_before = self.fig.add_subplot(2, 2, 3)
        self.ax_spec_after = self.fig.add_subplot(2, 2, 4)
        self.fig.subplots_adjust(
            left=0.07, right=0.97, top=0.93, bottom=0.09, wspace=0.22, hspace=0.34
        )

    def plot_result(self, res: AECResult, sample_rate: int) -> None:
        """Vẽ lại toàn bộ 4 biểu đồ từ đối tượng kết quả `AECResult`."""
        for ax in (self.ax_far, self.ax_cmp, self.ax_spec_before, self.ax_spec_after):
            ax.clear()

        n = len(res.d_mic)
        t = np.arange(n, dtype=np.float64) / sample_rate

        # 1. Tín hiệu loa tham chiếu x(n)
        self.ax_far.plot(t, res.x_far, color="#2563EB", linewidth=0.8)
        self.ax_far.set_title("1. Tín hiệu Loa tham chiếu x(n)", fontsize=10.5, fontweight="bold")
        self.ax_far.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_far.set_ylabel("Biên độ", fontsize=9)
        self.ax_far.grid(True, alpha=0.25)

        # 2. So sánh d(n) vs e(n) + vùng nói đè DTD
        self.ax_cmp.plot(
            t, res.d_mic, color="#EF4444", alpha=0.55, linewidth=0.8, label="Trước AEC d(n)"
        )
        self.ax_cmp.plot(
            t, res.e_out, color="#0D9488", alpha=0.92, linewidth=0.8, label="Sau AEC e(n)"
        )
        if np.any(res.dtd_mask):
            y_lim = max(0.3, float(np.max(np.abs(res.d_mic))) * 1.05)
            self.ax_cmp.fill_between(
                t,
                -y_lim,
                y_lim,
                where=res.dtd_mask.tolist(),
                color="#F59E0B",
                alpha=0.18,
                label="Nói đè (DTD)",
            )
        self.ax_cmp.set_title(
            "2. So sánh Micro có vang d(n) vs Sau AEC e(n)", fontsize=10.5, fontweight="bold"
        )
        self.ax_cmp.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_cmp.legend(loc="upper right", fontsize=8)
        self.ax_cmp.grid(True, alpha=0.25)

        # 3 & 4. Phổ STFT Spectrogram cùng thang màu dB để so sánh trực quan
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

        self.ax_spec_before.pcolormesh(
            t1, f1 / 1000.0, db_before, shading="gouraud", cmap="magma", vmin=vmin, vmax=vmax
        )
        self.ax_spec_before.set_title(
            "3. Spectrogram TRƯỚC AEC (Còn tiếng vang)", fontsize=10.5, fontweight="bold"
        )
        self.ax_spec_before.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_spec_before.set_ylabel("Tần số (kHz)", fontsize=9)

        self.ax_spec_after.pcolormesh(
            t2, f2 / 1000.0, db_after, shading="gouraud", cmap="magma", vmin=vmin, vmax=vmax
        )
        self.ax_spec_after.set_title(
            "4. Spectrogram SAU AEC (Đã triệt vang)", fontsize=10.5, fontweight="bold"
        )
        self.ax_spec_after.set_xlabel("Thời gian (s)", fontsize=9)
        self.ax_spec_after.set_ylabel("Tần số (kHz)", fontsize=9)

        self.draw_idle()
