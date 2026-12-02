"""Khung lưới video nhiều người dùng cho phòng họp Cloud / LAN (`views/remote_video_grid.py`).

- Khi phòng có 0 hoặc 1 đối phương: hiển thị `single_label` toàn khung (giữ nguyên trải nghiệm 1–1).
- Khi phòng có từ 2 đối phương trở lên (tổng 3+ máy trong phòng): tự chuyển sang lưới nhiều ô
  (2 cột cho 2–4 đối phương, 3 cột cho 5–7 đối phương) kèm tên thiết bị và trạng thái camera/AEC.
"""

from __future__ import annotations

import math

from models.lan_call_models import RemotePeerInfo
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QSizePolicy,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)


class _PeerVideoTile(QFrame):
    """Một ô video đại diện cho 1 thành viên từ xa trong phòng họp nhiều người."""

    def __init__(self, peer: RemotePeerInfo) -> None:
        super().__init__()
        self.peer_id = peer.peer_id
        self._video_enabled = peer.video_enabled
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(
            "QFrame { background: #0F172A; border: 1px solid #334155; border-radius: 8px; }"
        )
        self.setMinimumSize(160, 120)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.video_lbl = QLabel("Đang chờ video...")
        self.video_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_lbl.setWordWrap(True)
        self.video_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.video_lbl.setStyleSheet(
            "background: #020617; color: #CBD5E1; font-size: 13px; border-radius: 6px; border: none;"
        )
        layout.addWidget(self.video_lbl, stretch=1)

        self.badge_lbl = QLabel()
        self.badge_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.badge_lbl.setStyleSheet(
            "background: #1E293B; color: #F8FAFC; font-size: 12px; font-weight: 700;"
            "padding: 3px 8px; border-radius: 4px; border: none;"
        )
        layout.addWidget(self.badge_lbl)
        self.update_peer_info(peer)

    def update_peer_info(self, peer: RemotePeerInfo) -> None:
        was_enabled = self._video_enabled
        self._video_enabled = peer.video_enabled
        aec_tag = "AEC BẬT" if peer.aec_enabled else "AEC TẮT"
        cam_tag = "" if peer.video_enabled else " · Cam TẮT"
        self.badge_lbl.setText(f"{peer.display_name} · {aec_tag}{cam_tag}")
        if not peer.video_enabled:
            self.video_lbl.setPixmap(QPixmap())
            self.video_lbl.setText(f"{peer.display_name}\nCamera đang TẮT")
        elif not was_enabled and (
            self.video_lbl.pixmap() is None or self.video_lbl.pixmap().isNull()
        ):
            self.video_lbl.setText("Đang chờ video...")

    def set_frame(self, jpeg_bytes: bytes) -> None:
        if not jpeg_bytes:
            self.video_lbl.setPixmap(QPixmap())
            if not self._video_enabled:
                self.video_lbl.setText("Camera đang TẮT")
            return
        if not self._video_enabled:
            return
        pix = QPixmap()
        if pix.loadFromData(jpeg_bytes, "JPG"):
            scaled = pix.scaled(
                self.video_lbl.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            self.video_lbl.setPixmap(scaled)


class RemoteVideoGridWidget(QWidget):
    """Widget chuyển đổi mượt giữa chế độ 1–1 (`single_label`) và lưới đa người (`grid`)."""

    def __init__(self, initial_text: str) -> None:
        super().__init__()
        self._stack = QStackedLayout(self)
        self._stack.setContentsMargins(0, 0, 0, 0)

        self.single_label = QLabel(initial_text)
        self.single_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.single_label.setWordWrap(True)
        self.single_label.setMinimumSize(320, 240)
        self.single_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
        )
        self.single_label.setStyleSheet(
            "background: #0F172A; color: #CBD5E1; font-size: 15px; border-radius: 8px; padding: 16px;"
        )
        self._stack.addWidget(self.single_label)

        self._grid_container = QWidget()
        self._grid_container.setStyleSheet("background: #0F172A; border-radius: 8px;")
        self._grid_layout = QGridLayout(self._grid_container)
        self._grid_layout.setContentsMargins(6, 6, 6, 6)
        self._grid_layout.setSpacing(6)
        self._stack.addWidget(self._grid_container)

        self._tiles: dict[str, _PeerVideoTile] = {}
        self._last_frames: dict[str, bytes] = {}
        self._stack.setCurrentWidget(self.single_label)

    @property
    def is_grid_mode(self) -> bool:
        return self._stack.currentWidget() is self._grid_container

    @property
    def tile_count(self) -> int:
        return len(self._tiles)

    def _dispose_tile(self, tile: _PeerVideoTile) -> None:
        self._grid_layout.removeWidget(tile)
        tile.hide()
        tile.setParent(None)
        tile.deleteLater()

    def clear_all_peers(self) -> None:
        self._last_frames.clear()
        for tile in self._tiles.values():
            self._dispose_tile(tile)
        self._tiles.clear()
        self._stack.setCurrentWidget(self.single_label)

    def sync_peers(self, peers: tuple[RemotePeerInfo, ...]) -> None:
        active_ids = [p.peer_id for p in peers]
        active_set = set(active_ids)

        for stale_id in [pid for pid in self._last_frames if pid not in active_set]:
            self._last_frames.pop(stale_id, None)

        if len(peers) < 2:
            if self._tiles:
                for tile in self._tiles.values():
                    self._dispose_tile(tile)
                self._tiles.clear()
            self._stack.setCurrentWidget(self.single_label)
            return

        need_relayout = list(self._tiles.keys()) != active_ids
        for stale_id in [pid for pid in self._tiles if pid not in active_set]:
            tile = self._tiles.pop(stale_id)
            self._dispose_tile(tile)

        for peer in peers:
            existing = self._tiles.get(peer.peer_id)
            if existing is None:
                tile = _PeerVideoTile(peer)
                self._tiles[peer.peer_id] = tile
                cached = self._last_frames.get(peer.peer_id)
                if cached and peer.video_enabled:
                    tile.set_frame(cached)
            else:
                existing.update_peer_info(peer)

        if need_relayout:
            while self._grid_layout.count():
                self._grid_layout.takeAt(0)
            cols = 2 if len(peers) <= 4 else min(3, math.ceil(math.sqrt(len(peers))))
            for idx, peer in enumerate(peers):
                row, col = divmod(idx, cols)
                self._grid_layout.addWidget(self._tiles[peer.peer_id], row, col)
                self._grid_layout.setRowStretch(row, 1)
                self._grid_layout.setColumnStretch(col, 1)

        self._stack.setCurrentWidget(self._grid_container)

    def update_peer_frame(self, peer_id: str, jpeg_bytes: bytes) -> None:
        if jpeg_bytes:
            self._last_frames[peer_id] = jpeg_bytes
        else:
            self._last_frames.pop(peer_id, None)
        tile = self._tiles.get(peer_id)
        if tile is not None:
            tile.set_frame(jpeg_bytes)
