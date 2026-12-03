"""Tầng Model — Chẩn đoán trạng thái AEC trong cuộc gọi từ chỉ số đo thật (không phụ thuộc PyQt5).

Trả lời câu hỏi "AEC có đang chạy không, và vì sao ERLE đang là con số này?" bằng câu chữ
cho người dùng. Các ngưỡng dựa trên mức RMS (dBFS) của khối 16 ms mà driver âm thanh đo được.
"""

from __future__ import annotations

from models.lan_call_models import LanCallMetrics, RemotePeerInfo

DIAG_OK = "ok"
DIAG_INFO = "info"
DIAG_WARN = "warn"
DIAG_FAIL = "fail"

FAR_SILENT_DB = -50.0  # Không có tiếng người khác phát ra loa
MIC_SILENT_DB = -55.0  # Micro gần như không thu được gì
ERLE_WORKING_DB = 6.0  # Từ mức này coi là AEC đang khử rõ rệt

AEC_BUTTON_TOOLTIP = (
    "AEC BẬT: tiếng người khác phát ra loa rồi lọt vào micro sẽ được trừ đi trước khi gửi,\n"
    "nên họ không nghe thấy giọng mình vọng lại. ERLE (dB) cho biết tiếng vọng giảm bao nhiêu.\n\n"
    "AEC TẮT: tín hiệu micro được gửi nguyên, người khác sẽ nghe lại giọng mình sau khoảng\n"
    "0,1–0,3 giây khi máy tính bật loa ngoài. Dùng để so sánh trước/sau khi demo."
)


def diagnose_call_aec(metrics: LanCallMetrics) -> tuple[str, str]:
    """Trả về `(mức, câu giải thích)` cho dòng chẩn đoán AEC ở Tab 2."""
    if metrics.audio_error:
        return DIAG_FAIL, (
            f"Không mở được micro/loa: {metrics.audio_error}. AEC không có tín hiệu để xử lý — "
            "cắm micro + loa rồi kiểm tra ở tab 4, sau đó mở lại phòng."
        )
    if not metrics.server_running:
        return DIAG_INFO, "Chưa vào phòng. AEC sẽ chạy khi cuộc gọi bắt đầu."
    if not metrics.connected:
        return DIAG_INFO, (
            "Đang chờ người khác vào phòng. AEC chỉ có việc khi có tiếng của họ phát ra loa."
        )
    if not metrics.local_aec_enabled:
        return DIAG_WARN, (
            "AEC đang TẮT: tiếng người khác phát ra loa lọt vào micro và được gửi nguyên lại, "
            "nên họ nghe thấy giọng mình vọng về."
        )
    if metrics.far_rms_db < FAR_SILENT_DB:
        return DIAG_INFO, (
            "AEC đang BẬT, chờ tiếng: chưa ai nói từ phía bên kia nên chưa có tiếng vọng để khử "
            "(ERLE 0 dB lúc này là bình thường)."
        )
    if metrics.mic_rms_db < MIC_SILENT_DB:
        return DIAG_WARN, (
            "Có tiếng phát ra loa nhưng micro gần như không thu được: đang đeo tai nghe hoặc micro "
            "bị tắt? Không có tiếng vọng thì AEC không có gì để khử."
        )
    if metrics.dtd_active:
        return DIAG_INFO, "Hai bên đang cùng nói: AEC tạm dừng học để giữ nguyên giọng của bạn."
    # Không ghi số ERLE vào câu: số đổi mỗi 0,25 s làm chữ nhảy liên tục (ERLE đã hiện ở mục 3).
    if metrics.local_erle_db >= ERLE_WORKING_DB:
        return DIAG_OK, (
            "AEC đang khử tiếng vọng trước khi gửi đi (mức giảm xem ở ERLE Desktop, mục 3)."
        )
    return DIAG_INFO, "AEC đang học đặc tính phòng, thường mất 1–2 giây."


def _is_hard_state(metrics: LanCallMetrics) -> bool:
    """Trạng thái do người dùng / kết nối quyết định: phải hiện ngay, không chờ."""
    return (
        bool(metrics.audio_error)
        or not metrics.server_running
        or not metrics.connected
        or not metrics.local_aec_enabled
    )


DIAG_HOLD_S = 1.5  # Trạng thái phụ thuộc tiếng nói phải giữ nguyên chừng này mới được hiện


class CallDiagnosisStabilizer:
    """Giữ dòng chẩn đoán AEC đứng yên để người dùng đọc được.

    Chỉ số được cập nhật mỗi 0,25 s từ một khối âm 16 ms, nên giữa các âm tiết mức loa / micro
    vượt ngưỡng liên tục và câu chẩn đoán đổi qua lại 1–3 dòng (làm nhảy cả giao diện bên dưới).
    - Trạng thái "cứng" (lỗi thiết bị, chưa vào phòng, chờ người, AEC TẮT): hiện ngay lập tức.
    - Trạng thái theo tiếng nói (chờ tiếng, nói đè, đang học, đang khử...): chỉ thay khi câu mới
      giữ nguyên liên tục ít nhất `hold_s` giây.
    """

    def __init__(self, hold_s: float = DIAG_HOLD_S) -> None:
        self._hold_s = hold_s
        self._shown: tuple[str, str] | None = None
        self._shown_is_hard = True
        self._pending: tuple[str, str] | None = None
        self._pending_since = 0.0

    def update(self, metrics: LanCallMetrics, now: float) -> tuple[str, str]:
        candidate = diagnose_call_aec(metrics)
        is_hard = _is_hard_state(metrics)
        if self._shown is None or is_hard or self._shown_is_hard or candidate == self._shown:
            self._shown, self._shown_is_hard, self._pending = candidate, is_hard, None
            return candidate
        if candidate != self._pending:
            self._pending, self._pending_since = candidate, now
        elif now - self._pending_since >= self._hold_s:
            self._shown, self._shown_is_hard, self._pending = candidate, False, None
        return self._shown


def _is_desktop_peer(peer: RemotePeerInfo) -> bool:
    return peer.role == "desktop" or peer.platform.lower().startswith("desktop")


def _peer_short_name(peer: RemotePeerInfo, *, only_peer: bool) -> str:
    if only_peer:
        return "Desktop bên kia" if _is_desktop_peer(peer) else (peer.platform or "Điện thoại bên kia")
    return peer.display_name


def describe_peer_aec(metrics: LanCallMetrics) -> tuple[str, str]:
    """AEC của (các) thiết bị KHÁC và hệ quả với chính người đang ngồi ở máy này.

    Máy bên kia TẮT AEC thì chính mình (không phải họ) nghe giọng mình vọng lại từ máy đó.
    """
    peers = metrics.remote_peers
    if not metrics.connected or not peers:
        return DIAG_INFO, "AEC bên kia: chưa có ai trong cuộc gọi."
    if len(peers) == 1:
        peer = peers[0]
        name = _peer_short_name(peer, only_peer=True)
        if not peer.aec_known:
            return DIAG_INFO, f"AEC của {name}: đang chờ thông tin..."
        if peer.aec_enabled:
            return DIAG_OK, f"AEC của {name}: BẬT. Bạn không bị nghe giọng mình vọng lại."
        return DIAG_WARN, (
            f"AEC của {name}: TẮT. Bạn sẽ nghe giọng mình vọng lại từ máy đó."
        )
    off = [p.display_name for p in peers if p.aec_known and not p.aec_enabled]
    waiting = sum(1 for p in peers if not p.aec_known)
    if off:
        return DIAG_WARN, (
            f"{len(off)}/{len(peers)} thiết bị khác đang TẮT AEC ({', '.join(off)}). "
            "Bạn sẽ nghe giọng mình vọng lại từ các máy đó."
        )
    if waiting:
        return DIAG_INFO, f"AEC bên kia: đang chờ thông tin từ {waiting} thiết bị..."
    return DIAG_OK, f"Cả {len(peers)} thiết bị khác đều BẬT AEC. Bạn không bị nghe vọng."
