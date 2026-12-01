"""Kiểm thử bố cục responsive PyQt5 (offscreen) trên cả 3 Tab ở nhiều kích thước cửa sổ."""

from __future__ import annotations

import os
import sys

_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_APP_DIR)
for _p in (_APP_DIR, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QScrollArea, QSplitter  # noqa: E402
from views.main_window import MainWindowView  # noqa: E402
from views.plot_canvas import SINGLE_COL_BREAKPOINT_PX, _wrap_title_balanced  # noqa: E402

from aec_dsp_core import AECConfig, AECService, DemoGeneratorService  # noqa: E402


def _pump(qapp: QApplication) -> None:
    for _ in range(4):
        qapp.processEvents()


def test_tab1_sidebar_scrollable_and_no_vertical_squashing_on_compact_window() -> None:
    """Tab 1 không ép bẹp chữ hay control ngay cả khi bung Live panel trên cửa sổ nhỏ (900x600)."""
    qapp = QApplication.instance() or QApplication(sys.argv)
    assert isinstance(qapp, QApplication)

    view = MainWindowView(default_server_url="http://127.0.0.1:8780")
    try:
        assert isinstance(view.sidebar_scroll, QScrollArea)
        assert view.sidebar_scroll.widgetResizable() is True
        assert isinstance(view.main_splitter, QSplitter)
        assert view.main_splitter.childrenCollapsible() is False

        # Ký tự '&' được escape đúng chuẩn Qt để không hiển thị gạch chân '_Biểu đồ'
        assert "&&" in view.tabs.tabText(0)
        assert "&&" in view.btn_live_rec.text()

        # Bung panel 'Thu & Khử vang Live' và ép kích thước cửa sổ xuống 900x600
        view.set_mode_panels(2)
        assert view.live_panel.isVisibleTo(view)
        view.resize(900, 600)
        view.show()
        _pump(qapp)

        # Mọi control trong sidebar vẫn giữ đủ chiều cao đọc được thay vì bị nén bẹp
        controls = (
            view.backend_mode_combo,
            view.server_url_edit,
            view.mode_combo,
            view.in_dev_combo,
            view.out_dev_combo,
            view.btn_live_rec,
            view.engine_combo,
            view.len_combo,
            view.chk_aec,
            view.postfilter_combo,
            view.btn_run,
        )
        for ctrl in controls:
            min_expected = max(16, ctrl.sizeHint().height() - 2)
            assert ctrl.height() >= min_expected, (
                f"Control {ctrl.__class__.__name__} bị ép chiều cao: "
                f"{ctrl.height()}px < {min_expected}px"
            )

        # Các nhãn tự xuống dòng trong QFormLayout vẫn giãn đủ chiều rộng (không bị co về 0px)
        view.lbl_backend.setText("Cloud DSP (test · http://dsp.example.com/aec-dsp)")
        view.lbl_postfilter.setText("Neural TFLite · LiteRT · 120.0 ms")
        _pump(qapp)
        for lbl in (view.lbl_backend, view.lbl_postfilter, view.lbl_server_status):
            assert lbl.width() >= 40 and lbl.height() >= 12

        # Thanh cuộn dọc xuất hiện khi nội dung vượt quá chiều cao khung 600px
        sidebar_widget = view.sidebar_scroll.widget()
        assert sidebar_widget is not None
        assert sidebar_widget.height() >= view.sidebar_scroll.viewport().height()
    finally:
        view.close()
        _pump(qapp)


def test_tab2_and_tab3_use_splitters_and_scroll_areas_on_resize() -> None:
    """Tab 2 (Gọi LAN) và Tab 3 (Live Streaming) đều dùng QSplitter + QScrollArea co giãn tốt."""
    qapp = QApplication.instance() or QApplication(sys.argv)
    assert isinstance(qapp, QApplication)

    view = MainWindowView(default_server_url="http://127.0.0.1:8780")
    try:
        view.resize(900, 600)
        view.show()

        # Tab 2: LanCallView
        view.tabs.setCurrentIndex(1)
        _pump(qapp)
        lan = view.lan_call_view
        assert isinstance(lan.sidebar_scroll, QScrollArea)
        assert isinstance(lan.main_splitter, QSplitter)
        assert lan.main_splitter.childrenCollapsible() is False
        for ctrl in (lan.btn_server, lan.btn_aec_toggle, lan.in_dev_combo, lan.len_combo):
            assert ctrl.height() >= max(16, ctrl.sizeHint().height() - 2)
        for lbl in (lan.lbl_lan_addr, lan.lbl_dtd_state, lan.lbl_peer_info, lan.lbl_packets):
            assert lbl.width() >= 40 and lbl.height() >= 12

        # Tab 3: LiveStreamView
        view.tabs.setCurrentIndex(2)
        _pump(qapp)
        live = view.live_stream_view
        assert isinstance(live.left_scroll, QScrollArea)
        assert isinstance(live.right_scroll, QScrollArea)
        assert isinstance(live.main_splitter, QSplitter)
        assert live.main_splitter.childrenCollapsible() is False
        for ctrl in (live.in_dev_combo, live.out_dev_combo, live.btn_start, live.btn_aec):
            assert ctrl.height() >= max(16, ctrl.sizeHint().height() - 2)
        for lbl in (live.lbl_endpoint, live.lbl_dtd, live.lbl_frames, live.lbl_origin):
            assert lbl.width() >= 40 and lbl.height() >= 12
    finally:
        view.close()
        _pump(qapp)


def test_plot_canvas_switches_2x2_and_4x1_and_wraps_titles_without_overflow() -> None:
    """Biểu đồ Matplotlib tự ngắt dòng tiêu đề ở kích thước trung bình và chuyển 4×1 khi thu hẹp."""
    wrapped = _wrap_title_balanced("2. So sánh Micro có vang d(n) vs Sau AEC e(n)", max_chars=26)
    assert "\n" in wrapped
    assert all(len(line) <= 26 for line in wrapped.splitlines())

    qapp = QApplication.instance() or QApplication(sys.argv)
    assert isinstance(qapp, QApplication)

    x_far, d_mic, _ = DemoGeneratorService().generate(sample_rate=16000, duration_s=1.0)
    res = AECService().process(
        x_far,
        d_mic,
        AECConfig(sample_rate=16000, engine="PBFDAF", postfilter_mode="wiener_stft"),
    )

    view = MainWindowView(default_server_url="http://127.0.0.1:8780")
    try:
        assert isinstance(view.plot_scroll, QScrollArea)
        view.display_result(res, 16000)

        # Cửa sổ nhỏ: vùng đồ thị < SINGLE_COL_BREAKPOINT_PX -> tự chuyển sang 4×1 xếp dọc
        view.resize(860, 620)
        view.show()
        _pump(qapp)
        assert view.canvas.width() < SINGLE_COL_BREAKPOINT_PX
        assert view.canvas.grid_columns == 1
        assert view.canvas.height() >= 900

        # Cửa sổ trung bình (~640px plot): giữ lưới 2×2 nhưng tiêu đề dài tự ngắt 2 dòng gọn gàng
        view.resize(1080, 740)
        _pump(qapp)
        assert view.canvas.width() >= SINGLE_COL_BREAKPOINT_PX
        assert view.canvas.grid_columns == 2
        assert "\n" in view.canvas.ax_cmp.get_title()
        assert "\n" in view.canvas.ax_spec_before.get_title()
        assert "\n" in view.canvas.ax_spec_after.get_title()
    finally:
        view.close()
        _pump(qapp)
