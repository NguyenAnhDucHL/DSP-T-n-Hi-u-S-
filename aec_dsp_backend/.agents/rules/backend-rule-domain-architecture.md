---
trigger: always_on
description: "Enforce domain-driven structure (config, common, discovery, studio, streaming), one-directional common/ imports, and non-blocking async views in aec_dsp_backend."
---

# BACKEND-RULE-DOMAIN-ARCHITECTURE (`aec_dsp_backend`)

1. **Tách miền chuẩn (`config`, `common`, `discovery`, `studio`, `streaming`):** Mỗi miền nghiệp vụ mới phải tách rõ `serializers.py`, `services.py`, `views.py`, `urls.py` và đăng ký tại `config/urls.py`. Cấm tạo lại file shim phẳng ở gốc `aec_dsp_backend/`.
2. **Chiều phụ thuộc nghiêm ngặt:** `common/` là tầng thấp nhất, cấm import ngược lên `config/`, `discovery/`, `studio/`, `streaming/`. Cấm import `PyQt5` hoặc `aec_desktop_app` ở bất kỳ đâu trong backend.
3. **Không chặn Event Loop & Cô lập phiên:** Tác vụ DSP nặng trong `studio/views.py` phải gọi qua `await asyncio.to_thread(...)` kết hợp `LifoQueue[AECService]` worker pool. Mỗi kết nối WebSocket tại `streaming/` phải có `StreamingSessionAdapter` riêng biệt.
