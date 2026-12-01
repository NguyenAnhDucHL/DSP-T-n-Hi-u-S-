"""Tầng Service của Desktop App: HTTP/DSP API Client, Audio I/O, Gọi LAN và tái xuất lõi `aec_dsp_core`."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from aec_dsp_core import (  # noqa: E402
    AECService,
    BaseAdaptiveFilter,
    ButterworthHighPass,
    DelayEstimator,
    DemoGeneratorService,
    GeigelDTD,
    NLMSFilter,
    PBFDAFFilter,
    StreamingPBFDAFAEC,
    WienerResidualSuppressor,
    align_reference,
    compute_erle_db,
)
from services.audio_io_service import AudioIOService  # noqa: E402
from services.dsp_api_client import (  # noqa: E402
    DspApiClient,
    DspLanDiscoveryService,
    RemoteServerHealth,
    RemoteStreamingAecClient,
)
from services.http_api_client import (  # noqa: E402
    DEFAULT_CLOUD_DSP_URL,
    HttpApiClient,
)
from services.lan_call_service import LanCallService, get_local_lan_ips  # noqa: E402
from services.live_stream_service import LiveStreamService  # noqa: E402

__all__ = [
    "AECService",
    "AudioIOService",
    "BaseAdaptiveFilter",
    "ButterworthHighPass",
    "DEFAULT_CLOUD_DSP_URL",
    "DelayEstimator",
    "DemoGeneratorService",
    "DspApiClient",
    "DspLanDiscoveryService",
    "GeigelDTD",
    "HttpApiClient",
    "LanCallService",
    "LiveStreamService",
    "NLMSFilter",
    "PBFDAFFilter",
    "RemoteServerHealth",
    "RemoteStreamingAecClient",
    "StreamingPBFDAFAEC",
    "WienerResidualSuppressor",
    "align_reference",
    "compute_erle_db",
    "get_local_lan_ips",
]
