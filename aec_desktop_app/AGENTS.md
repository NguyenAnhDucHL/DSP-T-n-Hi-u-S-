# AEC DESKTOP STUDIO (PYTHON PyQt5) — AI CODING AGENT CONSTITUTION (AGENTS.md)

Tài liệu này là **Hiến pháp lập trình bắt buộc** dành cho mọi AI Coding Agent (Antigravity, Codex, Claude Code, Cursor) khi phát triển ứng dụng **AEC Desktop Studio (`aec_desktop_app` — Python PyQt5 · Kiến trúc 4 tầng MVC · Neural-Hybrid AEC · DGT501)**.
Kỷ luật kỹ thuật, ma trận quản trị và cổng kiểm chứng được kế thừa theo chuẩn **Verification-First** của `SourceCodeLeos`.

---

## I. Nguyên Tắc Cốt Lõi (Core Principles)

1. **Strict 4-Layer Separation:** Tách bạch tuyệt đối 4 tầng từ trên xuống (`views/` $\rightarrow$ `controllers/` $\rightarrow$ `services/` $\rightarrow$ `models/`). Không bao giờ trộn code giao diện PyQt5 vào thuật toán DSP hay trộn công thức NumPy/SciPy vào tầng View.
2. **Cross-Platform Parity với Mobile Flutter:** Thuật toán DSP, đặc trưng mô hình TFLite và giao thức gọi LAN phải đồng bộ 100% với `../aec_mobile_app`.
3. **Zero-Hallucination & Evidence-Based:** Mọi số liệu ERLE (dB), độ trễ (mẫu/ms), tỷ lệ nói đè DTD (%) và nhãn backend hậu lọc phải tính từ dữ liệu thật; không mock/hardcode chỉ số.
4. **Backward Compatibility:** Giữ tương thích ngược 100% cho facade `dsp_aec.py` và trình chạy `test_dsp_aec.py`.
5. **Verification-First:** Mọi thay đổi bắt buộc vượt qua `pytest`, `pyrefly check` (0 errors) và headless Qt test (`QT_QPA_PLATFORM=offscreen`) trước khi hoàn tất.

---

## II. Ma Trận Quyền Hạn (Governance Matrix)

| Vùng | Đường dẫn | Quyền hạn |
| :--- | :--- | :--- |
| **Vùng Mở (4 Tầng Ứng Dụng)** | `views/`, `controllers/`, `services/`, `models/*.py`, `tests/`, `app.py`, `README.md` | ✅ Tự do phát triển, refactor, thêm thuật toán và viết kiểm thử theo đúng chiều phụ thuộc |
| **Vùng Cẩn Trọng (Contract & Config)** | `pyproject.toml`, `dsp_aec.py`, `../pyrefly.toml`, `../scripts/train_neural_res_tflite.py` | ⚠️ Chỉ sửa khi cập nhật dependency, cấu hình linter/type-checker hoặc huấn luyện lại mô hình |
| **Vùng Tự Sinh (Artifacts)** | `models/assets/neural_res_aec.tflite`, `.pytest_cache/`, `__pycache__/` | 🚫 **CẤM sửa tay.** File `.tflite` chỉ được sinh lại bằng `python3 ../scripts/train_neural_res_tflite.py` |

---

## III. Kiến Trúc 4 Tầng (Views – Controllers – Services – Models)

```text
aec_desktop_app/
├── app.py                              # [ENTRY POINT] Lắp ráp 4 tầng & khởi chạy QApplication (~45 dòng)
├── pyproject.toml                      # Dependencies, ruff (line-length=100), pytest, pyrefly
├── dsp_aec.py                          # Facade tương thích ngược (re-export models & services)
├── views/                              # [TẦNG 1: VIEW] PyQt5 thuần túy — 0% DSP, 0% Socket, 0% WAV I/O
│   ├── main_window.py                  # MainWindowView: Tab 1 DSP Studio & Tab 2 Gọi LAN
│   ├── lan_call_view.py                # LanCallView: Video 2 chiều, công tắc AEC nóng & Telemetry
│   └── plot_canvas.py                  # AECCanvas: 4 đồ thị sóng âm & phổ STFT Spectrogram
├── controllers/                        # [TẦNG 2: CONTROLLER] Nhạc trưởng điều phối View <-> Service <-> Model
│   ├── aec_controller.py               # AECController & LiveCaptureWorker (QThread)
│   └── lan_call_controller.py          # LanCallController: Cầu nối an toàn luồng cho LanCallService
├── services/                           # [TẦNG 3: SERVICE] Lõi DSP & Mạng — 0% import PyQt5
│   ├── adaptive_filters.py             # BaseAdaptiveFilter (OOP), NLMSFilter, PBFDAFFilter
│   ├── dsp_modules.py                  # ButterworthHighPass, DelayEstimator, GeigelDTD, WienerResidualSuppressor, NeuralResidualEchoSuppressor (TFLite), compute_erle_db
│   ├── aec_service.py                  # AECService: Pipeline Neural-Hybrid AEC đầu-cuối
│   ├── realtime_aec_service.py         # StreamingPBFDAFAEC: Khử vang thời gian thực theo khối 16 ms
│   ├── lan_call_service.py             # LanCallService: Server TCP/UDP LAN Full-Duplex Audio + Video
│   ├── audio_io_service.py             # AudioIOService: Đọc/Ghi WAV PCM16, quản lý sounddevice
│   └── demo_service.py                 # DemoGeneratorService: Sinh phòng vang RIR + nói đè
├── models/                             # [TẦNG 4: MODEL] DTO/State thuần — 0% PyQt5, 0% phần cứng
│   ├── aec_models.py                   # AECConfig, AECResult, AudioDeviceInfo, AudioSessionState
│   ├── lan_call_models.py              # LanCallConfig, LanCallMetrics
│   └── assets/neural_res_aec.tflite    # Mô hình Neural RES (đồng bộ bit-for-bit với Mobile)
└── tests/                              # test_aec_architecture.py & test_lan_call.py
```

### Quy Tắc Tách Tầng Cứng (Strict Layer Boundaries)
* **`views/`**: Chỉ dựng widget, đọc cấu hình thành `AECConfig`/`LanCallConfig`, nhận `AECResult`/`LanCallMetrics` để hiển thị, và phát `pyqtSignal`. CẤM gọi `sounddevice`, `socket`, `cv2`, `AECService` trực tiếp.
* **`services/`**: CẤM `import PyQt5`. Phải chạy và test được 100% ở chế độ CLI/headless không cần GUI. Mọi vòng lặp âm thanh/mạng chạy trên thread riêng và dùng `threading.Lock` bảo vệ trạng thái chia sẻ.
* **`models/`**: Chỉ dùng `@dataclass` thuần túy và `numpy.ndarray`.
* **Mở rộng thuật toán lọc thích nghi mới (VD: RLS, Kalman):** Kế thừa `BaseAdaptiveFilter` trong `services/adaptive_filters.py` và đăng ký trong `AECService.create_filter()`.

---

## IV. Hợp Đồng Kỹ Thuật Bất Biến (Technical Contracts)

### 1. Pipeline Neural-Hybrid AEC (`services/aec_service.py` & `services/dsp_modules.py`)
* **Tầng 1:** `ButterworthHighPass (< 85 Hz)` $\rightarrow$ `DelayEstimator` $\rightarrow$ `PBFDAFFilter` / `NLMSFilter` + `GeigelDTD`.
  * Duy trì ổn định PBFDAF bằng `reg_floor` thích nghi theo công suất trung bình và giới hạn bước học hiệu dụng ở mọi $\mu \in [0.05, 0.80]$.
* **Tầng 2 (`postfilter_mode`: `"neural_tflite"` mặc định | `"wiener"` | `"off"`):**
  * `NeuralResidualEchoSuppressor` nạp `models/assets/neural_res_aec.tflite`, chạy STFT 512/256 Hann, 32 dải tần ERB (`ERB_BAND_EDGES`), 6 đặc trưng, 5 khung nhân quả `[1, 5, 32, 6]` float32 $\rightarrow$ `[1, 1, 32, 1]`.
  * Hỗ trợ tự dò runtime (`ai_edge_litert` $\rightarrow$ `getattr(tf.lite, "Interpreter")`), có chốt chặn dự phòng an toàn về `WienerResidualSuppressor` nếu máy thiếu TFLite runtime (ghi rõ nhãn backend dự phòng, không âm thầm báo sai).

### 2. Streaming Real-Time AEC & Giao Thức LAN (`services/realtime_aec_service.py`, `services/lan_call_service.py`)
* **Streaming AEC:** Tiền lọc Butterworth SOS phải lưu trạng thái `zi` giữa các khối 256 mẫu ($16\text{ ms}$) để không sinh tiếng click biên khối; hậu lọc Overlap-Add cửa sổ Hann 50% đảm bảo Perfect Reconstruction; hỗ trợ bật/tắt AEC nóng an toàn luồng.
* **Khung nhị phân LAN (`encode_packet` / `read_packet`):**
  * Header `struct.Struct(">BI")`: `[msg_type:u8][length:u32be][payload]`, giới hạn `MAX_PACKET_SIZE = 2 MB`.
  * `0x01` (`MSG_AUDIO_PCM`): 16 kHz, Mono, Int16 little-endian (`<i2`).
  * `0x02` (`MSG_VIDEO_JPEG`): JPEG (~320x240, ~10 fps).
  * `0x03` (`MSG_CONTROL_JSON`): JSON UTF-8 đồng bộ trạng thái AEC & ERLE hai đầu.
  * Cổng mặc định: TCP `8765`, UDP Discovery `8766` (`DISCOVERY_PROBE = b"DGT501_AEC_DISCOVER"`).
  * Mọi thay đổi giao thức **BẮT BUỘC** cập nhật song song `../aec_mobile_app/lib/data/services/lan_call_socket_service.dart`.

---

## V. Quy Chuẩn Code Python & Verification Gate

### Quy Chuẩn Code
* Python $\ge 3.10$, luôn đặt `from __future__ import annotations` ở đầu module, viết đầy đủ type hints (không để lỗi `NoneType` hay thiếu attribute trên `pyrefly`).
* Tuân thủ `pyproject.toml`: độ dài dòng tối đa `100`, bộ quy tắc `ruff` (`E, F, W, I, UP`).
* Không nâng cấp `numpy >= 2` làm vỡ tương thích `torch 2.5.1` / `scipy 1.13.1` / `tensorflow 2.18.1` trong môi trường hiện tại.

### Verification Gate Bắt Buộc (chạy trước khi hoàn thành / Commit)

```bash
cd aec_desktop_app

# 1. Chạy toàn bộ Unit Test & Integration Test (PyQt5 headless offscreen — 100% PASS)
QT_QPA_PLATFORM=offscreen pytest -v

# 2. Kiểm chứng facade tương thích ngược
QT_QPA_PLATFORM=offscreen python3 test_dsp_aec.py

# 3. Kiểm tra kiểu tĩnh Pyrefly (0 errors trên các file đã sửa)
pyrefly check models/ services/ controllers/ views/ ../scripts/train_neural_res_tflite.py
```

### Quy Chuẩn Git & Bảo Mật
* **Conventional Commits:** `<type>(desktop): <mô tả ngắn chữ thường không dấu chấm>` (`feat`, `fix`, `refactor`, `test`, `docs`, `chore`).
* **No Secrets:** Không commit `.env`, token, mật khẩu hay file WAV/log riêng tư của người dùng.

---

## 6. Liên Kết Hệ Sinh Thái Agent (`GEMINI.md` & `.agents/`)
* **Entry Point & Bản Đồ Rules/Skills/Workflows:** [GEMINI.md](./GEMINI.md)
* **Rules (`always_on` & `model_decision`):** Thư mục `.agents/rules/`
* **Skills chuyên sâu:** [neural-hybrid-dsp-desktop](./.agents/skills/neural-hybrid-dsp-desktop/SKILL.md) | [desktop-verify-gate](./.agents/skills/desktop-verify-gate/SKILL.md)
* **Workflows:** [aec-workflow-verify-delivery.md](./.agents/workflows/aec-workflow-verify-delivery.md) | [aec-workflow-retrain-tflite.md](./.agents/workflows/aec-workflow-retrain-tflite.md)
