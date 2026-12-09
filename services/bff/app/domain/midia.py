"""Mídia do chat: tipo pelos BYTES (assinaturas no offset 0), nunca pelo MIME declarado nem pela extensão.

Primeira barreira; o AbbyChat valida de novo. RN-51: imagem/PDF/áudio até 10 MB (áudio até 5 MB, ~3 min).
"""

from __future__ import annotations

from dataclasses import dataclass

MAX_BYTES = 10 * 1024 * 1024
MAX_BYTES_AUDIO = 5 * 1024 * 1024


@dataclass(frozen=True)
class Tipo:
    mime: str
    categoria: str  # image | document | audio


_JPEG = Tipo("image/jpeg", "image")
_PNG = Tipo("image/png", "image")
_WEBP = Tipo("image/webp", "image")
_PDF = Tipo("application/pdf", "document")
_M4A = Tipo("audio/mp4", "audio")
_OGG = Tipo("audio/ogg", "audio")
_FTYP_AUDIO = {b"M4A ", b"M4B ", b"mp42", b"mp41", b"isom"}  # QuickTime ("qt  ") e outras marcas ficam de fora

# Content-Type que o BFF aceita REPASSAR ao app num download (o que vier fora disto é recusado).
TIPOS_SERVIVEIS = frozenset(
    {"image/jpeg", "image/png", "image/webp", "application/pdf", "audio/mp4", "audio/ogg", "audio/mpeg"}
)


def detectar(dados: bytes) -> Tipo | None:
    if dados[:3] == b"\xff\xd8\xff" and len(dados) >= 4:
        return _JPEG
    if dados[:8] == b"\x89PNG\r\n\x1a\n":
        return _PNG
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return _WEBP
    if dados[:5] == b"%PDF-":
        return _PDF
    if dados[:4] == b"OggS" and len(dados) >= 6:
        return _OGG
    if dados[4:8] == b"ftyp" and dados[8:12] in _FTYP_AUDIO:
        return _M4A
    return None
