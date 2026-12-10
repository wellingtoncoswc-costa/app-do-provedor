"""T10: catálogo fechado de documentos do contrato e identificador opaco da nota."""

from app.domain.documentos import FORMATOS, TIPOS_CONTRATO, id_da_nota, nota_do_id


def test_RN21_catalogo_fechado_do_contrato() -> None:
    assert set(TIPOS_CONTRATO) == {"contrato", "termoadesao", "termocomodato"}
    for proibido in ("cancelamento", "contratofidelidade", "termoprivacidade", "termoaceite_web"):
        assert proibido not in TIPOS_CONTRATO


def test_RN21_termo_de_adesao_e_texto_e_os_demais_pdf() -> None:
    assert FORMATOS == {"contrato": "pdf", "termoadesao": "texto", "termocomodato": "pdf"}


def test_id_da_nota_ida_e_volta() -> None:
    assert id_da_nota("U", 4512) == "U-4512"
    assert nota_do_id("U-4512") == ("U", 4512)


def test_id_da_nota_malformado_nao_vira_nada() -> None:
    for ruim in ("", "U", "U-", "-4512", "U-abc", "U-4512-9", "../etc", "U-" + "9" * 30, "U 4512", "U-4512\n"):
        assert nota_do_id(ruim) is None, ruim
