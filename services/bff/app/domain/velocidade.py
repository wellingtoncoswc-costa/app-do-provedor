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
    comodo: str | None = None
    sinal_dbm: int | None = None
    banda_ghz: float | None = None
