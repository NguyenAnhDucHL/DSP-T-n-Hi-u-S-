"""Hiển thị AEC của người bên kia (1–1 và nhiều người), kể cả 2 Desktop gọi Cloud khác mạng."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.call_diagnosis import DIAG_INFO, DIAG_OK, DIAG_WARN, describe_peer_aec  # noqa: E402
from models.lan_call_models import LanCallMetrics, RemotePeerInfo  # noqa: E402

from tests.test_call_rejoin import _desktop, _pump_until, backend  # noqa: E402, F401


def _call(*peers: RemotePeerInfo) -> LanCallMetrics:
    return LanCallMetrics(server_running=True, connected=True, remote_peers=peers)


def test_one_peer_shows_who_hears_the_echo() -> None:
    desk_off = RemotePeerInfo("p1", role="desktop", platform="Desktop Python (PBFDAF)",
                              aec_enabled=False, aec_known=True)
    level, text = describe_peer_aec(_call(desk_off))
    assert level == DIAG_WARN
    assert "Desktop bên kia" in text and "TẮT" in text and "Bạn sẽ nghe" in text

    phone_on = RemotePeerInfo("p2", role="mobile", platform="iPhone 15", aec_enabled=True,
                              aec_known=True)
    assert describe_peer_aec(_call(phone_on)) == (
        DIAG_OK, "AEC của iPhone 15: BẬT. Bạn không bị nghe giọng mình vọng lại."
    )


def test_unknown_peer_aec_is_not_shown_as_off() -> None:
    fresh = RemotePeerInfo("p1", role="desktop")  # chưa nhận telemetry
    level, text = describe_peer_aec(_call(fresh))
    assert level == DIAG_INFO and "đang chờ" in text and "TẮT" not in text


def test_many_peers_lists_who_turned_aec_off() -> None:
    peers = (
        RemotePeerInfo("a", platform="Android A", aec_enabled=True, aec_known=True),
        RemotePeerInfo("b", platform="iPhone B", aec_enabled=False, aec_known=True),
        RemotePeerInfo("c", platform="Desktop C", aec_enabled=True, aec_known=True),
    )
    level, text = describe_peer_aec(_call(*peers))
    assert level == DIAG_WARN and "1/3" in text and "iPhone B" in text
    all_on = tuple(RemotePeerInfo(p.peer_id, platform=p.platform, aec_enabled=True,
                                  aec_known=True) for p in peers)
    assert describe_peer_aec(_call(*all_on))[0] == DIAG_OK


@pytest.mark.parametrize("a_on, b_on", [(False, True), (True, False), (False, False)])
def test_two_desktops_over_cloud_see_each_other_aec(
    backend: tuple[str, object], a_on: bool, b_on: bool  # noqa: F811
) -> None:
    base_url, _ = backend
    va, sa, ca, *_ = _desktop(base_url, "PEERAEC")
    vb, sb, cb, *_ = _desktop(base_url, "PEERAEC")
    for s in (sa, sb):
        s._cloud_transport._liveness_timeout_s = 10.0
    try:
        ca.handle_toggle_server()
        assert _pump_until(lambda: sa.get_metrics().server_running, 5)
        cb.handle_join_cloud_room()
        assert _pump_until(lambda: sa.get_metrics().connected and sb.get_metrics().connected, 6)
        if not a_on:
            va.btn_aec_toggle.click()
        if not b_on:
            vb.btn_aec_toggle.click()

        def settled() -> bool:
            ma, mb = sa.get_metrics(), sb.get_metrics()
            return (ma.peer_aec_known and mb.peer_aec_known
                    and ma.peer_aec_enabled == b_on and mb.peer_aec_enabled == a_on)

        assert _pump_until(settled, 5)
        for view, service, peer_on in ((va, sa, b_on), (vb, sb, a_on)):
            view.update_metrics(service.get_metrics())
            text = view.lbl_peer_aec.text()
            assert "Desktop bên kia" in text
            assert ("BẬT" if peer_on else "TẮT") in text
            assert "AEC bên kia: " + ("BẬT" if peer_on else "TẮT") in view.lbl_peer_info.text()
    finally:
        for c, s in ((cb, sb), (ca, sa)):
            if s.get_metrics().server_running:
                c.handle_toggle_server()
        _pump_until(lambda: False, 0.3)
