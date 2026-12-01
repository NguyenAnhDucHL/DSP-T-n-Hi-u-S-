# `aec_dsp_core` — Thư Viện Lõi DSP Khử Tiếng Vang (Chuẩn Kiến Trúc `django-crm`)

Gói lõi thuật toán **Neural-Hybrid AEC** thuần Python (`0% PyQt5`, `0% FastAPI`), được tổ chức theo kiến trúc phân tầng một chiều học từ `django-crm`:

```text
aec_dsp_core/
├── pyproject.toml         # Cấu hình đóng gói hatchling
├── ruff.toml              # Chuẩn định dạng & lint (E, F, I, indent 4)
├── pytest.ini             # Cấu hình pytest (--strict-markers)
├── constants.py           # Từ vựng miền DSP, tham số STFT & 32 dải ERB
├── base.py                # Lớp trừu tượng gốc BaseAdaptiveFilter
├── models.py              # Dataclass AECConfig, AECResult
├── processors/            # Tiền xử lý, Hậu lọc (Wiener, Neural RES) & Đo lường ERLE
│   ├── preprocessing.py
│   ├── wiener.py
│   ├── neural_res.py
│   └── metrics.py
├── filters/               # Bộ lọc thích nghi tuyến tính kế thừa BaseAdaptiveFilter
│   ├── nlms.py
│   └── pbfdaf.py
├── services/              # Tầng điều phối nghiệp vụ
│   ├── aec_service.py
│   ├── demo_service.py
│   └── streaming_service.py
├── assets/
│   └── neural_res_aec.tflite
└── tests/
    ├── test_packaging.py  # Chặn lệch cấu hình đóng gói & kiểm tra chiều phụ thuộc 1 chiều
    └── test_dsp_core.py   # Kiểm thử NLMS, PBFDAF, Neural RES, Wiener & Streaming
```
