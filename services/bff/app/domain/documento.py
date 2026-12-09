"""Validação de CPF/CNPJ pelo dígito verificador (RN-02)."""

from __future__ import annotations

import re


class DocumentoInvalido(ValueError):
    pass


def somente_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor or "")


def _cpf_valido(d: str) -> bool:
    if len(d) != 11 or d == d[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(d[i]) * (tamanho + 1 - i) for i in range(tamanho))
        dv = (soma * 10) % 11 % 10
        if dv != int(d[tamanho]):
            return False
    return True


def _cnpj_valido(d: str) -> bool:
    if len(d) != 14 or d == d[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, *pesos1]
    for pesos, pos in ((pesos1, 12), (pesos2, 13)):
        soma = sum(int(d[i]) * p for i, p in enumerate(pesos))
        resto = soma % 11
        dv = 0 if resto < 2 else 11 - resto
        if dv != int(d[pos]):
            return False
    return True


def normalizar_documento(valor: str) -> str:
    """Devolve só os dígitos de um CPF ou CNPJ válido; senão levanta DocumentoInvalido."""
    d = somente_digitos(valor)
    if (len(d) == 11 and _cpf_valido(d)) or (len(d) == 14 and _cnpj_valido(d)):
        return d
    raise DocumentoInvalido("CPF ou CNPJ inválido")


def formatar_documento(d: str) -> str:
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
