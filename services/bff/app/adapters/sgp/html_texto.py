"""HTML do SGP (ex.: termo de adesão) para texto puro. O app nunca recebe HTML nem script."""

from __future__ import annotations

import re
from html.parser import HTMLParser

_IGNORAR = frozenset({"script", "style", "head", "title"})
_PARAGRAFO = frozenset({"p", "h1", "h2", "h3", "h4", "h5", "h6", "table", "ul", "ol"})
_LINHA = frozenset({"br", "tr", "div", "li"})
_CELULA = frozenset({"td", "th"})


class _Texto(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self._ignorando = 0
        self._pre = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _IGNORAR:
            self._ignorando += 1
        elif tag == "pre":
            self._pre += 1
        elif tag == "br":
            self.partes.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _IGNORAR:
            self._ignorando = max(0, self._ignorando - 1)
        elif tag == "pre":
            self._pre = max(0, self._pre - 1)
            self.partes.append("\n")
        elif tag in _PARAGRAFO:
            self.partes.append("\n\n")
        elif tag in _LINHA:
            self.partes.append("\n")
        elif tag in _CELULA:
            self.partes.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._ignorando:
            # Fora de <pre>, quebra de linha do código-fonte HTML é só espaço.
            self.partes.append(data if self._pre else re.sub(r"\s+", " ", data))


def html_para_texto(html: str) -> str:
    p = _Texto()
    p.feed(html)
    p.close()
    texto = "".join(p.partes).replace("\xa0", " ")
    linhas = [re.sub(r"[ \t]+", " ", linha).strip() for linha in texto.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()
