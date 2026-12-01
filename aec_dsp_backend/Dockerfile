# Dockerfile cho tầng Python DSP Backend (`aec_dsp_backend` + `aec_dsp_core`)
# Theo chuẩn đóng gói `/opt/venv` của `django-crm`:
#   docker build -f aec_dsp_backend/Dockerfile -t dgt501-dsp-backend .
#   docker run -p 8002:8780 -e PORT=8780 dgt501-dsp-backend

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    PORT=8780 \
    ENABLE_UDP_DISCOVERY=0

WORKDIR /app

# Khởi tạo virtualenv cô lập ngoài `/app` theo chuẩn `django-crm`
RUN python3 -m venv "${VIRTUAL_ENV}"
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

# Cài tối thiểu thư viện API + DSP + LiteRT siêu nhẹ (~20 MB thay vì 1.2 GB TensorFlow)
COPY aec_dsp_backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir ai-edge-litert

# Chỉ copy gói lõi độc lập `aec_dsp_core` và tầng server `aec_dsp_backend`
COPY aec_dsp_core ./aec_dsp_core
COPY aec_dsp_backend ./aec_dsp_backend

# Cấp quyền thực thi entrypoint và chạy dưới người dùng phi đặc quyền `appuser`
RUN chmod +x /app/aec_dsp_backend/docker/entrypoint.sh \
    && useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8780

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8780\")}/healthz/', timeout=3)" || exit 1

ENTRYPOINT ["/app/aec_dsp_backend/docker/entrypoint.sh"]
