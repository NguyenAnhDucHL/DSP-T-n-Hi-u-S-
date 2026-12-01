# GÓI LÕI TOÁN HỌC DSP & NEURAL TFLITE (`aec_dsp_core`) — QUY TẮC LẬP TRÌNH BẮT BUỘC (AGENTS.md)

Tài liệu này là **bộ quy tắc bắt buộc** dành cho mọi lập trình viên và AI Coding Agent khi chỉnh sửa thư mục `aec_dsp_core/`. Đây là thư viện lõi độc lập cung cấp toàn bộ thuật toán xử lý tín hiệu số (DSP) và hậu lọc học sâu (LiteRT/TFLite) cho cả `aec_dsp_backend` và `aec_desktop_app`.

---

## 1. Kiến Trúc Phân Tầng Một Chiều (One-Directional Domain Layering)

```text
aec_dsp_core/
├── constants.py                    # [TẦNG 0] Từ vựng hằng số, thông số STFT/ERB (0 phụ thuộc nội bộ)
├── base.py                         # [TẦNG 0] Lớp trừu tượng BaseAdaptiveFilter
├── models.py                       # [TẦNG 0] Dataclass thuần túy: AECConfig, AECResult
├── assets/neural_res_aec.tflite    # [TÀI NGUYÊN DUY NHẤT] Mô hình Neural RES 4D NHWC (Single Source of Truth)
├── processors/                     # [TẦNG 1] Tiền xử lý, Hậu lọc phi tuyến & Đo lường
│   ├── preprocessing.py            # ButterworthHighPass, DelayEstimator (FFT), GeigelDTD, align_reference
│   ├── wiener.py                   # WienerResidualSuppressor (STFT cổ điển)
│   ├── neural_res.py               # NeuralResidualEchoSuppressor (LiteRT / TFLite + Wiener fallback)
│   └── metrics.py                  # rms_db, compute_erle_db, compute_erle_curve_db
├── filters/                        # [TẦNG 1] Các bộ lọc thích nghi tuyến tính kế thừa BaseAdaptiveFilter
│   ├── nlms.py                     # NLMSFilter (miền thời gian + Geigel DTD)
│   └── pbfdaf.py                   # PBFDAFFilter (Overlap-Save FFT miền tần số phân khối)
├── services/                       # [TẦNG 2] Điều phối nghiệp vụ đầu-cuối
│   ├── aec_service.py              # AECService (xử lý theo lô)
│   ├── streaming_service.py        # StreamingPBFDAFAEC (xử lý thực thời từng khối 256 mẫu = 16 ms)
│   └── demo_service.py             # DemoGeneratorService (mô phỏng đáp ứng xung phòng RIR + nói đè)
└── tests/                          # test_dsp_core.py & test_packaging.py
```

### Quy tắc phụ thuộc CẤM VI PHẠM (được kiểm tra tự động bởi `tests/test_packaging.py`):
1. **0% phụ thuộc Web / GUI / I/O phần cứng:**
   - **CẤM TUYỆT ĐỐI** import `fastapi`, `starlette`, `pydantic`, `PyQt5`, `matplotlib`, `sounddevice`, `cv2`, `socket`, `aec_dsp_backend`, hay `aec_desktop_app` bên trong `aec_dsp_core/`.
   - Chỉ sử dụng `numpy`, `scipy`, thư viện chuẩn Python, và nạp động an toàn `ai_edge_litert` / `tensorflow`.
2. **Chiều phụ thuộc nội bộ một chiều:**
   - `constants.py`, `base.py`, `models.py`, `processors/`, `filters/` **CẤM** import ngược lên `aec_dsp_core.services`.
   - Chỉ `services/` và `__init__.py` được phép lắp ghép `filters/` + `processors/` + `models.py`.
3. **CẤM tạo lại file shim tương thích cũ ở thư mục gốc `aec_dsp_core/`:**
   - Không tạo lại các file phẳng cũ như `adaptive_filters.py`, `dsp_modules.py`, `aec_service.py`, `demo_service.py`, `realtime_aec_service.py` ngay tại gốc `aec_dsp_core/`. Mọi module mới phải đặt đúng vào `filters/`, `processors/`, hoặc `services/` và xuất công khai qua `aec_dsp_core/__init__.py`.

---

## 2. Hợp Đồng Toán Học & Mô Hình Học Sâu Bất Biến

1. **Cách thêm bộ lọc thích nghi mới (ví dụ RLS, APA, Kalman):**
   - Tạo file mới trong `filters/` kế thừa `BaseAdaptiveFilter` (`base.py`), cài đặt phương thức `run(x_ref, d_mic, dtd_mask=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]`.
   - Khai báo hằng số tên engine trong `constants.py` (`ENGINE_*`, `ENGINE_CHOICES`, `VALID_ENGINES`) và đăng ký trong `AECService.create_filter()` (`services/aec_service.py`).
2. **Ổn định số học bắt buộc:**
   - Luôn bảo vệ mẫu số chia bằng hằng số làm trơn (`eps >= 1e-8` hoặc `reg_floor` thích nghi trong `PBFDAFFilter`) để không bao giờ phát sinh `NaN` / `Inf` khi tín hiệu đầu vào toàn `0` hoặc bước học `step_size` lớn (`0.05 .. 0.80`).
   - Đầu ra `e_out` của mọi pipeline phải nằm trong biên an toàn hoặc kiểm soát tràn trước khi chuyển sang PCM16.
3. **Chuẩn bất biến của `NeuralResidualEchoSuppressor` (`processors/neural_res.py`):**
   - File trọng số duy nhất đặt tại `aec_dsp_core/assets/neural_res_aec.tflite`. **CẤM sửa tay file nhị phân `.tflite`** — chỉ sinh lại thông qua `python3 scripts/train_neural_res_tflite.py`.
   - Nếu sửa bất kỳ tham số nào trong `STFT_FRAME_SIZE = 512`, `STFT_HOP_SIZE = 256`, cửa sổ Hann tuần hoàn (`periodic`), `NEURAL_N_BANDS = 32` (`ERB_BAND_EDGES`), `NEURAL_N_FEATURES = 6`, `NEURAL_CONTEXT_FRAMES = 5` (input `[1, 5, 32, 6]` float32 -> output `[1, 1, 32, 1]` float32), **BẮT BUỘC** cập nhật đồng thời `scripts/train_neural_res_tflite.py` và huấn luyện lại mô hình.
   - Khi nạp runtime: thử `ai_edge_litert.interpreter.Interpreter` trước -> dự phòng `getattr(tf.lite, "Interpreter")` -> nếu máy thiếu cả hai thì fallback an toàn sang `WienerResidualSuppressor` và ghi nhãn trung thực `"Wiener STFT (Dự phòng)"` (tuyệt đối không giả nhãn Neural TFLite).
4. **An toàn luồng & Liên tục pha trên `StreamingPBFDAFAEC` (`services/streaming_service.py`):**
   - Bộ lọc thông cao Butterworth SOS bắt buộc lưu trạng thái `self._hp_zi_x`, `self._hp_zi_d` xuyên qua từng khối 256 mẫu (16 ms) để không gây tiếng nổ lụp bụp (click) ở biên khối.
   - Mọi thao tác đọc/cập nhật tham số nóng (`update_params`, `reset`, `process_block`) phải khóa bằng `self._lock`.

---

## 3. Quy Chuẩn Code & Cổng Kiểm Chứng Bắt Buộc (Verification Gate)

- Luôn khai báo `from __future__ import annotations` ở đầu mỗi file Python và ghi đầy đủ Type Hints (tương thích `pyrefly` với **0 lỗi**).
- Sắp xếp khối import chuẩn `ruff` (`select = ["E", "F", "I"]` trong `ruff.toml`: `import ...` đứng trước `from ... import ...`, hằng số `UPPER_CASE` đứng trước `CamelCase`, tiếp theo `snake_case`).
- **Trước khi commit bất kỳ thay đổi nào trong `aec_dsp_core/`, BẮT BUỘC chạy từ thư mục gốc monorepo:**

```bash
ruff check aec_dsp_core --config aec_dsp_core/ruff.toml
pyrefly check aec_dsp_core/
python3 -m pytest aec_dsp_core/tests/ -c aec_dsp_core/pytest.ini
```

Tất cả phải đạt **0 lỗi lint, 0 lỗi kiểu tĩnh và 100% bài test PASS**.
