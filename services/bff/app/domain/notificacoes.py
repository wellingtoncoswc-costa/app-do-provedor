"""Notificações do app (T11): categorias, destinos e o item da central."""

from __future__ import annotations

from dataclasses import dataclass

OBRIGATORIAS = ("financeiro", "seguranca", "chat")  # RN-63: não podem ser desativadas
OPCIONAIS = ("avisos_gerais", "marketing")
CATEGORIAS = OBRIGATORIAS + OPCIONAIS
DESTINOS = ("fatura", "suporte", "notificacoes")  # telas que o toque na notificação abre


class NotificacaoInvalida(ValueError):
    """Categoria, destino, token ou preferência fora do permitido."""


@dataclass(frozen=True)
class Notificacao:
    id: str
    categoria: str
    titulo: str
    corpo: str
    criada_em: int  # epoch, segundos
    lida: bool
    destino: str
