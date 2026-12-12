"""Montagem das dependências por tenant (white-label, RF-071)."""

from __future__ import annotations

from dataclasses import dataclass

from app.adapters.abbychat.chat import AbbyChatChat
from app.adapters.otp.abbychat_sender import AbbyChatOtpSender
from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.otp.roteador import RoteadorOtpSender
from app.adapters.otp.smtp_sender import SmtpOtpSender
from app.adapters.pubsub.memoria import MemoriaPubsub
from app.adapters.pubsub.redis import RedisPubsub
from app.adapters.push.expo import ExpoPush
from app.adapters.sgp.client import SgpClient
from app.adapters.store.memory import MemoryStore
from app.adapters.store.redis_store import RedisStore
from app.config import Settings, TenantConfig
from app.ports.chat import ChatBackend
from app.ports.erp import ErpPort
from app.ports.otp import KeyValueStore, OtpSender
from app.ports.pubsub import Pubsub
from app.ports.push import PushPort
from app.services.auth import AuthService
from app.services.chat import ChatService, parse_piloto
from app.services.documentos import DocumentosService
from app.services.faturas import FaturasService
from app.services.notificacoes import NotificacoesService
from app.services.velocidade import VelocidadeService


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
    documentos: DocumentosService
    notificacoes: NotificacoesService
    velocidade: VelocidadeService


class Container:
    def __init__(
        self,
        tenants: dict[str, TenantServices],
        ip_header: str | None = None,
        store: KeyValueStore | None = None,
        ambiente: str = "dev",
        chat: ChatService | None = None,
        chat_callback_key: str | None = None,
        admin_key: str | None = None,
    ) -> None:
        self.tenants = tenants
        self.admin_key = admin_key
        self.chat = chat
        self.chat_callback_key = chat_callback_key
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
        chat_backend: ChatBackend | None = None,
        pubsub: Pubsub | None = None,
        push: PushPort | None = None,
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
        push = push or ExpoPush()
        servicos: dict[str, TenantServices] = {}
        for tid, cfg in tenants.items():
            erp = (erps or {}).get(tid) or SgpClient(cfg.sgp_base_url, cfg.sgp_app, cfg.sgp_token)
            auth = AuthService(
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
            )
            servicos[tid] = TenantServices(
                config_id=tid,
                erp=erp,
                auth=auth,
                faturas=FaturasService(erp),
                documentos=DocumentosService(erp, store, tid),
                notificacoes=NotificacoesService(store, push, tid, auth.familia_ativa),
                velocidade=VelocidadeService(store, tid),
            )
        chat = None
        if settings.chat_habilitado:
            if not (settings.chat_abbychat_url and settings.chat_abbychat_key and settings.chat_callback_key):
                raise RuntimeError(
                    "Chat habilitado exige BFF_CHAT_ABBYCHAT_URL, BFF_CHAT_ABBYCHAT_KEY e BFF_CHAT_CALLBACK_KEY"
                )
            backend = chat_backend or AbbyChatChat(settings.chat_abbychat_url, settings.chat_abbychat_key)
            ps = pubsub or (RedisPubsub(settings.redis_url) if settings.redis_url else MemoriaPubsub())
            chat = ChatService(backend, store, ps, parse_piloto(settings.chat_documentos_piloto))
        return cls(
            servicos,
            settings.ip_header,
            store,
            settings.ambiente,
            chat,
            settings.chat_callback_key if chat else None,
            settings.admin_key or None,
        )
