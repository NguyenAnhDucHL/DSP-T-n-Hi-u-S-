---
trigger: always_on
description: "Enforce one-directional domain layering, zero UI/Web imports, and no legacy root shims in aec_dsp_core."
---

# CORE-RULE-DOMAIN-LAYERING (`aec_dsp_core`)

1. **Tầng cô lập thuần toán học:** `aec_dsp_core/` tuyệt đối không được import `fastapi`, `pydantic`, `PyQt5`, `sounddevice`, `socket`, `aec_dsp_backend` hay `aec_desktop_app`.
2. **Chiều phụ thuộc nội bộ 1 chiều:** `constants.py`, `base.py`, `models.py`, `processors/`, `filters/` không được import ngược từ `aec_dsp_core.services`.
3. **Không tái tạo file shim cũ:** Cấm tạo lại các file phẳng ở gốc `aec_dsp_core/*.py` ngoài `__init__.py`, `base.py`, `constants.py`, `models.py`. Đặt bộ lọc mới vào `filters/`, tiền/hậu xử lý vào `processors/`, dịch vụ điều phối vào `services/`.
4. **Chuẩn kiểm tra bắt buộc:** Chạy `ruff check aec_dsp_core --config aec_dsp_core/ruff.toml`, `pyrefly check aec_dsp_core/` và `python3 -m pytest aec_dsp_core/tests/ -c aec_dsp_core/pytest.ini` (100% PASS).
