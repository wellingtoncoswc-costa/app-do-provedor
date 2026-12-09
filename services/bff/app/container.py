"""Montagem das dependências por tenant (white-label, RF-071)."""

from __future__ import annotations

from dataclasses import dataclass

from app.adapters.otp.abbychat_sender import AbbyChatOtpSender
from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.otp.roteador import RoteadorOtpSender
from app.adapters.otp.smtp_sender import SmtpOtpSender
from app.adapters.sgp.client import SgpClient
from app.adapters.store.memory import MemoryStore
from app.adapters.store.redis_store import RedisStore
from app.config import Settings, TenantConfig
from app.ports.erp import ErpPort
from app.ports.otp import KeyValueStore, OtpSender
from app.services.auth import AuthService
from app.services.faturas import FaturasService


def criar_otp_sender(settings: Settings) -> OtpSender:
    """Canais configurados no ambiente (AbbyChat/WhatsApp e SMTP/e-mail). Só em dev há o sender de desenvolvimento."""
    whatsapp = (
        AbbyChatOtpSender(settings.abbychat_otp_url, settings.abbychat_otp_key)
        if settings.abbychat_otp_url and settings.abbychat_otp_key
        else None
    )
    email = (
        SmtpOtpSender(
            settings.smtp_host, settings.smtp_port, settings.smtp_user, settings.smtp_password, settings.smtp_from
        )
        if settings.smtp_host and settings.smtp_user and settings.smtp_password and settings.smtp_from
        else None
    )
    if whatsapp or email:
        return RoteadorOtpSender(whatsapp, email)
    if settings.ambiente != "dev":
        raise RuntimeError("Fora de dev é obrigatório ao menos um canal de OTP (AbbyChat ou SMTP)")
    return DevOtpSender()


@dataclass
class TenantServices:
    config_id: str
    erp: ErpPort
    auth: AuthService
    faturas: FaturasService


class Container:
    def __init__(
        self,
        tenants: dict[str, TenantServices],
        ip_header: str | None = None,
        store: KeyValueStore | None = None,
        ambiente: str = "dev",
    ) -> None:
        self.tenants = tenants
        self.ambiente = ambiente
        self.ip_header = ip_header
        self.store = store

    @classmethod
    def montar(
        cls,
        settings: Settings,
        tenants: dict[str, TenantConfig],
        store: KeyValueStore | None = None,
        sender: OtpSender | None = None,
        erps: dict[str, ErpPort] | None = None,
    ) -> Container:
        if store is None:
            if settings.redis_url:
                store = RedisStore(settings.redis_url)
            elif settings.ambiente != "dev":
                raise RuntimeError("Fora de dev é obrigatório configurar o Redis (BFF_REDIS_URL)")
            else:
                store = MemoryStore()
        if sender is None:
            sender = criar_otp_sender(settings)
        servicos: dict[str, TenantServices] = {}
        for tid, cfg in tenants.items():
            erp = (erps or {}).get(tid) or SgpClient(cfg.sgp_base_url, cfg.sgp_app, cfg.sgp_token)
            servicos[tid] = TenantServices(
                config_id=tid,
                erp=erp,
                auth=AuthService(
                    tid,
                    cfg.nome_app,
                    erp,
                    store,
                    sender,
                    settings.jwt_secret,
                    settings.access_ttl_segundos,
                    settings.refresh_ttl_segundos,
                    limite_ip_iniciar=settings.limite_ip_iniciar,
                    limite_ip_enviar=settings.limite_ip_enviar,
                    limite_global_envios_hora=settings.limite_global_envios_hora,
                ),
                faturas=FaturasService(erp),
            )
        return cls(servicos, settings.ip_header, store, settings.ambiente)
