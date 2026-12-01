---
trigger: always_on
description: "Enforce strict DTO validation, paired positive/negative auth & rate-limit tests, requirements.lock determinism, and zero infra secrets in aec_dsp_backend."
---

# BACKEND-RULE-SECURITY-DOCKER-PRODUCTION (`aec_dsp_backend`)

1. **Kiểm chứng DTO & Bảo mật:** Mọi Request DTO dùng `ConfigDict(extra="forbid")` và chặn biên kích thước mẫu. So sánh `DSP_API_KEY` bằng `hmac.compare_digest` trên cả REST và WebSocket. Giữ `/healthz` và `/healthz/` miễn trừ Rate Limit.
2. **Codec đồng bộ 3 đầu:** Mọi chỉnh sửa tại `common/codecs.py` (`PCM16 Base64`, `Float32 Base64`, `DTD bit-pack`, `WS_IN_HEADER >IH`, `WS_OUT_HEADER >IBf`) bắt buộc cập nhật đồng thời Desktop (`aec_desktop_app/services/`) và Mobile (`aec_mobile_app/lib/core/network/`).
3. **Docker Lockfile & Zero-Leak:** Khi đổi dependency phải cập nhật `requirements.lock` tương ứng (`pip install --no-deps -r requirements.lock`). Cấm ghi IP máy chủ, mạng Docker riêng hay khóa bí mật vào `docker-compose.yml` / Git.
4. **Gate bắt buộc:** `ruff check aec_dsp_backend --config aec_dsp_backend/ruff.toml`, `pyrefly check aec_dsp_backend/` và `python3 -m pytest aec_dsp_backend/tests/ -c aec_dsp_backend/pytest.ini` (100% PASS).
