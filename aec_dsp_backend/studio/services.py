"""Tầng nghiệp vụ miền AEC Studio (`studio/services.py` — đóng gói `aec_dsp_core` + Worker Pool LiteRT đồng thời)."""

from __future__ import annotations

import queue
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np

from aec_dsp_backend import __version__
from aec_dsp_backend.common.codecs import (
    encode_bool_mask_b64,
    encode_f32_b64,
    encode_pcm16_b64,
)
from aec_dsp_backend.common.constants import (
    DEFAULT_DISCOVERY_PORT,
    DEFAULT_HTTP_PORT,
    ERLE_CURVE_POINTS,
    SERVICE_NAME,
)
from aec_dsp_backend.discovery.responder import get_local_lan_ips
from aec_dsp_backend.discovery.serializers import HealthResponse
from aec_dsp_backend.studio.serializers import (
    AecConfigDto,
    AecProcessResponse,
    DemoAndProcessRequest,
    DemoAndProcessResponse,
    DemoGenerateRequest,
    DemoGenerateResponse,
)
from aec_dsp_core import (
    ENGINE_CHOICES,
    POSTFILTER_CHOICES,
    AECConfig,
    AECResult,
    AECService,
    DemoGeneratorService,
    NeuralResidualEchoSuppressor,
    compute_erle_curve_db,
)


def to_domain_config(dto: AecConfigDto) -> AECConfig:
    """Ánh xạ tường minh DTO kiểm chứng sang cấu hình miền `AECConfig` của `aec_dsp_core`."""
    return AECConfig(
        sample_rate=dto.sample_rate,
        engine=dto.engine,
        filter_length=dto.filter_length,
        step_size=dto.step_size,
        enable_aec=dto.enable_aec,
        enable_highpass=dto.enable_highpass,
        enable_delay_align=dto.enable_delay_align,
        enable_dtd=dto.enable_dtd,
        enable_postfilter=(dto.postfilter_mode != "off"),
        postfilter_mode=dto.postfilter_mode,
        dtd_threshold=dto.dtd_threshold,
        max_delay_ms=dto.max_delay_ms,
    )


def to_process_response(
    result: AECResult,
    *,
    sample_rate: int,
    execution_host: str,
) -> AecProcessResponse:
    """Đóng gói kết quả `AECResult` thành DTO phản hồi (chỉ dùng trường do Server tính toán)."""
    return AecProcessResponse(
        sample_rate=sample_rate,
        num_samples=int(len(result.e_out)),
        x_far_pcm16_b64=encode_pcm16_b64(result.x_far),
        d_mic_pcm16_b64=encode_pcm16_b64(result.d_mic),
        e_out_pcm16_b64=encode_pcm16_b64(result.e_out),
        y_hat_pcm16_b64=encode_pcm16_b64(result.y_hat),
        dtd_mask_bits_b64=encode_bool_mask_b64(result.dtd_mask),
        delay_samples=int(result.delay_samples),
        erle_db=float(result.erle_db),
        dtd_ratio_pct=float(result.dtd_ratio_pct),
        elapsed_ms=float(result.elapsed_ms),
        postfilter_backend=str(result.postfilter_backend),
        postfilter_ms=float(result.postfilter_ms),
        execution_host=execution_host,
        erle_curve_db=compute_erle_curve_db(
            result.d_mic, result.e_out, num_points=ERLE_CURVE_POINTS
        ),
        weights_f32_b64=encode_f32_b64(result.weights),
    )


class StudioExecutionService:
    """Quản lý Worker Pool các `AECService` + LiteRT interpreter để xử lý đồng thời không nghẽn khóa đơn."""

    def __init__(
        self,
        *,
        http_port: int = DEFAULT_HTTP_PORT,
        discovery_port: int = DEFAULT_DISCOVERY_PORT,
        service_name: str = SERVICE_NAME,
        worker_pool_size: int = 2,
    ) -> None:
        self.http_port = int(http_port)
        self.discovery_port = int(discovery_port)
        self.service_name = service_name
        self.hostname = socket.gethostname()
        self.worker_pool_size = max(1, int(worker_pool_size))
        self.demo_service = DemoGeneratorService()

        self._worker_pool: queue.LifoQueue[AECService] = queue.LifoQueue(
            maxsize=self.worker_pool_size
        )
        primary_neural = NeuralResidualEchoSuppressor()
        self.neural_postfilter = primary_neural
        self._worker_pool.put(AECService(neural_postfilter=primary_neural))
        for _ in range(self.worker_pool_size - 1):
            self._worker_pool.put(
                AECService(neural_postfilter=NeuralResidualEchoSuppressor())
            )

    @contextmanager
    def _borrow_worker(self) -> Iterator[AECService]:
        worker = self._worker_pool.get()
        try:
            yield worker
        finally:
            self._worker_pool.put(worker)

    @property
    def neural_model_bytes(self) -> int:
        model_path = Path(self.neural_postfilter.model_path)
        if model_path.exists():
            return int(model_path.stat().st_size)
        return 0

    def discovery_metadata(self) -> dict[str, Any]:
        """Thông tin đính kèm gói UDP Auto-Discovery trên LAN."""
        return {
            "version": __version__,
            "neural_ready": bool(self.neural_postfilter.is_ready),
            "neural_backend": str(self.neural_postfilter.backend_label),
            "neural_model_bytes": self.neural_model_bytes,
            "worker_pool_size": self.worker_pool_size,
        }

    def health_payload(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=self.service_name,
            version=__version__,
            hostname=self.hostname,
            lan_ips=get_local_lan_ips(),
            http_port=self.http_port,
            discovery_port=self.discovery_port,
            engines=[choice[0] for choice in ENGINE_CHOICES],
            postfilter_modes=[choice[0] for choice in POSTFILTER_CHOICES],
            neural_ready=bool(self.neural_postfilter.is_ready),
            neural_backend=str(self.neural_postfilter.backend_label),
            neural_model_bytes=self.neural_model_bytes,
        )

    def run_demo_generate(self, req: DemoGenerateRequest) -> DemoGenerateResponse:
        x_far, d_mic, s_near = self.demo_service.generate(
            sample_rate=req.sample_rate,
            duration_s=req.duration_s,
            delay_ms=req.delay_ms,
            seed=req.seed,
        )
        return DemoGenerateResponse(
            sample_rate=req.sample_rate,
            num_samples=int(len(d_mic)),
            x_far_pcm16_b64=encode_pcm16_b64(x_far),
            d_mic_pcm16_b64=encode_pcm16_b64(d_mic),
            s_near_pcm16_b64=encode_pcm16_b64(s_near),
        )

    def run_aec_process(
        self,
        x_far: np.ndarray,
        d_mic: np.ndarray,
        cfg_dto: AecConfigDto,
    ) -> AecProcessResponse:
        cfg = to_domain_config(cfg_dto)
        with self._borrow_worker() as worker:
            result = worker.process(x_far, d_mic, cfg)
        return to_process_response(
            result,
            sample_rate=cfg.sample_rate,
            execution_host=self.hostname,
        )

    def run_demo_and_process(
        self, req: DemoAndProcessRequest
    ) -> DemoAndProcessResponse:
        x_far, d_mic, s_near = self.demo_service.generate(
            sample_rate=req.config.sample_rate,
            duration_s=req.duration_s,
            delay_ms=req.delay_ms,
            seed=req.seed,
        )
        proc = self.run_aec_process(x_far, d_mic, req.config)
        return DemoAndProcessResponse(
            s_near_pcm16_b64=encode_pcm16_b64(s_near),
            result=proc,
        )
