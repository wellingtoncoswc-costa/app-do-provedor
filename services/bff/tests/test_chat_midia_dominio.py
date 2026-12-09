"""Validação de mídia no BFF: o tipo vem dos BYTES. Primeira barreira; o AbbyChat valida de novo."""

import pytest

from app.domain.midia import MAX_BYTES, MAX_BYTES_AUDIO, detectar

JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"x" * 40
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 40
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"x" * 40
PDF = b"%PDF-1.7\n" + b"x" * 40
M4A = b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00" + b"x" * 40
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00" + b"x" * 40
OGG = b"OggS\x00\x02" + b"x" * 40


@pytest.mark.parametrize(
    "dados,mime,categoria",
    [
        (JPEG, "image/jpeg", "image"),
        (PNG, "image/png", "image"),
        (WEBP, "image/webp", "image"),
        (PDF, "application/pdf", "document"),
        (M4A, "audio/mp4", "audio"),
        (MP4, "audio/mp4", "audio"),
        (OGG, "audio/ogg", "audio"),
    ],
)
def test_tipos_permitidos_pelos_bytes(dados: bytes, mime: str, categoria: str) -> None:
    t = detectar(dados)
    assert t is not None and (t.mime, t.categoria) == (mime, categoria)


@pytest.mark.parametrize(
    "hostil",
    [
        b"<html><script>alert(1)</script></html>",
        b"<svg xmlns='http://www.w3.org/2000/svg'/>",
        b"PK\x03\x04" + b"x" * 40,
        b"MZ\x90\x00" + b"x" * 40,
        b"\x7fELF" + b"x" * 40,
        b"#!/bin/sh\n",
        b"GIF89a" + b"x" * 40,
        b"junk" + PDF,
        b"\x00" + JPEG,
        b"\xff\xd8",
        b"%PDF",
        b"RIFF",
        b"OggS"[:3],
        b"",
        b"RIFF\x24\x00\x00\x00WAVEfmt " + b"x" * 40,
        b"\x00\x00\x00\x20ftypqt  " + b"x" * 40,
    ],
)
def test_conteudo_hostil_ou_fora_da_lista_e_recusado(hostil: bytes) -> None:
    assert detectar(hostil) is None


def test_limites_do_rn51() -> None:
    assert MAX_BYTES == 10 * 1024 * 1024 and MAX_BYTES_AUDIO == 5 * 1024 * 1024
