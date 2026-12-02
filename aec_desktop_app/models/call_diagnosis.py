"""Tầng Model — Chẩn đoán trạng thái AEC trong cuộc gọi từ chỉ số đo thật (không phụ thuộc PyQt5).

Trả lời câu hỏi "AEC có đang chạy không, và vì sao ERLE đang là con số này?" bằng câu chữ
cho người dùng. Các ngưỡng dựa trên mức RMS (dBFS) của khối 16 ms mà driver âm thanh đo được.
"""

from __future__ import annotations

from models.lan_call_models import LanCallMetrics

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
    if metrics.local_erle_db >= ERLE_WORKING_DB:
        return DIAG_OK, (
            f"AEC đang khử: tiếng vọng giảm {metrics.local_erle_db:.1f} dB trước khi gửi đi."
        )
    return DIAG_INFO, (
        f"AEC đang học đặc tính phòng (ERLE {metrics.local_erle_db:+.1f} dB), thường mất 1–2 giây."
    )
