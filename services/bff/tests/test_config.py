import json
from pathlib import Path

import pytest

from app.config import carregar_tenants


def _arquivo(tmp_path: Path) -> Path:
    p = tmp_path / "tenants.json"
    cfg = {"nome_app": "X", "sgp_base_url": "https://sgp", "sgp_app": "a", "sgp_token_env": "TOK"}
    p.write_text(json.dumps({"t": cfg}))
    return p


def test_token_do_sgp_vem_do_mapeamento_informado(tmp_path: Path) -> None:
    assert carregar_tenants(_arquivo(tmp_path), {"TOK": "abc"})["t"].sgp_token == "abc"


def test_token_ausente_falha_sem_expor_valor(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="TOK"):
        carregar_tenants(_arquivo(tmp_path), {})
