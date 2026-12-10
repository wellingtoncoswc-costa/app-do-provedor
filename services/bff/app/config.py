"""Configuração do BFF. Segredos vêm só de variáveis de ambiente, nunca de arquivos versionados."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BFF_", env_file=".env", extra="ignore")

    ambiente: str = "dev"
    jwt_secret: str = Field(min_length=32)
    tenants_file: Path = Path("tenants.json")
    redis_url: str | None = None
    # Header com o IP real do cliente, definido pelo proxy (ex.: X-Real-IP do Nginx). Vazio = IP da conexão.
    # ponytail: só configure atrás de um proxy que SOBRESCREVE o header; senão o cliente forja o IP.
    ip_header: str | None = None
    sentry_dsn: str | None = None
    log_nivel: str = "INFO"
    # A Vip's usa CGNAT: muitos assinantes dividem o mesmo IP público, então o limite por IP é só anti-inundação.
    # A proteção de custo/spam é o teto global de envios de OTP por tenant.
    limite_ip_iniciar: int = 300
    limite_ip_enviar: int = 60
    limite_global_envios_hora: int = 500
    # Chat do app (T6a, canal "app" do AbbyChat). Desligado por padrão; habilitado exige URL e as duas chaves.
    chat_habilitado: bool = False
    chat_abbychat_url: str | None = None  # http://telecomia_backend:8000 (rede abby-app-otp)
    chat_abbychat_key: str | None = None  # BFF -> AbbyChat (X-App-Key)
    chat_callback_key: str | None = None  # AbbyChat -> BFF (X-Chat-Key) no sinal de mensagem nova
    chat_documentos_piloto: str = ""  # CPFs/CNPJs separados por vírgula; vazio = todos
    # API administrativa interna (T12): chave que o AbbyChat envia em X-Admin-Key. Vazia = rotas desligadas (404).
    admin_key: str | None = None
    abbychat_otp_url: str | None = None
    abbychat_otp_key: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    access_ttl_segundos: int = 15 * 60
    refresh_ttl_segundos: int = 90 * 24 * 3600


@dataclass(frozen=True)
class TenantConfig:
    id: str
    nome_app: str
    sgp_base_url: str
    sgp_app: str
    sgp_token: str


def carregar_tenants(caminho: Path, env: Mapping[str, str] | None = None) -> dict[str, TenantConfig]:
    """Lê o arquivo de tenants. O token do SGP de cada tenant vem da variável indicada em `sgp_token_env`."""
    env = os.environ if env is None else env
    bruto = json.loads(caminho.read_text(encoding="utf-8"))
    tenants: dict[str, TenantConfig] = {}
    for tid, cfg in bruto.items():
        var = cfg["sgp_token_env"]
        token = env.get(var)
        if not token:
            raise RuntimeError(f"Variável de ambiente {var} (token SGP do tenant {tid}) não definida")
        tenants[tid] = TenantConfig(
            id=tid,
            nome_app=cfg["nome_app"],
            sgp_base_url=cfg["sgp_base_url"],
            sgp_app=cfg["sgp_app"],
            sgp_token=token,
        )
    return tenants
