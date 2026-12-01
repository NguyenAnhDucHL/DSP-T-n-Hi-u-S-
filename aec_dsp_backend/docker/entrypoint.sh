#!/bin/sh
set -eu

exec uvicorn aec_dsp_backend.config.asgi:app \
    --host "${HOST:-0.0.0.0}" \
    --port "${PORT:-8780}"
