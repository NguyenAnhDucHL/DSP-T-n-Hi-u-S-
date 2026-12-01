---
description: "Quy trình huấn luyện lại mô hình neural_res_aec.tflite, benchmark đối chứng Wiener và đồng bộ sang cả Mobile + Desktop"
---

# AEC-WORKFLOW-RETRAIN-TFLITE

1. **Kiểm tra môi trường Python (`tensorflow`, `numpy<2`, `scipy`):**
   // turbo
   ```bash
   python3 -c "import tensorflow as tf, numpy as np, scipy; print('TF:', tf.__version__, 'NumPy:', np.__version__)"
   ```
2. **Chạy huấn luyện, xuất `.tflite` tĩnh `[1, 5, 32, 6]` và benchmark tự động:**
   ```bash
   cd .. && python3 scripts/train_neural_res_tflite.py
   ```
3. **Xác nhận 2 bản `.tflite` đồng bộ byte-for-byte giữa Desktop và Mobile:**
   // turbo
   ```bash
   cmp -s aec_desktop_app/models/assets/neural_res_aec.tflite aec_mobile_app/assets/models/neural_res_aec.tflite && echo "TFLite parity OK"
   ```
4. **Chạy kiểm thử song song cả 2 nền tảng:**
   ```bash
   QT_QPA_PLATFORM=offscreen pytest -v aec_desktop_app
   cd aec_mobile_app && flutter analyze && flutter test
   ```
