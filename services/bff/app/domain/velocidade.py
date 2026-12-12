from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TesteVelocidade:
    id: str
    em: int  # epoch, segundos
    download_mbps: float
    upload_mbps: float
    latencia_ms: float
    jitter_ms: float
