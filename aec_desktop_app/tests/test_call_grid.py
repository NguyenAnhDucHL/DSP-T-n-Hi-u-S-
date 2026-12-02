"""Kiểm thử lưới video phòng họp tối đa 8 người (ô 'Bạn' + 7 thiết bị khác)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.lan_call_models import CLOUD_ROOM_CAPACITY, LanCallMetrics, RemotePeerInfo  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    return app


def _peers(n: int) -> tuple[RemotePeerInfo, ...]:
    return tuple(
        RemotePeerInfo(peer_id=f"p{i}", platform=f"Android #{i}", aec_enabled=bool(i % 2))
        for i in range(1, n + 1)
    )


@pytest.mark.parametrize(("total", "cols"), [(3, 2), (4, 2), (5, 3), (6, 3), (7, 4), (8, 4)])
def test_columns_follow_total_people(total: int, cols: int) -> None:
    from views.remote_video_grid import RemoteVideoGridWidget

    assert RemoteVideoGridWidget.columns_for(total) == cols


def test_full_room_shows_self_tile_and_seven_peers_in_4x2(qapp: QApplication) -> None:
    from views.lan_call_view import LanCallView

    assert CLOUD_ROOM_CAPACITY == 8
    view = LanCallView()
    view.transport_mode_combo.setCurrentIndex(1)
    view.room_id_edit.setText("NHOM8")
    view.set_server_running(True)
    view.update_metrics(
        LanCallMetrics(server_running=True, connected=True, peer_count=7, remote_peers=_peers(7))
    )
    grid = view.remote_video_grid
    assert grid.is_grid_mode is True
    assert grid.tile_count == 7  # chỉ đếm thiết bị khác, ô "Bạn" thêm riêng
    layout = grid._grid_layout
    assert layout.count() == 8
    positions = {layout.getItemPosition(i)[:2] for i in range(layout.count())}
    assert positions == {(r, c) for r in range(2) for c in range(4)}
    first = layout.itemAt(0).widget()
    assert first is not None and "Bạn (Desktop)" in first.badge_lbl.text()
    banner = view.lbl_call_banner.text()
    assert "Phòng #NHOM8" in banner and "8 thiết bị (tối đa 8)" in banner
    assert "()" not in banner

    # Một người rời phòng: còn 7 người, vẫn 4 cột; còn 1 người khác thì về chế độ 1–1
    view.update_metrics(
        LanCallMetrics(server_running=True, connected=True, peer_count=6, remote_peers=_peers(6))
    )
    assert grid.tile_count == 6 and layout.count() == 7
    view.update_metrics(
        LanCallMetrics(server_running=True, connected=True, peer_count=1, remote_peers=_peers(1))
    )
    assert grid.is_grid_mode is False and layout.count() == 0
    view.close()
